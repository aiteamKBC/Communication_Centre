from django.db import migrations, models

# The reference stays read only. Only an explicit recapture, which archives the previous
# capture first, may replace it: it sets `kbc.lms_reference_recapture` for its own transaction.
ALLOW_RECAPTURE = '''
    CREATE OR REPLACE FUNCTION training_plan_lms_reference_immutable() RETURNS trigger
    LANGUAGE plpgsql AS $$ BEGIN
        IF current_setting('kbc.lms_reference_recapture', true) = 'on' THEN
            RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
        END IF;
        RAISE EXCEPTION 'LMS reference is read only' USING ERRCODE='23514';
    END $$;
    CREATE FUNCTION training_plan_lms_reference_history_immutable() RETURNS trigger
    LANGUAGE plpgsql AS $$ BEGIN
        RAISE EXCEPTION 'LMS reference history is read only' USING ERRCODE='23514';
    END $$;
    CREATE TRIGGER training_plan_lms_reference_history_immutable
    BEFORE UPDATE OR DELETE ON training_plan_lms_reference_history
    FOR EACH ROW EXECUTE FUNCTION training_plan_lms_reference_history_immutable();
'''

RESTORE_READ_ONLY = '''
    DROP TRIGGER IF EXISTS training_plan_lms_reference_history_immutable ON training_plan_lms_reference_history;
    DROP FUNCTION IF EXISTS training_plan_lms_reference_history_immutable();
    CREATE OR REPLACE FUNCTION training_plan_lms_reference_immutable() RETURNS trigger
    LANGUAGE plpgsql AS $$ BEGIN
        RAISE EXCEPTION 'LMS reference is read only' USING ERRCODE='23514';
    END $$;
'''


def allow_recapture(apps, schema_editor):
    if schema_editor.connection.vendor == 'postgresql':
        schema_editor.execute(ALLOW_RECAPTURE)


def restore_read_only(apps, schema_editor):
    if schema_editor.connection.vendor == 'postgresql':
        schema_editor.execute(RESTORE_READ_ONLY)


class Migration(migrations.Migration):
    dependencies = [('api', '0026_training_plan_lms_reference')]
    operations = [
        migrations.CreateModel(
            name='TrainingPlanLmsReferenceHistory',
            fields=[
                ('id', models.BigAutoField(primary_key=True, serialize=False)),
                ('captured_at', models.DateTimeField()),
                ('captured_by', models.JSONField()),
                ('records', models.JSONField()),
                ('content_sha256', models.CharField(max_length=64)),
                ('replaced_at', models.DateTimeField(auto_now_add=True)),
                ('replaced_by', models.JSONField()),
            ],
            options={'db_table': 'training_plan_lms_reference_history', 'ordering': ['-replaced_at']},
        ),
        migrations.RunPython(allow_recapture, restore_read_only),
    ]
