"""LMS reference only: never use Training Plan saves or write to the LMS source."""
from contextlib import contextmanager
from datetime import date, datetime, timedelta
import hashlib
import json
import logging
import os

import psycopg
from psycopg.conninfo import conninfo_to_dict
from django.conf import settings
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.vary import vary_on_cookie

from login.access import get_user_access_payload
from .models import TrainingPlanLmsReference, TrainingPlanLmsReferenceHistory

SOURCE_TABLE = 'curriculum.modules'
SOURCE_FIELDS = ('module_catalogue_id', 'programme_id', 'programme_name', 'title', 'start_date', 'end_date')
logger = logging.getLogger(__name__)
SOURCE_ERROR_DETAILS = {
    'lms_source_not_configured': 'The LMS connection is not configured on this server. Ask an administrator to complete setup.',
    'lms_source_configuration_invalid': 'The LMS connection settings on this server are invalid. Ask an administrator to check setup.',
    'lms_source_authentication_failed': 'The server could not sign in to the LMS database. Ask an administrator to check its connection settings.',
    'lms_source_permissions_invalid': 'The LMS reader needs read-only access to the requested source table. Ask an administrator to check its permissions.',
    'lms_source_table_missing': 'The required LMS source table is missing from the configured database. Ask an administrator to check the LMS connection.',
}


class LmsReferenceSourceError(Exception):
    def __init__(self, message, *, code='lms_source_unavailable'):
        super().__init__(message)
        self.code = code


def lms_source_error_response(error, fallback):
    # Never return/log driver exceptions, SQL, hosts, users or connection URLs.
    logger.warning('LMS source request failed: code=%s', error.code)
    return JsonResponse({'code': error.code, 'detail': SOURCE_ERROR_DETAILS.get(error.code, fallback)}, status=503)


@contextmanager
def lms_source_connection(table=SOURCE_TABLE):
    source = getattr(settings, 'TRAINING_PLAN_LMS_REFERENCE_SOURCE', None)
    # LEARNERS_DATABASE_URL is the LMS the Training Plan relies on. When no dedicated reader
    # account is configured, it is used with the session forced read only (checked below)
    # instead of requiring an account without write privileges.
    shared_learners_source = False
    if source is None:
        url = os.getenv('TRAINING_PLAN_LMS_REFERENCE_DATABASE_URL', '').strip()
        if not url:
            url = os.getenv('LEARNERS_DATABASE_URL', '').strip()
            shared_learners_source = bool(url)
        if not url:
            raise LmsReferenceSourceError('The read-only LMS reference connection is not configured.', code='lms_source_not_configured')
        try:
            source = conninfo_to_dict(url)
        except psycopg.Error:
            raise LmsReferenceSourceError('The LMS reference connection configuration is invalid.', code='lms_source_configuration_invalid') from None
    if not isinstance(source, dict):
        raise LmsReferenceSourceError('The LMS reference connection configuration is invalid.', code='lms_source_configuration_invalid')
    info = dict(source)
    # Neon transaction poolers reject statement_timeout as a startup option.
    # Set it inside the same read-only transaction as the source queries.
    info.update(connect_timeout=5, options='-c default_transaction_read_only=on')
    try:
        with psycopg.connect(**info) as conn:
            conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
            conn.execute('SET LOCAL statement_timeout=20000')
            if conn.execute('SHOW transaction_read_only').fetchone()[0] != 'on':
                raise LmsReferenceSourceError('LMS reference source access must be read only.', code='lms_source_permissions_invalid')
            selectable, writable = conn.execute(
                "SELECT has_table_privilege(current_user,%s,'SELECT'), has_table_privilege(current_user,%s,'INSERT,UPDATE,DELETE,TRUNCATE')",
                (table, table)).fetchone()
            if not selectable or (writable and not shared_learners_source):
                raise LmsReferenceSourceError('The configured LMS account must have SELECT permission and no write permissions on the source table.', code='lms_source_permissions_invalid')
            yield conn
    except psycopg.Error as error:
        code = {'28P01': 'lms_source_authentication_failed', '28000': 'lms_source_authentication_failed',
                '42501': 'lms_source_permissions_invalid', '42P01': 'lms_source_table_missing'}.get(error.sqlstate, 'lms_source_unavailable')
        logger.warning('LMS source database failure: code=%s table=%s', code, table)
        raise LmsReferenceSourceError('The LMS reference source is unavailable. No reference was saved.', code=code) from None


