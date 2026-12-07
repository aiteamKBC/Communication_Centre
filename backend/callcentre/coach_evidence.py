"""Evidence on a coach's desk: one optional file attached to an action (a missed lecture marked as caught up, an
authorised absence marked or cancelled, the calls stopped or allowed again). The file is kept in Azure Blob
Storage (azure_blob.py), under ``<evidence prefix>/<coach email>/<year-month>/``; its record
(``callcenter_coach_evidence``, append-only) says where, and the log entry names it in ``details['evidence']``. Without
the storage set up, no file is taken.

The file's type is taken from its name, never from what the browser says, and only the types in ``TYPES`` are kept.
It is always sent back through this server as a download (``attachment``, ``nosniff``), so a file is never opened as
a page of this site. A coach downloads only evidence on their own desk; a director any.
"""
import hashlib
import re
from pathlib import PurePath
from urllib.parse import quote

from django.http import HttpResponse, JsonResponse
from django.utils import timezone

from . import azure_blob
from .azure_blob import StorageError
from .models import CoachEvidence
from .rules import email_key

MAX_BYTES = 10 * 1024 * 1024
TYPES = {
    'pdf': 'application/pdf', 'png': 'image/png', 'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'gif': 'image/gif',
    'webp': 'image/webp', 'heic': 'image/heic', 'doc': 'application/msword',
    'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'xls': 'application/vnd.ms-excel', 'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    'txt': 'text/plain', 'csv': 'text/csv', 'eml': 'message/rfc822', 'msg': 'application/vnd.ms-outlook',
}
ALLOWED = 'PDF, image (PNG, JPG, GIF, WebP, HEIC), Word, Excel, CSV, text or email (.eml, .msg)'
UNSAFE = re.compile(r'[\x00-\x1f\x7f"\\/:*?<>|#%]+')
NOT_SET_UP = 'Evidence files cannot be kept yet: file storage is not set up for the Engagement Centre.'


def file_name(name):
    """The file's own name, without folders or characters a download header or a disk would choke on."""
    name = UNSAFE.sub('_', PurePath(str(name or '').replace('\\', '/')).name).strip(' ._')
    stem, dot, extension = name.rpartition('.')
    return f'{stem[:150]}{dot}{extension[:10]}' if dot else name[:160]


def checked(upload):
    """(name, content type, bytes) of an uploaded evidence file; ValueError when it cannot be kept."""
    name = file_name(getattr(upload, 'name', ''))
    extension = name.rpartition('.')[2].lower() if '.' in name else ''
    if extension not in TYPES:
        raise ValueError(f'Evidence must be a {ALLOWED} file.')
    if upload.size > MAX_BYTES:
        raise ValueError('Evidence must be 10 MB or smaller.')
    content = upload.read(MAX_BYTES + 1)
    if not content:
        raise ValueError('The evidence file is empty.')
    if len(content) > MAX_BYTES:
        raise ValueError('Evidence must be 10 MB or smaller.')
    return name, TYPES[extension], content


def set_up():
    return azure_blob.configured()


def store(upload, coach_email, learner_email, actor, role):
    """Put an uploaded file in storage as evidence on the coach's desk and record it; None when no file was sent.
    Called inside the action's transaction: when storage refuses the file, the action is not saved either."""
    if upload is None:
        return None
    if not set_up():
        raise ValueError(NOT_SET_UP)
    name, content_type, content = checked(upload)
    digest, now = hashlib.sha256(content).hexdigest(), timezone.localtime()
    coach = email_key(coach_email)
    try:
        kept = azure_blob.upload(f'{coach}/{now:%Y-%m}/{now:%Y%m%d-%H%M%S}-{digest[:8]}-{name}', content, content_type)
    except StorageError as exc:
        raise ValueError(f'The evidence file could not be saved ({exc}). Nothing was saved: try again, '
                         'or save without the file.') from exc
    return CoachEvidence.objects.create(
        coach_email=coach, learner_email=email_key(learner_email), uploaded_by=actor, uploaded_role=role,
        file_name=name, content_type=content_type, size=len(content), sha256=digest,
        storage_account=kept['account'], container=kept['container'], blob_name=kept['name'])


def summary(evidence):
    """What the coach log and the desk show of a file: None when there is none."""
    if evidence is None:
        return None
    return {'id': evidence.pk, 'name': evidence.file_name, 'size': evidence.size}


def download(evidence_id, coach=None):
    """The file as a download: the evidence on ``coach``'s desk only, or (``coach`` None, a director) any.
    CoachEvidence.DoesNotExist when there is no such file for them."""
    files = CoachEvidence.objects.filter(pk=evidence_id)
    if coach is not None:
        files = files.filter(coach_email=email_key(coach))
    evidence = files.get()
    try:
        content = azure_blob.download(evidence.storage_account, evidence.container, evidence.blob_name)
    except StorageError as exc:
        return JsonResponse({'detail': f'The file could not be fetched from storage ({exc}). Try again later.'},
                            status=502)
    response = HttpResponse(content, content_type=evidence.content_type)
    response['Content-Disposition'] = f"attachment; filename*=UTF-8''{quote(evidence.file_name)}"
    response['X-Content-Type-Options'] = 'nosniff'
    response['Content-Security-Policy'] = "default-src 'none'; sandbox"
    response['Cache-Control'] = 'private, no-store'
    return response
