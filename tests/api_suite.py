"""Authenticated API boundary tests. Connect only to ephemeral loopback fixtures."""
import contextlib
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.parse import urlencode
from uuid import uuid4

from dms import DocumentLibrary, library, registry, tokens
from dms.web import server
from fixtures import files
from http_suite import audit

BASE = '/api/v1/documents'


class API(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir='data')
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.lib = DocumentLibrary(self.root)
        self.lib.init()
        self.category = self.lib.create_category('Archive')
        self.first = self.lib.register(files[0], 'Context', 'Projects/A', '', ['A, B', 'C'],
                                       None, category_id=self.category)
        self.key = self.first['document_id']
        self.path = BASE+'/'+self.key
        self.lib.submit_revision(self.key, files[1], '')
        self.lib.submit_revision(self.key, files[2], 'New note · 3')
        self.other = self.lib.register(files[3], 'Other', 'Projects', 'Test')
        self.credential = self.issue('Local-RAG', 'active-read')
        self.host = 'fixture.test:8675'
        self.origin = 'https://'+self.host
        with patch.dict(os.environ, DMS_PUBLIC_ORIGIN=self.origin):
            self.http = server(self.root, 0)
        thread = threading.Thread(target=self.http.serve_forever, args=(0.02,))
        thread.start()
        self.addCleanup(self.http.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.http.shutdown)

    def issue(self, application, profile):
        return tokens.manage(self.root, 'issue', application=application, profile=profile)

    def call(self, path, status=200, code=None, *, method='GET', auth=None, host=None, body=None):
        with contextlib.closing(http.client.HTTPConnection('127.0.0.1', self.http.server_port, timeout=20)) as conn:
            conn.putrequest(method, path, skip_host=True)
            conn.putheader('Host', host or self.host)
            if auth is None:
                auth = ['Bearer '+self.credential['token']]
            for header in auth:
                conn.putheader('Authorization', header)
            if body is not None:
                conn.putheader('Origin', self.origin)
                conn.putheader('Content-Type', 'application/x-www-form-urlencoded')
                conn.putheader('Content-Length', str(len(body)))
            conn.endheaders(body)
            res = conn.getresponse()
            data = res.read()
            self.headers = res.headers
            self.assertEqual(res.status, status)
            self.assertEqual(self.headers['Cache-Control'], 'no-store')
            if method == 'HEAD':
                self.assertFalse(data)
                return
            self.assertEqual(len(data), int(self.headers['Content-Length']))
            if not path.startswith('/api/') or self.headers.get_content_type() == 'application/octet-stream':
                return data
            self.assertEqual(self.headers.get_content_type(), 'application/json')
            self.assertNotIn(str(self.root).encode(), data)
            self.assertNotIn(b'storage_path', data)
            self.assertNotIn(b'accepted_revision_ids', data)
            obj = json.loads(data)
            self.assertEqual(obj['api_version'], 'v1')
            if code:
                self.assertEqual(obj['error']['code'], code)
                self.assertNotIn('complete', obj)
                self.assertNotIn('documents', obj)
            return obj

    def test_API_V01_to_V05_UI_V06(self):
        self.lib.update_metadata(self.key, name='Renamed')
        self.lib.rename_category(self.category, 'Renamed category')
        self.lib.set_category_active(self.category, False)
        self.assertIn(b'1 of 2', self.call('/?q=Other', auth=[]))
        inventory = self.call(BASE)
        self.assertIs(inventory['complete'], True)
        self.assertEqual(inventory['document_count'], 2)
        docs = {d['document_id']: d for d in inventory['documents']}
        self.assertEqual(list(docs), sorted([self.key, self.other['document_id']]))
        self.assertIsNone(docs[self.other['document_id']]['category'])
        self.assertIsNone(docs[self.other['document_id']]['category_id'])
        self.assertEqual(docs[self.other['document_id']]['organizational_associations'], [])
        detail = self.call(self.path)
        history = detail.pop('revisions')
        detail.pop('api_version')
        self.assertEqual(detail, docs[self.key])
        self.assertEqual(detail['category_id'], self.category)
        self.assertEqual(detail['category'], 'Renamed category')
        self.assertEqual(detail['document_name'], 'Renamed')
        self.assertEqual(detail['organizational_associations'], ['A, B', 'C'])
        self.assertEqual(detail['purpose'], '')
        self.assertEqual(detail['registered_at'], self.first['registered_at'])
        self.assertEqual(detail['current_revision'], 3)
        self.assertEqual(detail['current_revision_id'], history[2]['revision_id'])
        self.assertEqual([r['revision_note'] for r in history], [None, '', 'New note · 3'])
        for actual, expected in zip(history, self.lib.list_revisions(self.key), strict=True):
            self.assertEqual(actual, {k:v for k,v in expected.items() if k != 'storage_path'})

    def test_API_V06_V07_bytes(self):
        history = self.call(self.path)['revisions']
        self.lib.submit_revision(self.key, files[4])
        for i, revision in enumerate(history, 1):
            data = self.call(f'{self.path}/revisions/{i}/content')
            self.assertEqual(data, files[i-1].read_bytes())
            self.assertEqual(len(data), revision['file_size'])
            self.assertEqual(hashlib.sha256(data).hexdigest(), revision['sha256'])
            self.assertEqual(self.headers['X-DMS-Revision-ID'], revision['revision_id'])
            self.assertEqual(self.headers['X-DMS-SHA256'], revision['sha256'])
            self.assertIn("filename*=UTF-8''", self.headers['Content-Disposition'])
        self.assertEqual(self.call(self.path+'/revisions/4/content'), files[4].read_bytes())

    def test_API_V07_V08_partial(self):
        stray = self.lib.home/'stray'
        stray.write_text('unexpected')
        self.call(BASE, 503, 'inventory_incomplete')
        stray.unlink()
        original = self.lib.folder(self.first)/'0001/original'/files[0].name
        original.write_bytes(b'broken')
        self.call(self.path+'/revisions/1/content', 500, 'integrity_failure')
        self.call(BASE, 503, 'inventory_incomplete')
        original.unlink()
        self.assertTrue(self.lib.rebuild_registry(allow_incomplete=True)['installed'])
        self.call(BASE, 503, 'inventory_incomplete')
        self.call(self.path, 500, 'integrity_failure')

    def test_API_V08_registry(self):
        with registry.connect(self.lib.db) as db:
            db.execute("UPDATE documents SET purpose='different'")
        self.call(BASE, 503, 'inventory_incomplete')
        self.call(self.path, 500, 'integrity_failure')
        self.lib.db.unlink()
        self.call(BASE, 503, 'inventory_incomplete')
        self.call(self.path, 503, 'service_unavailable')

    def test_API_V09_errors(self):
        self.call(BASE+'?page=1', 400, 'invalid_request')
        self.call(BASE+'/bad', 400, 'invalid_document_id')
        self.call(BASE+'/'+str(uuid4()), 404, 'document_not_found')
        self.call(self.path+'/revisions/0/content', 400, 'invalid_revision_sequence')
        self.call(self.path+'/revisions/9/content', 404, 'revision_not_found')
        self.call('/api/v1/trash', 404, 'endpoint_not_found')
        self.call(BASE, 403, 'invalid_host', host='other.test')
        with patch.object(self.http, 'origin', 'http://127.0.0.1'):
            self.call(BASE, 503, 'service_unavailable')

    def test_API_V10_V14_credentials(self):
        bearer = 'Bearer '+self.credential['token']
        with contextlib.redirect_stderr(io.StringIO()) as logs:
            for path in (BASE, self.path, self.path+'/revisions/1/content'):
                self.call(path, 401, 'authentication_required', auth=[])
                self.assertIn('Bearer', self.headers['WWW-Authenticate'])
                for headers in (['Basic abc'], ['Bearer bad'], [bearer, bearer]):
                    self.call(path, 401, 'invalid_token', auth=headers)
            self.call(BASE+'?token='+self.credential['token'], 401, 'authentication_required', auth=[])
        self.assertFalse(self.credential['token'] in logs.getvalue())
        replacement = tokens.manage(self.root, 'replace', token_id=self.credential['token_id'])
        self.call(BASE, 401, 'invalid_token')
        self.credential = replacement
        self.call(BASE)
        tokens.manage(self.root, 'revoke', token_id=replacement['token_id'])
        self.lib.rebuild_registry()
        self.call(BASE, 401, 'invalid_token')

    def test_API_V11_V15_isolation(self):
        app = self.issue('Catalog', 'inventory')
        auth = ['Bearer '+app['token']]
        self.call(BASE, auth=auth)
        self.call(self.path, 403, 'insufficient_permission', auth=auth)
        self.call(self.path+'/revisions/1/content', 403, 'insufficient_permission', auth=auth)
        self.call(self.path)
        before = self.lib.document_history(self.key)
        for method in ('POST', 'DELETE', 'PATCH', 'PUT', 'OPTIONS', 'HEAD'):
            self.call(self.path, 405, 'method_not_allowed', method=method)
            self.assertEqual(self.headers['Allow'], 'GET')
        for route in ('/trash', '/categories', '/tokens', '/documents/new', '/documents/'+self.key+'/restore'):
            self.call('/api/v1'+route, 405, 'method_not_allowed', method='POST')
        body = urlencode(dict(token=self.http.token, operation='create', name='Invalid')).encode()
        for route in ('/register', '/categories', '/documents/'+self.key+'/edit',
                      '/documents/'+self.key+'/delete', '/trash/'+self.key+'/restore'):
            self.call(route, 403, method='POST', body=body)
        self.call('/', 403)
        self.assertEqual(self.lib.document_history(self.key), before)
        self.assertEqual(len(self.lib.list_categories()), 3)

    def test_API_V16_lifecycle(self):
        with patch.object(registry, 'remove', side_effect=OSError('stop')), self.assertRaises(OSError):
            self.lib.delete_document(self.key, confirm=True)
        self.call(self.path, 409, 'document_deletion_pending')
        self.assertEqual(self.call(BASE)['document_count'], 1)
        self.assertTrue(self.lib.reconcile(True)['repaired'])
        self.call(self.path, 410, 'document_deleted')
        self.call(self.path+'/revisions/1/content', 410, 'document_deleted')
        self.lib.delete_document(self.other['document_id'], confirm=True)
        self.assertEqual(self.call(BASE), dict(api_version='v1', complete=True, document_count=0, documents=[]))
        with patch.object(registry, 'put', side_effect=OSError('stop')), self.assertRaises(OSError):
            self.lib.restore_document(self.key, confirm=True)
        self.call(self.path, 409, 'document_restore_pending')
        self.assertEqual(self.call(BASE)['documents'], [])
        self.lib.restore_document(self.key, confirm=True)
        self.assertEqual(self.call(BASE)['documents'][0]['document_id'], self.key)
        self.assertEqual(self.call(self.path)['revisions'][0]['revision_id'], self.first['accepted_revision_ids'][0])

    def test_API_V06_consistent_lock(self):
        import fcntl
        original = library.DocumentLibrary._revision_bytes
        held = []
        def verify_lock(lib, revision):
            with (lib.state/'library.lock').open() as handle:
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                held.append(True)
            return original(lib, revision)
        with patch.object(library.DocumentLibrary, '_revision_bytes', verify_lock):
            self.call(self.path+'/revisions/1/content')
        self.assertEqual(held, [True])


    def test_API_V09_credentials_unavailable(self):
        database = self.root/'.api-auth/tokens.sqlite3'
        database.chmod(0o644)
        self.call(BASE, 503, 'service_unavailable')
        database.chmod(0o600)
        database.rename(database.with_suffix('.held'))
        self.call(BASE, 503, 'service_unavailable')
        self.assertFalse(database.exists())

    def test_API_V06_V07_filename_and_zero_length(self):
        source = self.root/'résumé #1.txt'
        source.write_bytes(b'')
        self.lib.submit_revision(self.key, source)
        self.assertEqual(self.call(self.path+'/revisions/4/content'), b'')
        self.assertEqual(self.headers['Content-Disposition'],
                         "attachment; filename*=UTF-8''r%C3%A9sum%C3%A9%20%231.txt")
        self.assertEqual(self.headers['X-DMS-SHA256'], hashlib.sha256(b'').hexdigest())

    def test_API_V09_V15_profiles(self):
        auth = ['Bearer '+self.issue('Metadata', 'metadata')['token']]
        self.call(self.path, auth=auth)
        self.call(self.path+'/revisions/1/content', 403, 'insufficient_permission', auth=auth)
        for bad in ('01', '-1', '1.5', '9223372036854775808'):
            self.call(f'{self.path}/revisions/{bad}/content', 400, 'invalid_revision_sequence')
        self.call(BASE, 400, 'invalid_request', body=b'unexpected')
        for suffix in ('tokens', 'categories', 'trash', 'documents/'+self.key+'/restore'):
            self.call('/api/v1/'+suffix, 404, 'endpoint_not_found')
        self.call('/api/v2/documents', 404, 'endpoint_not_found')


if __name__ == '__main__':
    sys.addaudithook(audit)
    unittest.main(verbosity=2)