# The original LMS schema stores these names on curriculum.modules and is read exactly as
# before. The normalised schema keeps only ids there, so a missing name is read through its
# id from its own table.
MODULE_NAME_SOURCES = {
    'programme_name': ('programme_id', 'curriculum.programmes', 'p', 'p.programme_id = m.programme_id', 'p.name'),
    'cohort_name': ('cohort_id', 'curriculum.cohorts', 'co', 'co.cohort_id = m.cohort_id', 'co.cohort_name'),
    'group_name': ('group_id', 'curriculum.groups', 'g', 'g.group_id = m.group_id', 'g.group_name'),
    'tutor_name': ('tutor_id', 'curriculum.tutors', 't', 't.id::text = m.tutor_id::text', 't.name'),
}


def lms_module_columns(conn):
    return dict(conn.execute(
        "SELECT column_name,data_type FROM information_schema.columns "
        "WHERE table_schema='curriculum' AND table_name='modules'").fetchall())


def lms_normalised_name_sql(conn, columns, names):
    """SELECT expressions and LEFT JOINs (module alias `m`) for names missing from curriculum.modules.

    Returns None when a name has neither a module column nor a lookup table.
    """
    expressions, joins = {}, []
    for name in names:
        id_column, table, alias, condition, expression = MODULE_NAME_SOURCES[name]
        if name in columns:
            expressions[name] = f'm.{name}'
        elif id_column in columns and conn.execute('SELECT to_regclass(%s)', (table,)).fetchone()[0] is not None:
            expressions[name] = expression
            joins.append(f'LEFT JOIN {table} AS {alias} ON {condition}')
        else:
            return None
    return expressions, ' '.join(joins)


def read_lms_reference_records():
    with lms_source_connection() as conn:
        columns = dict(conn.execute(
            "SELECT column_name,data_type FROM information_schema.columns WHERE table_schema='curriculum' AND table_name='modules'").fetchall())
        normalised = 'programme_name' not in columns
        if normalised:
            names = lms_normalised_name_sql(conn, columns, ('programme_name',))
            if names is None:
                raise LmsReferenceSourceError('The LMS modules schema does not match the verified programme/module/date mapping.')
        required = tuple(field for field in SOURCE_FIELDS if field != 'start_date' and not (normalised and field == 'programme_name'))
        created_type = columns.get('created_at')
        if (any(field not in columns for field in required)
                or columns['end_date'] != 'date'
                or ('start_date' in columns and columns['start_date'] != 'date')
                or (created_type is not None and created_type not in (
                    'date', 'timestamp without time zone', 'timestamp with time zone'))
                or ('start_date' not in columns and created_type is None)):
            raise LmsReferenceSourceError('The LMS modules schema does not match the verified programme/module/date mapping.')
        fields = [field if field in columns else 'NULL' for field in SOURCE_FIELDS]
        created_date = ('(created_at AT TIME ZONE \'UTC\')::date'
                        if created_type == 'timestamp with time zone' else
                        'created_at::date' if created_type else 'NULL')
        if normalised:
            # The normalised LMS keeps archived modules with status != 'active' (the Module
            # Builder lists only active ones) and counts delivery weeks in curriculum.weeks.
            expressions, joins = names
            fields = [expressions['programme_name'] if field == 'programme_name' else f'm.{field}' if field in columns else 'NULL'
                      for field in SOURCE_FIELDS]
            created_date = created_date.replace('created_at', 'm.created_at')
            active_only = "WHERE m.status = 'active'" if 'status' in columns else ''
            has_weeks = conn.execute("SELECT to_regclass('curriculum.weeks')").fetchone()[0] is not None
            weeks = 'coalesce(wk.total, 0)' if has_weeks else '0'
            if has_weeks:
                joins += (" LEFT JOIN (SELECT module_catalogue_id, count(*) AS total FROM curriculum.weeks"
                          " WHERE coalesce(status, 'active') <> 'inactive' GROUP BY module_catalogue_id) AS wk"
                          " ON wk.module_catalogue_id = m.module_catalogue_id")
            rows = conn.execute('SELECT ' + ','.join([*fields, created_date, weeks]) + ' FROM curriculum.modules AS m '
                                + joins + f' {active_only} ORDER BY m.module_catalogue_id').fetchall()
            expected = conn.execute(f'SELECT count(*) FROM curriculum.modules AS m {active_only}').fetchone()[0]
        else:
            rows = [(*row, None) for row in conn.execute('SELECT ' + ','.join([*fields, created_date])
                                + ' FROM curriculum.modules ORDER BY module_catalogue_id').fetchall()]
            expected = conn.execute('SELECT count(*) FROM curriculum.modules').fetchone()[0]
        if len(rows) != expected:
            raise LmsReferenceSourceError('The complete LMS reference could not be read.')
    records, identifiers = [], set()
    for source_id, programme_id, programme, module, start, end, created_date, weeks in rows:
        if source_id is None or not str(source_id).strip() or str(source_id) in identifiers:
            raise LmsReferenceSourceError('LMS module identifiers must be present and unique. No reference was saved.')
        identifiers.add(str(source_id))
        for value in (start, end, created_date):
            if value is not None and (not isinstance(value, date) or isinstance(value, datetime)):
                raise LmsReferenceSourceError('LMS module dates must be date-only values.')
        effective_start = start if start is not None else created_date
        record = {'sourceModuleId': str(source_id),
                        'sourceProgrammeId': str(programme_id) if programme_id is not None else None,
                        'programme': programme, 'module': module,
                        'startDate': effective_start.isoformat() if effective_start is not None else None,
                        'endDate': end.isoformat() if end is not None else None}
        if start is None and created_date is not None:
            record['startDateSource'] = 'created_at'
        if end is None and effective_start is not None and weeks:
            # No end date in the LMS: estimate it from the module's delivery weeks so it can be shown.
            record['endDate'] = (effective_start + timedelta(days=int(weeks) * 7 - 1)).isoformat()
            record['endDateSource'] = 'weeks'
            record['weeks'] = int(weeks)
        records.append(record)
    return records


