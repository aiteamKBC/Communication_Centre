import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, SimpleTestCase

from . import azure_blob, coach_centre, coach_evidence, coach_views
from .azure_blob import StorageError
from .test_coach_centre import directory


def coach_user():
    groups = MagicMock()
    groups.using.return_value.filter.return_value.exists.return_value = True
    return SimpleNamespace(is_authenticated=True, is_active=True, groups=groups, email='sara@kbc.uk', first_name='Sara',
                           last_name='Coach', get_username=lambda: 'sara')


class EvidenceFileTests(SimpleTestCase):
    def test_only_the_allowed_types_up_to_10_mb(self):
        self.assertEqual(coach_evidence.checked(SimpleUploadedFile('Note.PDF', b'%PDF-1', 'text/html')),
                         ('Note.PDF', 'application/pdf', b'%PDF-1'))   # the type is the name's, not the browser's
        for name, content, message in (('page.html', b'<script>', 'must be a'), ('run.exe', b'MZ', 'must be a'),
                                       ('no-extension', b'x', 'must be a'), ('empty.pdf', b'', 'empty'),
                                       ('big.pdf', b'x' * (coach_evidence.MAX_BYTES + 1), '10 MB')):
            with self.subTest(name=name), self.assertRaisesMessage(ValueError, message):
                coach_evidence.checked(SimpleUploadedFile(name, content))

    def test_the_name_is_the_files_own(self):
        self.assertEqual(coach_evidence.file_name('C:\\Users\\sara\\..\\note "1".pdf'), 'note _1_.pdf')
        self.assertEqual(coach_evidence.file_name('../../etc/passwd.txt'), 'passwd.txt')
        self.assertEqual(coach_evidence.file_name('a\r\nb.png'), 'a_b.png')

    def test_no_file_keeps_nothing(self):
        with patch('callcentre.coach_evidence.CoachEvidence.objects.create') as create:
            self.assertIsNone(coach_evidence.store(None, 'sara@kbc.uk', 'amy@learners.uk', 'Sara', 'coach'))
        create.assert_not_called()

    def test_a_file_goes_to_storage_in_the_coachs_folder(self):
        kept = {'account': 'acct', 'container': 'box', 'name': 'coach-evidence/p'}
        with patch('callcentre.coach_evidence.azure_blob.configured', return_value=True), \
                patch('callcentre.coach_evidence.azure_blob.upload', return_value=kept) as upload, \
                patch('callcentre.coach_evidence.CoachEvidence.objects.create', return_value=SimpleNamespace(
                    pk=7, file_name='n.pdf', size=3)) as create:
            stored = coach_evidence.store(SimpleUploadedFile('n.pdf', b'abc'), 'Sara@KBC.uk', 'Amy@learners.uk', 'Sara', 'coach')
        self.assertEqual(coach_evidence.summary(stored), {'id': 7, 'name': 'n.pdf', 'size': 3})
        path, content, content_type = upload.call_args.args
        self.assertRegex(path, r'^sara@kbc\.uk/\d{4}-\d{2}/\d{8}-\d{6}-ba7816bf-n\.pdf$')
        self.assertEqual((content, content_type), (b'abc', 'application/pdf'))
        fields = create.call_args.kwargs
        self.assertEqual((fields['coach_email'], fields['learner_email'], fields['size']), ('sara@kbc.uk', 'amy@learners.uk', 3))
        self.assertEqual((fields['storage_account'], fields['container'], fields['blob_name']),
                         ('acct', 'box', 'coach-evidence/p'))
        self.assertEqual(fields['sha256'], 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad')

    def test_without_storage_or_when_it_refuses_nothing_is_saved(self):
        upload = SimpleUploadedFile('n.pdf', b'abc')
        with patch('callcentre.coach_evidence.azure_blob.configured', return_value=False), \
                patch('callcentre.coach_evidence.CoachEvidence.objects.create') as create:
            with self.assertRaisesMessage(ValueError, 'file storage is not set up'):
                coach_evidence.store(upload, 'sara@kbc.uk', '', 'Sara', 'coach')
        create.assert_not_called()
        with patch('callcentre.coach_evidence.azure_blob.configured', return_value=True), \
                patch('callcentre.coach_evidence.azure_blob.upload', side_effect=StorageError('403')), \
                patch('callcentre.coach_evidence.CoachEvidence.objects.create') as create:
            with self.assertRaisesMessage(ValueError, 'could not be saved'):
                coach_evidence.store(upload, 'sara@kbc.uk', '', 'Sara', 'coach')
        create.assert_not_called()

    def test_always_a_download_and_a_coach_gets_only_their_own(self):
        files = MagicMock()
        files.filter.return_value.filter.return_value.get.return_value = SimpleNamespace(
            storage_account='a', container='c', blob_name='b', content_type='text/plain', file_name='note é.txt')
        with patch('callcentre.coach_evidence.CoachEvidence.objects', files), \
                patch('callcentre.coach_evidence.azure_blob.download', return_value=b'<html>') as fetch:
            response = coach_evidence.download(3, coach='Sara@KBC.uk')
        fetch.assert_called_once_with('a', 'c', 'b')
        files.filter.assert_called_once_with(pk=3)
        files.filter.return_value.filter.assert_called_once_with(coach_email='sara@kbc.uk')
        self.assertEqual(response.content, b'<html>')
        self.assertEqual(response['Content-Disposition'], "attachment; filename*=UTF-8''note%20%C3%A9.txt")
        self.assertEqual(response['X-Content-Type-Options'], 'nosniff')
        self.assertIn('sandbox', response['Content-Security-Policy'])

    def test_a_coach_cannot_download_another_desks_file(self):
        from .models import CoachEvidence
        request = RequestFactory().get('/api/callcentre/coach/evidence/3/')
        request.user = coach_user()
        files = MagicMock()
        files.filter.return_value.filter.return_value.get.side_effect = CoachEvidence.DoesNotExist
        with patch('callcentre.coach_evidence.CoachEvidence.objects', files):
            self.assertEqual(coach_views.coach_evidence_file(request, 3).status_code, 404)
        files.filter.return_value.filter.assert_called_once_with(coach_email='sara@kbc.uk')


class EvidenceOnActionsTests(SimpleTestCase):
    def post(self, path, data, files=None):
        if files is None:
            request = RequestFactory().post(path, json.dumps(data), content_type='application/json')
        else:
            request = RequestFactory().post(path, {'data': json.dumps(data), **files})
        request.user, request._dont_enforce_csrf_checks = coach_user(), True
        return request

    def test_an_action_sent_with_a_file(self):
        request = self.post('/api/callcentre/coach/do-not-call/', {
            'action': 'add', 'learner_email': 'amy@learners.uk', 'reason': 'medical', 'note': 'Off sick', 'until': None},
            {'evidence': SimpleUploadedFile('fit-note.pdf', b'%PDF')})
        with patch('callcentre.coach_views.coach_centre.take_off_lists') as add, \
                patch('callcentre.coach_views.coach_centre.overview', return_value={'learners': []}):
            self.assertEqual(coach_views.coach_do_not_call(request).status_code, 200)
        args = add.call_args.args
        self.assertEqual(args[:7], ('sara@kbc.uk', 'Sara Coach', 'amy@learners.uk', 'medical', 'Off sick', None, 'coach'))
        self.assertEqual((args[7].name, args[7].read()), ('fit-note.pdf', b'%PDF'))

    def test_without_a_file_it_is_optional(self):
        request = self.post('/api/callcentre/coach/absence/', {'action': 'cancel', 'id': 4, 'note': ''})
        with patch('callcentre.coach_views.coach_centre.cancel_absence') as cancel, \
                patch('callcentre.coach_views.coach_centre.overview', return_value={'learners': []}):
            self.assertEqual(coach_views.coach_absence(request).status_code, 200)
        cancel.assert_called_once_with('sara@kbc.uk', 'Sara Coach', 4, '', 'coach', None)

    def test_one_file_only(self):
        request = self.post('/api/callcentre/coach/caught-up/', {'ids': [1]}, {
            'evidence': [SimpleUploadedFile('a.pdf', b'a'), SimpleUploadedFile('b.pdf', b'b')]})
        with patch('callcentre.coach_views.coach_centre.mark_caught_up') as mark:
            response = coach_views.coach_caught_up(request)
        self.assertEqual(response.status_code, 400)
        self.assertIn('one evidence file', json.loads(response.content)['detail'])
        mark.assert_not_called()

    def test_the_file_is_named_in_the_log_and_on_the_closed_case(self):
        tickets = [SimpleNamespace(pk=pk, learner_email='amy.old@aptem.uk', learner_name='Amy Stone', overdue_since=None,
                                   source_data={}) for pk in (1, 2)]
        query = MagicMock()
        query.select_for_update.return_value.filter.return_value.order_by.return_value = tickets
        upload = SimpleUploadedFile('register.png', b'png')
        with patch('callcentre.coach_centre.cached_directory', return_value=directory()), \
                patch('callcentre.coach_centre.open_lectures', return_value=query), \
                patch('callcentre.coach_centre.log') as log, \
                patch('callcentre.coach_centre.close') as close, \
                patch('callcentre.coach_centre.coach_evidence.store',
                      return_value=SimpleNamespace(pk=9, file_name='register.png', size=3)) as store:
            coach_centre.mark_caught_up.__wrapped__('sara@kbc.uk', 'Sara Coach', [1, 2], '', 'coach', upload)
        store.assert_called_once_with(upload, 'sara@kbc.uk', 'amy@learners.uk', 'Sara Coach', 'coach')   # one file
        self.assertEqual(close.call_args.args[4]['evidence_id'], 9)
        self.assertEqual([call.args[6]['evidence'] for call in log.call_args_list],
                         [{'id': 9, 'name': 'register.png', 'size': 3}] * 2)

    def test_nothing_left_to_close_keeps_no_file(self):
        query = MagicMock()
        query.select_for_update.return_value.filter.return_value.order_by.return_value = []
        with patch('callcentre.coach_centre.cached_directory', return_value=directory()), \
                patch('callcentre.coach_centre.open_lectures', return_value=query), \
                patch('callcentre.coach_centre.coach_evidence.store') as store:
            self.assertEqual(coach_centre.mark_caught_up.__wrapped__(
                'sara@kbc.uk', 'Sara', [1], '', 'coach', SimpleUploadedFile('a.pdf', b'a')), 0)
        store.assert_not_called()

    def test_the_desk_shows_each_file_next_to_what_it_is_evidence_of(self):
        entries = MagicMock()
        entries.filter.return_value.exclude.return_value.values_list.return_value = [
            ('caught_up', {'case_id': 1, 'evidence': {'id': 5}}),
            ('absence_cancelled', {'absence_id': 2, 'evidence': {'id': 6}}),
            ('do_not_call_added', {'entry_id': 3, 'evidence': {'id': 7}})]
        with patch('callcentre.coach_centre.CoachLog.objects', entries):
            found = coach_centre.evidence_on_desk('Sara@KBC.uk')
        self.assertEqual(found, {('caught_up', 1): {'id': 5}, ('absence_cancelled', 2): {'id': 6},
                                 ('do_not_call_added', 3): {'id': 7}})
        self.assertEqual(entries.filter.call_args.kwargs['coach_email'], 'sara@kbc.uk')



class AzureBlobTests(SimpleTestCase):
    ENV = {'AZURE_STORAGE_ACCOUNT_NAME': 'acct', 'AZURE_STORAGE_CONTAINER': 'box', 'AZURE_STORAGE_TENANT_ID': 't',
           'AZURE_STORAGE_CLIENT_ID': 'c', 'AZURE_STORAGE_CLIENT_SECRET': 's'}

    def test_set_up_needs_the_account_container_and_app(self):
        with patch.dict('os.environ', self.ENV, clear=True):
            self.assertTrue(azure_blob.configured())
            self.assertEqual(azure_blob.settings()['prefix'], 'coach-evidence')
        with patch.dict('os.environ', {**self.ENV, 'AZURE_STORAGE_CLIENT_SECRET': ''}, clear=True):
            self.assertEqual(azure_blob.missing(), ['AZURE_STORAGE_CLIENT_SECRET'])

    def test_an_upload_goes_under_the_prefix_and_never_replaces_a_file(self):
        with patch.dict('os.environ', {**self.ENV, 'CALLCENTRE_EVIDENCE_PREFIX': '/cc/'}, clear=True),                 patch('callcentre.azure_blob._token', return_value='TOKEN'),                 patch('callcentre.azure_blob.requests.request', return_value=MagicMock(status_code=201)) as put:
            kept = azure_blob.upload('sara@kbc.uk/2026-12/a b.pdf', b'abc', 'application/pdf')
        self.assertEqual(kept, {'account': 'acct', 'container': 'box', 'name': 'cc/sara@kbc.uk/2026-12/a b.pdf'})
        method, url = put.call_args.args
        self.assertEqual((method, url), ('PUT', 'https://acct.blob.core.windows.net/box/cc/sara%40kbc.uk/2026-12/a%20b.pdf'))
        headers = put.call_args.kwargs['headers']
        self.assertEqual((headers['If-None-Match'], headers['x-ms-blob-type'], headers['Authorization']),
                         ('*', 'BlockBlob', 'Bearer TOKEN'))
        self.assertEqual(put.call_args.kwargs['data'], b'abc')

    def test_a_refused_upload_or_download_raises(self):
        with patch.dict('os.environ', self.ENV, clear=True),                 patch('callcentre.azure_blob._token', return_value='TOKEN'),                 patch('callcentre.azure_blob.requests.request', return_value=MagicMock(status_code=409)):
            with self.assertRaisesMessage(StorageError, 'refused the file (409)'):
                azure_blob.upload('a.pdf', b'abc', 'application/pdf')
            with self.assertRaisesMessage(StorageError, 'could not send the file (409)'):
                azure_blob.download('acct', 'box', 'a.pdf')
