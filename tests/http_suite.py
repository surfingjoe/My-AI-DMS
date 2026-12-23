"""HTTP-specific cases, kept separate from offline DV discovery."""
import http.client
import os
import re
import sys
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path
from urllib.parse import urlencode
from unittest.mock import patch

from dms import DocumentLibrary
from dms.web import server
from fixtures import files


def audit(event,args):
    if event in ('socket.connect','socket.bind'):
        print(event,args[1])
        if args[1][0] != '127.0.0.1':
            raise AssertionError('Non-loopback address')


class Browser(unittest.TestCase):
    def test_UE26_27_28_29_DV053(self):
        p = self.register()
        self.post(p+'/revise',file=('updated.txt',b'updated'),note='Keep this')
        other = self.register(3,new='Elsewhere')
        before = self.lib.document_history(p.split('/')[-1])
        path = p+'/delete'
        self.assertIn(b'Delete Document',self.request(p))
        page = self.request(path)
        for text in ('Context','Projects','<dd>2</dd>','recoverable Trash','>Delete</button>'):
            self.assertIn(text.encode(),page)
        cancel = re.search(b'href="([^"]+)">Cancel</a>',page)[1].decode()
        self.assertEqual(cancel,p)
        self.request(cancel)
        self.assertEqual(before,self.lib.document_history(p.split('/')[-1]))
        self.assertFalse(self.lib.trash.exists())
        proof = re.search(b'name="proof" value="([^"]+)"',page)[1].decode()
        self.post(path,400,proof=proof)
        self.post(path,403,confirm='delete',proof=proof,token='invalid')
        self.post(other+'/delete',400,confirm='delete',proof=proof)
        self.post(p+'/revise',file=('third.txt',b'third'))
        self.post(path,400,confirm='delete',proof=proof)
        proof = re.search(b'name="proof" value="([^"]+)"',self.request(path))[1].decode()
        self.post(path,confirm='delete',proof=proof)
        home = self.headers['Location']
        self.assertTrue(home.startswith('/?'))
        listing = self.request(home)
        self.assertIn(b'Moved Context',listing)
        self.assertIn(other.encode(),listing)
        self.assertNotIn(p.encode(),listing)
        self.assertNotIn(p.encode(),self.request('/?q=Context'))
        self.assertEqual((self.lib.trash/p.split('/')[-1]/'document/0002/original/updated.txt').read_bytes(),b'updated')
        for suffix in ('','/current','/revisions/1','/revisions/2/download'):
            self.assertIn(b'Document deleted',self.request(p+suffix,410))
        new = self.register()
        self.assertNotEqual(p,new)
        self.assertIn(b'Document deleted',self.request(p,410))
        self.assertEqual(self.request(new+'/revisions/1/download'),files[0].read_bytes())

    def test_UI_V10_registry_assets(self):
        import hashlib
        assets = {
            '/tabulator/tabulator.min.js': ('text/javascript', '4e218e8d309e9b704089e7808f5484f5257ea645ba4e4808c0ae13969500d55c'),
            '/tabulator/tabulator.min.css': ('text/css', 'ff598d8e961398e09a8e52ab21740e5ed952c84feebbdacec8f8a362dd3f73db'),
            '/tabulator/LICENSE': ('text/plain', '191a2ee554684e1064c897b432f0e1bc6dfa714ca045d3f6ea2cf692cbd398b7'),
            '/registry.js': ('text/javascript', None),
            '/registry.css': ('text/css', None),
        }
        for url, (mime, sha) in assets.items():
            data = self.request(url)
            self.assertEqual(self.headers.get_content_type(), mime)
            if sha:
                self.assertEqual(hashlib.sha256(data).hexdigest(), sha)
        for path in ('/', '/trash'):
            page = self.request(path)
            for url in assets:
                if not url.endswith('LICENSE'):
                    self.assertIn(url.encode(), page)
            self.assertNotIn(b'/api/', page)
            self.assertNotIn(b'https://', page)
            self.assertIn("script-src 'self'", self.headers['Content-Security-Policy'])
        self.request('/tabulator/../web.py', 404)
        self.assertNotIn(b'tabulator.min', self.request('/register'))

    def test_UI_V04_V07_registry_fallback(self):
        self.assertIn(b'No documents registered', self.request('/'))
        self.meta.update(name='A <title>', purpose='Purpose <script>bad()</script>', associations='A & B')
        path = self.register()
        page = self.request('/?q=purpose&association=A+%26+B&category_id=unclassified')
        for value in (b'A &lt;title&gt;', b'A &amp; B', b'&lt;script&gt;', path.encode(), b'1 of 1 documents'):
            self.assertIn(value, page)
        self.assertNotIn(b'<script>bad()', page)
        self.assertIn(b'No matching documents', self.request('/?q=no-such-query'))

    def test_UE05_23_home(self):
        self.register()
        conflict = self.post('/register',400,('x.txt',b'copy'),existing='Projects',**self.meta)
        for item in ('Cannot register document','Context','Projects','different name','Submit revision'):
            self.assertIn(item.encode(),conflict)
        self.assertEqual(len(self.lib.list_documents()),1)
        with patch.object(self.http.library,'list_documents',side_effect=PermissionError('/private/secret')):
            denied = self.request('/',503)
        self.assertIn(b'Cannot load the registry',denied)
        self.assertIn(b'Access denied',denied)
        for page in (denied,conflict,self.request('/'),self.request('/register'),self.request('/verify')):
            self.assertIn(b'<a href="/">Home</a>',page)
            self.assertNotIn(str(self.root).encode(),page)
            self.assertNotIn(b'/private/',page)
        self.assertIn(b'Choose an existing location',self.post('/register',400,('x.txt',b'x'),
                                                              existing='unknown',**self.meta))

    def test_UE02(self):
        form = self.request('/register')
        self.assertIn(b'<script defer src="/register.js">',form)
        self.assertIn("script-src 'self'",self.headers['Content-Security-Policy'])
        self.assertIn(b'file.files[0].name',self.request('/register.js'))
        p = self.register()
        self.assertNotIn(b'register.js',self.request(p+'/edit'))
        self.assertNotIn(b'register.js',self.request(p+'/revise'))

    def test_UE15_16(self):
        import json
        import sqlite3
        p = self.register()
        key = p.split('/')[-1]
        for n in (2,3):
            self.post(p+'/revise',file=(f'file{n}.txt',b'text'),note=f'Change {n}')
        before, revisions = self.lib.document_history(key)
        self.post(p+'/edit',name='Revised title',purpose='Research',associations='Project: Alpha')
        confirmation = self.request(self.headers['Location'])
        after, updated = self.lib.document_history(key)
        self.assertEqual(after,dict(before,document_name='Revised title'))
        folder = self.lib.home/'Projects/Revised title'
        self.assertEqual(json.loads((folder/'document.json').read_text()),after)
        with closing(sqlite3.connect(self.lib.db)) as db:
            self.assertEqual(db.execute('SELECT document_name FROM documents WHERE document_id=?',(key,)).fetchone(),('Revised title',))
        for old,new in zip(revisions,updated,strict=True):
            self.assertEqual(old,dict(new,storage_path=old['storage_path']))
        self.assertIn(b'Revised title',self.request('/'))
        for page in (confirmation,self.request(p),self.request(p+'/current'),self.request(p+'/revisions/1')):
            self.assertIn(b'<h1>Revised title</h1>',page)
            self.assertIn(b'<a href="/">Home</a>',page)
        rows = re.findall(b'<tr>(.*?)</tr>',confirmation,re.S)
        for n in (2,3):
            row = next(row for row in rows if f'file{n}.txt'.encode() in row)
            self.assertIn(f'Change {n}'.encode(),row)
            self.assertNotIn(f'Change {5-n}'.encode(),row)
        self.assertEqual(self.request(p+'/revisions/1/download'),files[0].read_bytes())

    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir='data')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.lib = DocumentLibrary(self.root/'lib')
        self.lib.init()
        (self.lib.home/'Projects').mkdir()
        self.http = server(self.lib.root,0)
        self.assertEqual(self.http.server_address[0],'127.0.0.1')
        self.port = self.http.server_port
        self.origin = f'http://127.0.0.1:{self.port}'
        thread = threading.Thread(target=self.http.serve_forever,args=(0.02,))
        thread.start()
        self.addCleanup(self.http.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.http.shutdown)
        form = self.request('/register')
        self.token = re.search(b'name="token" value="([^"]+)"',form)[1].decode()
        self.meta = dict(name='Context',purpose='Research',associations='Project: Alpha')

    def request(self,path,status=200,body=None,method=None,**headers):
        with closing(http.client.HTTPConnection("127.0.0.1",self.port,timeout=60)) as conn:
            conn.request(method or ('POST' if body is not None else 'GET'),path,body,headers)
            resp = conn.getresponse()
            self.headers = resp.headers
            data = resp.read()
            self.assertEqual(status,resp.status,data[:500])
            return data

    def post(self,path,status=303,file=None,**values):
        values.setdefault('token',self.token)
        if file:
            filename,data = file
            body = b''
            for k,value in values.items():
                body += f'--testboundary\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{value}\r\n'.encode()
            body += f'--testboundary\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode()
            body += data+b'\r\n--testboundary--\r\n'
            mime = 'multipart/form-data; boundary=testboundary'
        else:
            body,mime = urlencode(values),'application/x-www-form-urlencoded'
        return self.request(path,status,body,Origin=self.origin,**{'Content-Type':mime})

    def register(self,i=0,**location):
        self.post('/register',file=(files[i].name,files[i].read_bytes()),
                  **self.meta,**(location or {'existing':'Projects'}))
        url = self.headers['Location']
        self.assertIn(b'Accepted revision 1',self.request(url))
        return url.split('?')[0]

    def test_HV001_002_003_004_005_007_008_026(self):
        self.assertIn(b'body',self.request('/dms.css'))
        a = self.register()
        b = self.register(3,new='Notebooks/Research')
        self.assertNotEqual(a,b)
        for query in ('q=research','q=context','association=Project%3A+Alpha'):
            self.assertIn(b'2 of 2',self.request('/?'+query))
        listing = self.request('/?location=Projects')
        self.assertIn(a.encode(),listing)
        self.assertNotIn(b.encode(),listing)
        self.assertNotIn(b'https://',listing)
        self.assertIn(b'Requirements.md',self.request(b))
        self.assertNotIn(b'Projects/Context',self.request('/register'))

    def test_HV006_016_017_018_019(self):
        self.register()
        outside = self.root/'outside'
        outside.mkdir()
        file = ('a.txt',b'hello')
        for opts in ({},{'existing':'Projects'},{'new':'../outside'},
                     {'new':str(outside)},{'new':'Projects/Context/0001/original'}):
            self.post('/register',400,file,**self.meta,**opts)
        for name in ('../bad','a\\bad','/bad',''):
            self.post('/register',400,(name,b'x'),**self.meta,new='Here')
        self.request('/register',400,b'bad',Origin=self.origin,
                     **{'Content-Type':'multipart/form-data; boundary=missing'})
        self.request('/documents/bad',404)
        self.request('/register',501,method='PUT')
        self.request('/',403,Host='other')
        self.request('/verify',403,b'x',Origin='http://other')
        self.post('/verify',403,token='bad')
        self.request('/recovery',404)
        (self.lib.home/'link').symlink_to(outside)
        self.post('/register',400,file,new='link',**self.meta)
        self.assertEqual(list(outside.iterdir()),[])

    def test_HV009_010_011_012_027(self):
        p = self.register()
        self.assertIn(b'UUID',self.request(p+'/revise'))
        for i in (1,2):
            self.post(p+'/revise',file=(files[i].name,files[i].read_bytes()),note='Changes' if i==1 else '')
            url = self.headers['Location']
            self.assertIn(f'Accepted revision {i+1}'.encode(),self.request(url))
            self.assertIn(b'Changes',self.request(url))
        self.assertEqual(len(self.lib.list_revisions(p.split('/')[-1])),3)
        for i in range(3):
            self.assertEqual(files[i].read_bytes(),self.request(p+f'/revisions/{i+1}/download'))
            self.assertIn('attachment',self.headers['Content-Disposition'])
        self.assertIn(b'Expanded',self.request(p+'/current'))
        pdf = self.register(4,new='PDF')
        self.assertEqual(files[4].read_bytes(),self.request(pdf+'/current'))
        self.assertEqual(self.headers['Content-Type'],'application/pdf')

    def test_HV013_014_015_019(self):
        p = self.register()
        self.request(p+'/edit')
        self.post(p+'/edit',name='Renamed',purpose='<script>test</script>',associations='Extra')
        self.request(p+'/relocate')
        self.post(p+'/relocate',new='Archive')
        html = self.request(p)
        for expected in (b'Renamed',b'&lt;script&gt;',b'Extra',b'Archive'):
            self.assertIn(expected,html)
        self.assertEqual(files[0].read_bytes(),self.request(p+'/revisions/1/download'))
        self.post(p+'/revise',file=('note.txt',b'<script>alert(1)</script>'))
        self.assertIn(b'&lt;script&gt;',self.request(p+'/current'))
        self.post(p+'/revise',file=('active.html',b'<script>'))
        self.request(p+'/current')
        self.assertIn('attachment',self.headers['Content-Disposition'])

    def test_HV018_large(self):
        data = bytes(range(256))*106496+b'\r\n'
        print('upload bytes',len(data))
        self.post('/register',file=('résumé.bin',data),**self.meta,existing='Projects')
        p = self.headers['Location'].split('?')[0]
        self.assertEqual(data,self.request(p+'/revisions/1/download'))
        self.assertIn('r%C3%A9sum%C3%A9.bin',self.headers['Content-Disposition'])

    def test_HV020_021(self):
        p = self.register()
        self.request('/verify')
        original = next(self.lib.home.rglob('Project Context.md'))
        database = self.lib.db.read_bytes()
        original.write_bytes(b'altered')
        self.assertIn(b'Integrity failure',self.request(p+'/current',400))
        for state in ('present','absent','corrupt'):
            if state=='absent':
                self.lib.db.unlink()
            if state=='corrupt':
                self.lib.db.write_bytes(b'broken')
            self.assertIn(b'Integrity failure',self.post('/verify',200))
        self.lib.db.unlink()
        self.lib.db.write_bytes(database)
        original.unlink()
        self.assertIn(b'Missing',self.post('/verify',200))
        self.assertIn(b'Missing',self.request(p+'/revisions/1/download',400))

    def test_HV025(self):
        p = self.register()
        # Browser requests use the same application locking path.
        with patch.object(self.http.library,'lock',wraps=self.http.library.lock) as calls:
            self.request(p+'/current')
            self.post(p+'/revise',file=('second.txt',b'second'))
            self.assertIn(True,[c.args[0] for c in calls.call_args_list if c.args])
            self.assertTrue(any(not c.args for c in calls.call_args_list))
        extra = self.lib.home/'Projects/Context/0003'
        extra.mkdir()
        self.assertIn(b'Ambiguous',self.post(p+'/revise',400,('third.txt',b'third')))
        self.assertTrue(extra.is_dir())
        self.assertFalse(list(extra.iterdir()))


    def test_CAT_V02_UI_V07_manage(self):
        self.assertIn(b'Manage Categories', self.request('/'))
        self.assertIn(b'Create category', self.request('/categories'))
        self.post('/categories', 403, operation='create', name='Blocked', token='bad')
        self.request('/categories', 403, body=urlencode(dict(operation='create', token=self.token,
                                                             name='Blocked')), Origin='https://other.test')
        self.assertEqual(len(self.lib.list_categories()), 2)
        self.post('/categories', operation='create', name='R&D <Team>')
        self.assertEqual(self.headers['Location'], '/categories')
        self.assertIn(b'R&amp;D &lt;Team&gt;', self.request('/categories'))
        self.post('/categories', 400, operation='create', name='r&d <team>')
        key = next(k for k,v in self.lib.list_categories().items() if v['name'] == 'R&D <Team>')
        path = self.register(existing='Projects', category_id=key)
        other = self.register(new='Elsewhere')
        self.assertIn(b'Unclassified', self.request(other))
        self.assertIn(b'1 of 2', self.request('/?category_id=unclassified'))
        self.post('/categories', operation='rename', category_id=key, name='Engineering')
        self.assertIn(b'Engineering', self.request(path))
        self.post('/categories', operation='deactivate', category_id=key)
        self.assertNotIn(key.encode(), self.request('/register'))
        self.assertNotIn(key.encode(), self.request(other+'/edit'))
        self.assertIn(b'Engineering (inactive)', self.request(path+'/edit'))
        self.assertIn(b'1 of 2', self.request('/?category_id='+key+'&q=research'))
        self.post(other+'/edit', 400, category_id=key, **self.meta)
        self.post(path+'/edit', category_id=key, **self.meta)
        self.post('/categories', operation='activate', category_id=key)
        self.post(other+'/edit', category_id=key, **self.meta)
        self.assertIn(b'2 of 2', self.request('/?category_id='+key))
        self.post(other+'/edit', category_id='', **self.meta)
        self.assertIn(b'<dd>Unclassified</dd>', self.request(other))

    def test_UI_V08_category_removal(self):
        key = next(iter(self.lib.list_categories()))
        path = self.register(existing='Projects', category_id=key)
        args = dict(operation='remove', category_id=key, confirm='remove')
        self.assertIn(b'in use', self.post('/categories', 400, **args))
        self.lib.delete_document(path.split('/')[-1], confirm=True)
        self.assertIn(b'in use', self.post('/categories', 400, **args))
        self.assertIn(key, self.lib.list_categories())
        unused = self.lib.create_category('Temporary')
        self.post('/categories', 400, operation='remove', category_id=unused)
        self.post('/categories', operation='remove', category_id=unused, confirm='remove')
        self.assertNotIn(unused, self.lib.list_categories())


    def proof(self, path):
        return re.search(b'name="proof" value="([^"]+)"', self.request(path))[1].decode()

    def test_TR_V01_V02_inspect_restore(self):
        self.assertIn(b'href="/trash"', self.request('/'))
        self.assertIn(b'Trash is empty', self.request('/trash'))
        category = self.lib.create_category('Records & notes')
        path = self.register(existing='Projects', category_id=category)
        self.post(path+'/revise', file=('next.txt', b'Next'), note='Review <this>')
        key = path.split('/')[-1]
        before = self.lib.document_history(key)
        self.post(path+'/delete', proof=self.proof(path+'/delete'), confirm='delete')
        self.assertNotIn(key.encode(), self.request('/'))
        self.assertIn(key.encode(), self.request('/trash'))
        self.assertIn(b'Recoverable', self.request('/trash'))
        self.request(path+'/revisions/1/download', 410)
        review = '/trash/'+key
        page = self.request(review)
        for value in (key, 'Context', 'Research', 'Project: Alpha', 'Records &amp; notes',
                      'Projects', 'Review &lt;this&gt;', 'Deletion recorded', before[0]['registered_at']):
            self.assertIn(value.encode(), page)
        for r in before[1]:
            for field in ('revision_id', 'sha256', 'submitted_at', 'original_filename'):
                self.assertIn(r[field].encode(), page)
        self.assertNotIn(b'/download', page)
        self.assertNotIn(str(self.root).encode(), page)
        self.post(review+'/restore', proof=self.proof(review), confirm='restore')
        restored = self.headers['Location']
        self.assertTrue(restored.startswith(path+'?'))
        self.assertIn(b'all revisions restored', self.request(restored))
        self.assertIn(path.encode(), self.request('/'))
        self.assertNotIn(key.encode(), self.request('/trash'))
        self.request(review, 404)
        self.assertEqual(before, self.lib.document_history(key))
        self.assertEqual(self.request(path+'/revisions/1/download'), files[0].read_bytes())
        self.assertEqual(self.request(path+'/revisions/2/download'), b'Next')

    def test_TR_V03_incomplete_deletion(self):
        key = self.register().split('/')[-1]
        from dms import registry
        with patch.object(registry, 'remove', side_effect=OSError('interruption')), self.assertRaises(OSError):
            self.lib.delete_document(key, confirm=True)
        review = '/trash/'+key
        self.assertIn(b'Deletion pending', self.request('/trash'))
        self.assertNotIn(b'name="proof"', self.request(review))
        self.post(review+'/restore', 409, confirm='restore', proof='invalid')
        self.assertNotIn(key.encode(), self.request('/'))
        self.assertEqual(self.lib.lifecycle_state(key), 'deletion_pending')

    def test_TR_V04_damage_and_destination(self):
        key = self.register().split('/')[-1]
        self.lib.delete_document(key, confirm=True)
        review = '/trash/'+key
        proof = self.proof(review)
        replacement = self.register(3)
        self.post(review+'/restore', 409, proof=proof, confirm='restore')
        self.assertEqual(self.request(replacement+'/revisions/1/download'), files[3].read_bytes())
        original = self.lib.trash/key/'document/0001/original'/files[0].name
        original.write_bytes(b'bad')
        self.assertIn(b'Integrity problem', self.request('/trash'))
        self.assertNotIn(b'name="proof"', self.request(review))
        self.post(review+'/restore', 409, proof=proof, confirm='restore')
        self.assertEqual(original.read_bytes(), b'bad')
        original.write_bytes(files[0].read_bytes())
        self.post(review+'/restore', 400, proof=proof, confirm='restore', location='../outside')
        self.post(review+'/restore', proof=proof, confirm='restore', location='Projects/Recovered')
        self.assertEqual(self.lib.get_document(key)['organizational_location'], 'Projects/Recovered')
        self.assertEqual(self.request(replacement+'/revisions/1/download'), files[3].read_bytes())

    def test_TR_V03_inconsistent_record(self):
        key = self.register().split('/')[-1]
        self.lib.delete_document(key, confirm=True)
        review = '/trash/'+key
        proof = self.proof(review)
        record = self.lib.trash/key/'deletion.json'
        record.write_text('{')
        self.assertIn(b'Integrity problem', self.request('/trash'))
        page = self.request(review)
        self.assertNotIn(b'name="proof"', page)
        self.assertNotIn(str(self.root).encode(), page)
        self.post(review+'/restore', 409, confirm='restore', proof=proof)
        self.assertEqual(record.read_text(), '{')
        self.assertEqual(self.lib.list_documents(), [])

    def test_TR_V05_resume(self):
        from dms import registry
        key = self.register().split('/')[-1]
        self.lib.delete_document(key, confirm=True)
        review = '/trash/'+key
        proof = self.proof(review)
        with patch.object(registry, 'put', side_effect=OSError('SQL interruption')):
            self.post(review+'/restore', 503, proof=proof, confirm='restore', location='Recovered')
        page = self.request(review)
        self.assertIn(b'Restoration pending', page)
        self.assertIn(b'Resume restoration', page)
        self.assertIn(b'Recovered', page)
        self.assertNotIn(key.encode(), self.request('/'))
        self.post(review+'/restore', 400, proof=proof, confirm='restore')
        self.post(review+'/restore', 400, proof=self.proof(review), confirm='restore', location='Changed')
        self.post(review+'/restore', proof=self.proof(review), confirm='restore')
        self.assertEqual(self.lib.get_document(key)['organizational_location'], 'Recovered')
        self.assertEqual(len(self.lib.list_documents()), 1)

    def test_TR_V06_request_protection(self):
        key = self.register().split('/')[-1]
        self.lib.delete_document(key, confirm=True)
        review = '/trash/'+key
        proof = self.proof(review)
        restore = review+'/restore'
        self.request(restore, 404)
        self.post(restore, 403, token='wrong', proof=proof, confirm='restore')
        self.post(restore, 400, proof=proof)
        self.post(restore, 400, proof='invalid', confirm='restore')
        other = self.register(3).split('/')[-1]
        self.lib.delete_document(other, confirm=True)
        self.post('/trash/'+other+'/restore', 400, proof=proof, confirm='restore')
        self.assertEqual(self.lib.lifecycle_state(other), 'deleted')
        self.post(review+'/purge', 404)
        self.assertEqual(self.lib.lifecycle_state(key), 'deleted')
        self.lib.restore_document(key, confirm=True)
        self.lib.delete_document(key, confirm=True)
        self.post(restore, 400, proof=proof, confirm='restore')
        self.assertEqual(self.lib.lifecycle_state(key), 'deleted')