def read_lms_tutor_names(module_ids):
    if not module_ids:
        return {}
    with lms_source_connection() as conn:
        column = conn.execute("SELECT data_type FROM information_schema.columns "
                              "WHERE table_schema='curriculum' AND table_name='modules' "
                              "AND column_name='tutor_name'").fetchone()
        if not column:
            return read_normalised_lms_tutor_names(conn, module_ids)
        if column[0] not in ('character varying', 'text', 'character'):
            raise LmsReferenceSourceError('The LMS tutor name field has an unsupported format.')
        rows = conn.execute('SELECT module_catalogue_id,tutor_name FROM curriculum.modules '
                            'WHERE module_catalogue_id::text = ANY(%s)', (module_ids,)).fetchall()
    return {str(module_id): (name or '').strip() for module_id, name in rows}


def read_normalised_lms_tutor_names(conn, module_ids):
    names = lms_normalised_name_sql(conn, lms_module_columns(conn), ('tutor_name',))
    if names is None:
        return {}
    expressions, joins = names
    rows = conn.execute('SELECT m.module_catalogue_id,' + expressions['tutor_name'] + ' FROM curriculum.modules AS m '
                        + joins + ' WHERE m.module_catalogue_id::text = ANY(%s)', (module_ids,)).fetchall()
    return {str(module_id): (name or '').strip() for module_id, name in rows}


def read_lms_cohorts(module_ids):
    if not module_ids:
        return {}
    with lms_source_connection() as conn:
        columns = {row[0] for row in conn.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_schema='curriculum' "
            "AND table_name='modules' AND column_name IN ('cohort_id','cohort_name','group_name')").fetchall()}
        if 'cohort_id' in columns and 'cohort_name' not in columns and 'group_name' not in columns:
            normalised = read_normalised_lms_cohorts(conn, module_ids)
            if normalised is not None:
                return normalised
        if not columns:
            return {}
        fields = [field if field in columns else 'NULL' for field in ('cohort_id', 'cohort_name', 'group_name')]
        rows = conn.execute('SELECT module_catalogue_id,' + ','.join(fields)
                            + ' FROM curriculum.modules WHERE module_catalogue_id::text = ANY(%s)',
                            (module_ids,)).fetchall()
    return {str(module_id): {'cohortId': str(cohort_id) if cohort_id is not None else None,
                            'cohortName': (cohort_name or '').strip(),
                            'groupName': (group_name or '').strip()}
            for module_id, cohort_id, cohort_name, group_name in rows}


def read_normalised_lms_cohorts(conn, module_ids):
    columns = lms_module_columns(conn)
    if 'cohort_id' not in columns and 'group_id' not in columns:
        return None
    names = lms_normalised_name_sql(conn, columns, ('cohort_name', 'group_name'))
    if names is None:
        return None
    expressions, joins = names
    rows = conn.execute(f"SELECT m.module_catalogue_id,m.cohort_id,{expressions['cohort_name']},{expressions['group_name']} "
                        'FROM curriculum.modules AS m ' + joins
                        + ' WHERE m.module_catalogue_id::text = ANY(%s)', (module_ids,)).fetchall()
    return {str(module_id): {'cohortId': str(cohort_id) if cohort_id is not None else None,
                            'cohortName': (cohort_name or '').strip(),
                            'groupName': (group_name or '').strip()}
            for module_id, cohort_id, cohort_name, group_name in rows}


def read_lms_holidays():
    try:
        with lms_source_connection('curriculum.england_holidays') as conn:
            rows = conn.execute(
                'SELECT id,title,holiday_date FROM curriculum.england_holidays '
                'ORDER BY holiday_date,id').fetchall()
    except LmsReferenceSourceError as error:
        if error.code != 'lms_source_table_missing':
            raise
        # The normalised LMS keeps official England holidays in curriculum.calendar_holidays.
        with lms_source_connection('curriculum.calendar_holidays') as conn:
            rows = conn.execute(
                "SELECT id,label,start_date FROM curriculum.calendar_holidays "
                "WHERE source_kind = 'england_official' AND NOT coalesce(is_archived, false) "
                "AND NOT coalesce(is_system_marker, false) ORDER BY start_date,id").fetchall()
    holidays = []
    for ident, title, holiday_date in rows:
        if not isinstance(holiday_date, date) or isinstance(holiday_date, datetime):
            raise LmsReferenceSourceError('LMS holiday dates must be date-only values.')
        holidays.append({
            'id': f'lms-holiday:{ident}', 'label': title,
            'startDate': holiday_date.isoformat(), 'endDate': holiday_date.isoformat(),
            'type': 'Bank holiday', 'color': '#8B5CF6',
        })
    return holidays


@never_cache
@vary_on_cookie
def training_plan_lms_holidays(request):
    """Live read-only holiday overlay, separate from the immutable module capture."""
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated or not user.is_active:
        return JsonResponse({'detail': 'Sign in to view LMS holidays.'}, status=401)
    if request.method != 'GET':
        response = JsonResponse({'detail': 'LMS holidays are read only.'}, status=405)
        response['Allow'] = 'GET'
        return response
    try:
        return JsonResponse({'holidays': read_lms_holidays()})
    except LmsReferenceSourceError as error:
        return lms_source_error_response(error, 'LMS holidays could not be loaded. Please retry.')


def read_lms_session_counts(module_ids):
    if not module_ids:
        return {}
    with lms_source_connection() as conn:
        column = conn.execute("SELECT data_type FROM information_schema.columns "
                              "WHERE table_schema='curriculum' AND table_name='modules' "
                              "AND column_name='sessions_number'").fetchone()
        if not column:
            return {}
        if column[0] not in ('smallint', 'integer', 'bigint'):
            raise LmsReferenceSourceError('The LMS session count field has an unsupported format.')
        rows = conn.execute('SELECT module_catalogue_id,sessions_number FROM curriculum.modules '
                            'WHERE module_catalogue_id::text = ANY(%s)', (module_ids,)).fetchall()
    return {str(module_id): count if count is not None and count >= 0 else None
            for module_id, count in rows}