class PublicOrigin(unittest.TestCase):
    host = 'my-ai-eval.test:8675'
    origin = 'https://' + host

    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir='data')
        self.addCleanup(temp.cleanup)
        self.lib = DocumentLibrary(Path(temp.name).resolve()/'lib')
        self.lib.init()
        self.key = self.lib.register(files[0], 'Context', 'Projects', 'Research')['document_id']
        self.path = '/documents/' + self.key

    def start(self, setting):
        with patch.dict(os.environ, DMS_PUBLIC_ORIGIN=setting):
            self.http = server(self.lib.root, 0)
        self.addCleanup(self.http.server_close)
        self.assertEqual(self.http.socket.getsockname()[0], '127.0.0.1')
        thread = threading.Thread(target=self.http.serve_forever, args=(0.02,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.http.shutdown)

    def send(self, path, headers, status=200, body=None):
        with closing(http.client.HTTPConnection('127.0.0.1', self.http.server_port, timeout=10)) as conn:
            conn.putrequest('GET' if body is None else 'POST', path, skip_host=True)
            for name, value in headers:
                conn.putheader(name, value)
            if body is not None:
                conn.putheader('Content-Type', 'application/x-www-form-urlencoded')
                conn.putheader('Content-Length', len(body))
            conn.endheaders(body)
            response = conn.getresponse()
            data = response.read()
            self.assertEqual(response.status, status, data[:500])
            if status == 303:
                self.assertTrue(response.getheader('Location').startswith(self.path + '?'))
            return data

    def edit(self, hosts, origins, status=403, token=True, extra=()):
        headers = [('Host', h) for h in hosts] + [('Origin', o) for o in origins]
        fields = dict(name='Updated', purpose='Research', associations='')
        if token:
            fields['token'] = self.http.token if token is True else token
        def snapshot():
            return (self.lib.document_history(self.key),
                    {p: p.read_bytes() for p in self.lib.home.rglob('*') if p.is_file()})
        before = snapshot()
        self.send(self.path + '/edit', headers + list(extra), status, urlencode(fields).encode())
        if status == 403:
            self.assertEqual(snapshot(), before)
        else:
            self.assertEqual(self.lib.document_history(self.key)[0]['document_name'], 'Updated')

    def test_V2_V4_V10_routes_and_edit(self):
        self.start(self.origin)
        for path, content in [('/', self.path.encode()), (self.path, b'Context'),
                              ('/dms.css', b'body'), ('/register.js', b'file.files')]:
            self.assertIn(content, self.send(path, [('Host', self.host)]))
        self.edit([self.host], [self.origin], 303)

    def test_V3_host(self):
        self.start(self.origin)
        for hosts in ([], [self.host]*2, ['other.test:8675'], ['my-ai-eval.test:80'],
                      [self.host + '/'], [self.host + ',other'], [f'127.0.0.1:{self.http.server_port}']):
            with self.subTest(hosts=hosts):
                self.send('/', [('Host', h) for h in hosts], 403)

    def test_V5_origin(self):
        self.start(self.origin)
        for origins in ([], [self.origin]*2, ['null'], ['http://' + self.host],
                        ['https://other.test:8675'], ['https://my-ai-eval.test'], [self.origin + '/']):
            with self.subTest(origins=origins):
                self.edit([self.host], origins)

    def test_V6_token(self):
        self.start(self.origin)
        for token in (None, 'incorrect'):
            self.edit([self.host], [self.origin], token=token)

    def test_V7_forwarding(self):
        self.start(self.origin)
        spoof = [('Forwarded', f'host="{self.host}";proto=https'),
                 ('X-Forwarded-Host', self.host), ('X-Forwarded-Proto', 'https')]
        self.edit(['other.test'], [self.origin], extra=spoof)
        self.edit([self.host], ['http://' + self.host], extra=spoof)

    def test_V8_invalid_before_bind(self):
        for value in ('', 'example.test', 'http://example.test', 'https://', 'https://*.test',
                      'https://user:pass@example.test', self.origin + ',https://other.test',
                      'https://a..test', 'https://-bad.test', 'https://127.1', 'https://a\ntest',
                      *('https://example.test' + suffix for suffix in
                        ('/', '/path', '?', '#', ' ', '\t', ':', ':0', ':0443', ':65536', ':abc'))):
            with self.subTest(value=value), patch.dict(os.environ, DMS_PUBLIC_ORIGIN=value), \
                    patch('dms.web.ThreadingHTTPServer') as listener:
                with self.assertRaisesRegex(ValueError, 'DMS_PUBLIC_ORIGIN'):
                    server(self.lib.root, 0)
                listener.assert_not_called()

    def test_V9_portability(self):
        for suffix, host in [(':9443', 'docs.example:9443'), ('', 'docs.example'), (':443', 'docs.example')]:
            with self.subTest(suffix=suffix):
                self.start('https://docs.example' + suffix)
                self.send('/', [('Host', host)])
                self.edit([host], ['https://' + host], 303)


    def test_TR_V06_proxy(self):
        self.start(self.origin)
        self.lib.delete_document(self.key, confirm=True)
        path = '/trash/'+self.key
        page = self.send(path, [('Host', self.host)])
        proof = re.search(b'name="proof" value="([^"]+)"', page)[1].decode()
        for host, origin, token in [('other.test', self.origin, self.http.token),
                                    (self.host, 'http://'+self.host, self.http.token),
                                    (self.host, self.origin, '')]:
            body = urlencode(dict(proof=proof, confirm='restore', token=token)).encode()
            self.send(path+'/restore', [('Host', host), ('Origin', origin)], 403, body)
            self.assertEqual(self.lib.lifecycle_state(self.key), 'deleted')
        body = urlencode(dict(proof=proof, confirm='restore', token=self.http.token)).encode()
        self.send(path+'/restore', [('Host', self.host), ('Origin', self.origin)], 303, body)
        self.assertEqual(self.lib.lifecycle_state(self.key), 'active')


if __name__ == '__main__':
    sys.addaudithook(audit)
    unittest.main(verbosity=2)