@never_cache
@vary_on_cookie
def training_plan_lms_session_counts(request):
    """Read module counts separately, without changing the immutable date capture."""
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated or not user.is_active:
        return JsonResponse({'detail': 'Sign in to view LMS session counts.'}, status=401)
    if request.method != 'GET':
        response = JsonResponse({'detail': 'LMS session counts are read only.'}, status=405)
        response['Allow'] = 'GET'
        return response
    try:
        reference = TrainingPlanLmsReference.objects.filter(pk=1).first()
        module_ids = [str(row['sourceModuleId']) for row in reference.records] if reference else []
        return JsonResponse({'sessionCounts': read_lms_session_counts(module_ids)})
    except LmsReferenceSourceError as error:
        return lms_source_error_response(error, 'LMS session counts could not be loaded. Please retry.')
    except DatabaseError:
        return JsonResponse({'detail': 'LMS session counts could not be loaded. Please retry.'}, status=503)


@never_cache
@vary_on_cookie
def training_plan_lms_cohorts(request):
    """Read cohort labels by source module ID without changing the captured dates."""
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated or not user.is_active:
        return JsonResponse({'detail': 'Sign in to view LMS cohorts.'}, status=401)
    if request.method != 'GET':
        response = JsonResponse({'detail': 'LMS cohorts are read only.'}, status=405)
        response['Allow'] = 'GET'
        return response
    try:
        reference = TrainingPlanLmsReference.objects.filter(pk=1).first()
        module_ids = [str(row['sourceModuleId']) for row in reference.records] if reference else []
        return JsonResponse({'cohorts': read_lms_cohorts(module_ids)})
    except LmsReferenceSourceError as error:
        return lms_source_error_response(error, 'LMS cohorts could not be loaded. Please retry.')
    except DatabaseError:
        return JsonResponse({'detail': 'LMS cohorts could not be loaded. Please retry.'}, status=503)


@never_cache
@vary_on_cookie
def training_plan_lms_tutors(request):
    """Read current LMS names separately, leaving the immutable date capture intact."""
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated or not user.is_active:
        return JsonResponse({'detail': 'Sign in to view LMS tutor names.'}, status=401)
    if request.method != 'GET':
        response = JsonResponse({'detail': 'LMS tutor names are read only.'}, status=405)
        response['Allow'] = 'GET'
        return response
    try:
        reference = TrainingPlanLmsReference.objects.filter(pk=1).first()
        module_ids = [str(row['sourceModuleId']) for row in reference.records] if reference else []
        return JsonResponse({'tutorNames': read_lms_tutor_names(module_ids)})
    except LmsReferenceSourceError as error:
        return lms_source_error_response(error, 'LMS tutor names could not be loaded. Please retry.')
    except DatabaseError:
        return JsonResponse({'detail': 'LMS tutor names could not be loaded. Please retry.'}, status=503)


def reference_payload(record):
    return {'id': record.id, 'createdAt': record.created_at.isoformat(),
            'createdBy': record.created_by, 'count': len(record.records),
            'contentSha256': record.content_sha256, 'records': record.records}


@never_cache
@vary_on_cookie
def training_plan_lms_reference(request):
    # Match the existing Training Plan's signed-in viewer scope. It currently has
    # no programme/tenant-specific row restriction; no new role or permission.
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated or not user.is_active:
        return JsonResponse({'detail': 'Sign in to view the LMS reference.'}, status=401)
    if request.method not in ('GET', 'POST'):
        response = JsonResponse({'detail': 'The LMS reference is read only; replacement and mutation are not supported.'}, status=405)
        response['Allow'] = 'GET, POST'
        return response
    if request.method == 'POST':
        access = get_user_access_payload(user)
        if not ('login.add_training_plan' in access.get('permissions', []) or
                access.get('operationsAccess') or access.get('adminAccess')):
            return JsonResponse({'detail': 'Training Plan management permission is required to capture the LMS reference.'}, status=403)
        try:
            body = json.loads(request.body or b'{}')
        except (ValueError, UnicodeDecodeError):
            return JsonResponse({'detail': 'Expected an empty JSON object.'}, status=400)
        if body != {} or request.GET:
            return JsonResponse({'detail': 'Capture accepts no client records or filters; it reads all authorised LMS modules.'}, status=400)
    try:
        existing = TrainingPlanLmsReference.objects.filter(pk=1).first()
        if request.method == 'GET':
            return JsonResponse({'reference': reference_payload(existing) if existing else None})
        if existing:
            return JsonResponse({'detail': 'An LMS reference already exists and cannot be replaced.'}, status=409)
        records = read_lms_reference_records()
        digest = hashlib.sha256(json.dumps(records, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()
        # The complete capture is a single INSERT. A fixed primary key arbitrates
        # simultaneous captures without ever updating/replacing an existing row.
        with transaction.atomic():
            record = TrainingPlanLmsReference.objects.create(id=1, records=records,
                created_by={'id': str(user.pk), 'name': user.get_full_name().strip() or user.username},
                content_sha256=digest)
        return JsonResponse({'reference': reference_payload(record)}, status=201)
    except LmsReferenceSourceError as error:
        return lms_source_error_response(error, str(error))
    except IntegrityError:
        return JsonResponse({'detail': 'Another manager captured the LMS reference first. The existing reference was preserved.'}, status=409)
    except DatabaseError as error:
        # PostgreSQL's undefined_table identifies an unapplied storage migration.
        # Do not expose the underlying exception, SQL or connection details.
        if getattr(error.__cause__, 'sqlstate', None) == '42P01':
            return JsonResponse({
                'code': 'reference_storage_not_ready',
                'detail': 'LMS reference storage has not been set up. Ask an administrator to complete setup.',
            }, status=503)
        detail = ('Reference storage is unavailable. Retry loading the reference.'
                  if request.method == 'GET' else
                  'Reference storage is unavailable. Reload the reference to check whether the capture was saved before trying again.')
        return JsonResponse({'code': 'reference_storage_unavailable', 'detail': detail}, status=503)


def reference_digest(records):
    return hashlib.sha256(json.dumps(records, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()


def recapture_lms_reference(replaced_by):
    """Replace the LMS reference with a fresh capture, archiving the previous one first.

    The LMS is read before anything is written, so a failed read leaves the current
    reference untouched. Archive, delete and insert happen in one transaction.
    """
    records = read_lms_reference_records()
    digest = reference_digest(records)
    with transaction.atomic():
        if connection.vendor == 'postgresql':
            with connection.cursor() as cursor:
                cursor.execute("SELECT set_config('kbc.lms_reference_recapture', 'on', true)")
        existing = TrainingPlanLmsReference.objects.select_for_update().filter(pk=1).first()
        if existing:
            TrainingPlanLmsReferenceHistory.objects.create(
                captured_at=existing.created_at, captured_by=existing.created_by,
                records=existing.records, content_sha256=existing.content_sha256, replaced_by=replaced_by)
            existing.delete()
        record = TrainingPlanLmsReference.objects.create(id=1, records=records, created_by=replaced_by, content_sha256=digest)
    return record


@never_cache
@vary_on_cookie
def training_plan_lms_reference_recapture(request):
    """Replace the captured LMS reference with the LMS as it is now; the old capture is archived."""
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated or not user.is_active:
        return JsonResponse({'detail': 'Sign in to recapture the LMS reference.'}, status=401)
    if request.method != 'POST':
        response = JsonResponse({'detail': 'Use POST to recapture the LMS reference.'}, status=405)
        response['Allow'] = 'POST'
        return response
    access = get_user_access_payload(user)
    if not ('login.add_training_plan' in access.get('permissions', []) or
            access.get('operationsAccess') or access.get('adminAccess')):
        return JsonResponse({'detail': 'Training Plan management permission is required to recapture the LMS reference.'}, status=403)
    try:
        body = json.loads(request.body or b'{}')
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({'detail': 'Expected an empty JSON object.'}, status=400)
    if body != {} or request.GET:
        return JsonResponse({'detail': 'Recapture accepts no client records or filters; it reads all active LMS modules.'}, status=400)
    try:
        record = recapture_lms_reference({'id': str(user.pk), 'name': user.get_full_name().strip() or user.username})
        return JsonResponse({'reference': reference_payload(record)}, status=201)
    except LmsReferenceSourceError as error:
        return lms_source_error_response(error, str(error))
    except DatabaseError:
        return JsonResponse({'code': 'reference_storage_unavailable',
                             'detail': 'The LMS reference could not be replaced. The previous capture was kept.'}, status=503)
