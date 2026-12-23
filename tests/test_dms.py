import errno
import hashlib
import json
import os
from contextlib import closing
from pathlib import Path
import resource
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from dms import DocumentLibrary, Error
from dms import library, registry
from fixtures import files, base

manifest = json.loads((base/'manifest.json').read_text())
loc = 'Notebooks/My-AI'
assoc = ['Project: My-AI', 'Notebook: Test', 'Reference Library: Manuals']
evidence = Path(os.environ['RUN']) if 'RUN' in os.environ else None


def dump(lib):
    with closing(sqlite3.connect(lib.db)) as db:
        return {t:db.execute('SELECT * FROM '+t+' ORDER BY 1,2').fetchall()
                for t in ('documents','revisions','document_associations')}


def tree(path):
    return {str(f.relative_to(path)):f.read_text() if f.name.endswith('.json') else
            hashlib.sha256(f.read_bytes()).hexdigest() for f in path.rglob('*') if f.is_file()}


class Tests(unittest.TestCase):
    def snapshot(self, label):
        if evidence:
            obj = dict(files=tree(self.l.home), registry=dump(self.l),
                       staging=list(map(str,self.l.stage.rglob('*'))))
            (evidence/(self._testMethodName+label+'.json')).write_text(json.dumps(obj,indent=2))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir='data')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.l = l = DocumentLibrary(self.root/'library')
        l.init()
        (l.home/loc).mkdir(parents=True)
        self.d = l.register(files[0],'Context',loc,'Describe',assoc)
        self.k = self.d['document_id']
        self.path = l.home/loc/'Context'
        self.orig = self.path/'0001/original'/files[0].name
        self.meta = self.path/'0001/revision.json'
        self.snapshot('-before')

    def tearDown(self):
        log = self.l.state/'integrity.log'
        if log.exists():
            print(log.read_text())
        if self.l.db.exists():
            self.snapshot('-after')

    def compare(self, i, data):
        self.assertEqual(data, files[i].read_bytes())
        actual = dict(filename=files[i].name,size=len(data),sha256=hashlib.sha256(data).hexdigest())
        self.assertEqual(actual,manifest[i])
        print(actual)

    def history(self):
        self.l.submit_revision(self.k,files[1],'second')
        self.l.submit_revision(self.k,files[2])

    def sql(self, statement):
        with closing(sqlite3.connect(self.l.db)) as db, db:
            db.execute(statement)

    def test_DV001_003_018_019(self):
        self.assertEqual(self.d,json.loads((self.path/'document.json').read_text()))
        self.assertEqual(self.d,self.l.get_document(self.k))
        self.compare(0,self.orig.read_bytes())
        self.compare(0,self.l.retrieve(self.k))
        self.assertEqual(self.l.list_revisions(self.k)[0]['sha256'],manifest[0]['sha256'])
        self.assertEqual(self.l.verify()['verified'],1)

    def test_DV002_004_005_006_008_009(self):
        other = self.l.register(files[3],'Context','Projects/Test','Requirements')
        otherpath = self.l.home/'Projects/Test/Context'
        before = tree(otherpath)
        selected = next(d for d in self.l.list_documents() if d['organizational_location']==loc)
        self.assertEqual(selected,self.d)
        self.history()
        self.assertEqual(before,tree(otherpath))
        self.compare(3,self.l.retrieve(other['document_id']))
        rows = self.l.list_revisions(self.k)
        self.assertEqual([r['revision_note'] for r in rows],[None,'second',None])
        for i,r in enumerate(rows):
            self.assertEqual(r['original_filename'],files[i].name)
            self.compare(i,self.l.retrieve(self.k,i+1))
        self.compare(2,self.l.retrieve(self.k))
        p = self.path/'document.json'
        d = json.loads(p.read_text())
        d['current_revision'] = 1
        p.write_text(json.dumps(d))
        self.sql('UPDATE documents SET current_revision=1 WHERE document_id="'+self.k+'"')
        self.compare(0,self.l.retrieve(self.k))

    def test_DV007_024(self):
        for i in (4,5):
            d = self.l.register(files[i],str(i),loc,'Reference')
            self.compare(i,self.l.retrieve(d['document_id']))

    def test_DV010_011_012_013_014_015_016(self):
        self.history()
        before = tree(self.path)
        del before['document.json']
        ref = self.l.get_reference(self.k)
        self.assertEqual(ref['label'],loc+'/Context')
        self.l.update_metadata(self.k,name='New')
        self.l.update_metadata(self.k,purpose='Explain')
        self.l.update_metadata(self.k,associations=assoc+['Project: Extra'])
        self.assertEqual(self.l.get_document(self.k)['organizational_location'],loc)
        self.l.relocate(self.k,'Projects/Next')
        rows = self.l.list_documents('Projects/Next','Project: Extra','Explain')
        self.assertEqual(len(rows),1)
        self.assertEqual(self.l.list_documents(loc),[])
        self.assertEqual(rows[0]['registered_at'],self.d['registered_at'])
        self.assertEqual(self.l.get_reference(self.k)['reference'],ref['reference'])
        self.compare(2,self.l.retrieve(ref['reference']))
        after = tree(self.l.home/'Projects/Next/New')
        del after['document.json']
        self.assertEqual(before,after)
        self.assertEqual(len(list(self.l.home.rglob('revision.json'))),3)
        self.assertFalse(self.path.exists())

    def test_DV017_045_046(self):
        outside = self.root/'outside'
        outside.mkdir()
        before = tree(self.path)
        for dest in ('',str(outside),'../../outside',loc,loc+'/Context/0001/original'):
            with self.assertRaises(Error):
                self.l.register(files[1],'Context',dest,'x')
        (self.l.home/'link').symlink_to(outside)
        with self.assertRaises(Error):
            self.l.register(files[1],'New','link','x')
        self.assertFalse(list(outside.iterdir()))
        self.assertEqual(before,tree(self.path))
        self.assertEqual(len(dump(self.l)['documents']),1)

    def blocked(self):
        with self.assertRaises((Error,ValueError)):
            self.l.retrieve(self.k)
        self.assertTrue((self.l.state/'integrity.log').stat().st_size)

    def test_DV020(self):
        self.orig.write_bytes(b'changed')
        self.blocked()

    def test_DV021(self):
        self.orig.unlink()
        self.blocked()
        self.assertFalse(self.orig.exists())

    def test_DV022(self):
        self.sql("UPDATE revisions SET sha256=hex(zeroblob(32))")
        self.blocked()

    def test_DV023(self):
        self.meta.write_text('{')
        self.blocked()

    def crash(self,point):
        before = dump(self.l)
        pid = os.fork()
        if pid == 0:
            def stop():
                os.kill(os.getpid(),signal.SIGKILL)
            def wrap(fn):
                def hook(*args):
                    fn(*args)
                    stop()
                return hook
            def partial(src,dst):
                original_open = Path.open
                class InterruptedReader:
                    def __enter__(self):
                        self.f = original_open(src,'rb')
                        return self
                    def read(self,size):
                        if self.f.tell():
                            stop()
                        return self.f.read(5)
                    def __exit__(self,*args):
                        self.f.close()
                def controlled_open(path,*args,**kwargs):
                    if path == src:
                        return InterruptedReader()
                    return original_open(path,*args,buffering=0,**kwargs)
                with patch.object(Path,'open',controlled_open):
                    return original_copy(src,dst)

            try:
                if point=='copy':
                    original_copy = library.copy_source
                    library.copy_source = partial
                elif point=='move':
                    library.publish = wrap(library.publish)
                elif point=='metadata':
                    library.write = wrap(library.write)
                else:
                    registry.put = wrap(registry.put)
                if point in ('copy','transaction'):
                    self.l.submit_revision(self.k,files[1])
                else:
                    self.l.relocate(self.k,'Projects/New')
            finally:
                os._exit(2)
        self.assertEqual(os.waitpid(pid,0)[1],signal.SIGKILL)
        self.l = DocumentLibrary(self.l.root)
        self.assertEqual(before,dump(self.l))
        self.snapshot('-killed-'+point)
        print(point, self.l.reconcile())

    def test_DV025(self):
        self.crash('copy')
        self.assertEqual(next(self.l.stage.rglob(files[1].name)).stat().st_size,5)
        self.assertEqual(self.l.get_document(self.k),self.d)
        self.compare(0,self.l.retrieve(self.k))

    def test_DV029(self):
        self.crash('transaction')
        self.assertTrue(self.l.reconcile(True)['repaired'])
        self.compare(1,self.l.retrieve(self.k))
        self.compare(0,self.l.retrieve(self.k,1))

    def test_DV030(self):
        self.history()
        out = self.root/'export'
        subprocess.run([sys.executable,'-m','dms','--root',self.l.root,'retrieve',self.k,out],check=True)
        self.compare(2,out.read_bytes())

    def test_DV031(self):
        with patch.object(library,'copy_source',side_effect=OSError(errno.ENOSPC,'full')):
            with self.assertRaises(OSError):
                self.l.submit_revision(self.k,files[1])
        self.compare(0,self.l.retrieve(self.k))

    def test_DV032(self):
        self.l.stage.chmod(0o500)
        try:
            with self.assertRaises(PermissionError):
                self.l.submit_revision(self.k,files[1])
        finally:
            self.l.stage.chmod(0o700)
        self.compare(0,self.l.retrieve(self.k))

    def test_DV033_move(self):
        self.crash('move')
        self.assertTrue(self.l.reconcile(True)['issues'])
        self.compare(0,next(self.l.home.rglob(files[0].name)).read_bytes())
        self.assertEqual(json.loads(next(self.l.home.rglob('document.json')).read_text()),self.d)

    def test_DV033_metadata(self):
        self.crash('metadata')
        self.assertTrue(self.l.reconcile(True)['repaired'])
        self.compare(0,self.l.retrieve(self.k))

    def repair(self,sql):
        before = dump(self.l)
        self.sql(sql)
        self.snapshot("-damaged-"+sql.split()[-1].replace("'",""))
        self.assertIn(self.k,self.l.reconcile()['differences'])
        self.l.reconcile(True)
        self.assertEqual(before,dump(self.l))
        self.compare(0,self.l.retrieve(self.k))

    def test_DV034(self):
        self.repair("DELETE FROM document_associations")
        self.repair('DELETE FROM revisions')
        self.repair('DELETE FROM documents')

    def test_DV035(self):
        self.repair("UPDATE documents SET purpose='wrong'")

    def rebuild(self,mode):
        self.history()
        baseline = dump(self.l)
        self.snapshot('-baseline')
        if mode=='missing':
            self.l.db.unlink()
        elif mode=='corrupt':
            self.l.db.write_bytes(b'broken')
            with self.assertRaises(sqlite3.DatabaseError):
                self.l.retrieve(self.k)
        else:
            new = DocumentLibrary(self.root/'new')
            shutil.copytree(self.l.home,new.home)
            self.l = new
        self.assertTrue(self.l.rebuild_registry()['installed'])
        self.assertEqual(baseline,dump(self.l))
        self.compare(2,self.l.retrieve('urn:uuid:'+self.k))

    def test_DV036(self):
        self.rebuild('missing')

    def test_DV037(self):
        self.rebuild('corrupt')

    def test_DV038(self):
        self.rebuild('copy')

    def test_DV039(self):
        shutil.copytree(self.path,self.path.parent/'Conflict')
        before = self.l.db.read_bytes()
        result = self.l.rebuild_registry()
        self.assertFalse(result['installed'])
        self.assertIn('Conflicting identity',str(result))
        self.assertEqual(before,self.l.db.read_bytes())
        self.blocked()

    def damaged(self):
        for existing in (True, False):
            if not existing:
                self.l.db.unlink()
            else:
                before = self.l.db.read_bytes()
            result = self.l.rebuild_registry()
            print('default, existing registry', existing, result)
            self.assertFalse(result['installed'])
            self.assertTrue(Path(result['candidate']).is_file())
            self.assertIn(str(self.path), str(result['issues']))
            if existing:
                self.assertEqual(before, self.l.db.read_bytes())
            else:
                self.assertFalse(self.l.db.exists())
            result = self.l.rebuild_registry(allow_incomplete=True)
            print('authorized', result)
            self.assertTrue(result['installed'])
            self.assertIn(str(self.path), str(result['issues']))
            self.assertEqual(result['verified'], 1)
            self.compare(3, self.l.retrieve(self.good))
            self.assertEqual([d['document_id'] for d in self.l.list_documents()], [self.good])
            self.blocked()

    def test_DV040_independent_entries(self):
        parent = self.path.parent
        outside = self.root/'outside'
        shutil.copytree(self.path, outside)
        (parent/'link').symlink_to(outside)
        (parent/'stray').write_text('unexpected')
        (parent/'unreadable').mkdir()
        (parent/'unreadable').chmod(0)
        try:
            result = self.l.verify()
            print(result)
            self.assertEqual(result['verified'], 1)
            for name in ('link', 'stray', 'unreadable'):
                self.assertIn(str(parent/name), str(result['issues']))
            self.assertEqual(self.l.list_documents(), [self.d])
            self.compare(0, self.l.retrieve(self.k))
            self.assertFalse(self.l.rebuild_registry()['installed'])
        finally:
            (parent/'unreadable').chmod(0o700)
            (parent/'link').unlink()

    def test_DV019_standalone(self):
        for state in ('present', 'absent', 'corrupt'):
            if state == 'absent':
                self.l.db.unlink()
            elif state == 'corrupt':
                self.l.db.write_bytes(b'broken')
            before = self.l.db.read_bytes() if self.l.db.exists() else None
            with patch.object(sqlite3, 'connect', side_effect=AssertionError('SQLite access')):
                result = self.l.verify()
                print(state, result)
                self.assertEqual(result['verified'], 1)
                self.assertFalse(result['issues'])
                self.orig.write_bytes(b'changed')
                try:
                    bad = self.l.verify()
                    print(state, bad)
                    self.assertEqual(bad['verified'], 0)
                    self.assertIn(str(self.orig), str(bad['issues']))
                finally:
                    self.orig.write_bytes(files[0].read_bytes())
            self.assertEqual(before, self.l.db.read_bytes() if self.l.db.exists() else None)
        self.l.db.unlink()

    def test_DV040_missing(self):
        self.good = self.l.register(files[3],'Healthy',loc,'Test')['document_id']
        self.orig.unlink()
        self.damaged()

    def test_DV040_changed(self):
        self.good = self.l.register(files[3],'Healthy',loc,'Test')['document_id']
        self.orig.write_bytes(b'changed')
        self.damaged()

    def test_DV041(self):
        self.history()
        self.l.db.unlink()
        for i in range(3):
            path = self.path/f'{i+1:04}'/'original'/files[i].name
            subprocess.run(['cmp',path,files[i]],check=True)
            subprocess.run(['sha256sum',path],check=True)
        subprocess.run(['find',self.l.home,'-type','f'],check=True)
        subprocess.run(['cat',self.path/'document.json',self.meta],check=True)
        subprocess.run(['cmp',self.orig,files[0]],check=True)

    def test_DV047(self):
        source = self.root/'sample.bin'
        source.write_bytes(bytes(range(256))*4096)
        print('baseline 1 MD plus two 1048576 byte submissions')
        for name,fn in [('register',lambda:self.l.register(source,'Sample',loc,'measure')),
                        ('revision',lambda:self.l.submit_revision(self.k,source)),
                        ('retrieve',lambda:self.l.retrieve(self.k)),('rebuild',self.l.rebuild_registry)]:
            t,c = time.perf_counter(),time.process_time()
            fn()
            print(name,'elapsed_s',time.perf_counter()-t,'cpu_s',time.process_time()-c,
                  'peak_KiB',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  'bytes',sum(p.stat().st_size for p in self.l.root.rglob('*') if p.is_file()))

    def test_nested_destinations(self):
        key = self.l.register(files[3],'Second',loc,'Verify')['document_id']
        before = tree(self.l.home)
        for suffix in ('','/0001','/0001/original','/document.json'):
            with self.assertRaises(Error):
                self.l.relocate(key,loc+'/Context'+suffix)
        with self.assertRaises(Error):
            self.l.update_metadata(key,name='Context')
        self.assertEqual(before,tree(self.l.home))

    def test_lock(self):
        import fcntl
        for exclusive in (True,False):
            with self.l.lock(exclusive), (self.l.state/'library.lock').open() as f:
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
                if exclusive:
                    with self.assertRaises(BlockingIOError):
                        fcntl.flock(f,fcntl.LOCK_SH|fcntl.LOCK_NB)
                else:
                    fcntl.flock(f,fcntl.LOCK_SH|fcntl.LOCK_NB)

    def test_cli(self):
        def cli(*args):
            return json.loads(subprocess.check_output([sys.executable,'-m','dms',
                              '--root',self.root/'cli',*args]))
        cli('init')
        d = cli('register',files[0],'Demo',loc,'Describe')
        k = d['document_id']
        self.assertEqual(cli('show',k),d)
        cli('revise',k,files[1],'--note','change')
        cli('rename',k,'Updated')
        cli('associate',k,'Project: CLI')
        cli('update',k,'New purpose')
        cli('relocate',k,'Projects/Demo')
        self.assertEqual(len(cli('history',k)),2)
        self.assertEqual(cli('list','--association','Project: CLI')[0]['purpose'],'New purpose')
        self.assertTrue(cli('rebuild')['installed'])
        self.assertFalse(cli('reconcile')['differences'])
        self.assertFalse(cli('verify')['issues'])
        out = self.root/'copy'
        cli('retrieve',cli('reference',k)['reference'],out,'--sequence','1')
        self.compare(0,out.read_bytes())

    def delete_cli(self, *args, ok=True):
        result = subprocess.run([sys.executable,'-m','dms','--root',self.l.root,*args],
                                capture_output=True,text=True)
        print(args, result.stdout, result.stderr)
        self.assertEqual(result.returncode == 0,ok)
        return result.stdout

    def test_DV052(self):
        self.history()
        other = self.l.register(files[3],'Other',loc,'Test')
        before = tree(self.path)
        untouched = tree(self.path.parent/'Other')
        self.snapshot('-registered')
        record = self.l.delete_document(self.k,confirm=True)
        slot = self.l.trash/self.k
        self.assertEqual(self.l.trash.stat().st_mode & 0o777,0o700)
        self.assertFalse(self.path.exists())
        self.assertEqual(before,tree(slot/'document'))
        self.assertEqual(untouched,tree(self.path.parent/'Other'))
        self.assertEqual(record,json.loads((slot/'deletion.json').read_text()))
        self.assertEqual((record['revision_count'],record['original_location']),(3,loc))
        self.assertEqual(self.l.list_documents(),[other])
        self.assertEqual(self.l.list_documents(association=assoc[0]),[])
        self.assertNotIn(self.k,str(dump(self.l)))
        print('Trash',json.dumps(tree(slot)))
        with self.assertRaises(library.DeletedDocument):
            self.l.retrieve(self.k)

    def test_DV053(self):
        before = tree(self.l.home), dump(self.l)
        self.delete_cli('delete',self.k,ok=False)
        for key,confirmed in [(self.k,False),('../bad',True),(str(library.uuid4()),True)]:
            with self.assertRaises((Error,ValueError)):
                self.l.delete_document(key,confirm=confirmed)
        outside = self.root/'outside'
        outside.mkdir()
        self.l.trash.symlink_to(outside)
        with self.assertRaises(Error):
            self.l.delete_document(self.k,confirm=True)
        self.assertFalse(list(outside.iterdir()))
        self.assertEqual(before,(tree(self.l.home),dump(self.l)))

    def test_DV054(self):
        self.history()
        ref = self.l.get_reference(self.k)['reference']
        self.delete_cli('delete',ref,'--confirm')
        replacement = self.l.register(files[3],'Context',loc,'New')
        self.assertNotEqual(replacement['document_id'],self.k)
        self.compare(3,self.l.retrieve(replacement['document_id']))
        for seq in (None,1,2,3):
            with self.assertRaises(library.DeletedDocument):
                self.l.retrieve(ref,seq)

    def test_DV055(self):
        other = self.l.register(files[3],'Other',loc,'Test')
        self.l.delete_document(self.k,confirm=True)
        self.assertFalse(self.l.reconcile(True)['differences'])
        self.l.db.unlink()
        self.assertTrue(self.l.rebuild_registry()['installed'])
        self.assertEqual(self.l.list_documents(),[other])
        with self.assertRaises(library.DeletedDocument):
            self.l.get_document(self.k)
        self.compare(3,self.l.retrieve(other['document_id']))
        shutil.copytree(self.l.trash/self.k/'document',self.path)
        result = self.l.rebuild_registry()
        self.assertFalse(result['installed'])
        self.assertIn('Unresolved deletion',str(result['issues']))
        self.assertNotIn(self.k,str(dump(self.l)))

    def test_DV056(self):
        self.history()
        other = self.l.register(files[3],'Other',loc,'Test')
        before = tree(self.path)
        pid = os.fork()
        if not pid:
            try:
                registry.remove = lambda *a: os.kill(os.getpid(),signal.SIGKILL)
                self.l.delete_document(self.k,confirm=True)
            finally:
                os._exit(3)
        self.assertEqual(os.waitpid(pid,0)[1],signal.SIGKILL)
        self.l = DocumentLibrary(self.l.root)
        self.snapshot('-interrupted')
        self.assertEqual(before,tree(self.l.trash/self.k/'document'))
        with self.assertRaises(library.DeletedDocument):
            self.l.retrieve(self.k)
        report = self.l.reconcile()
        print('SIGKILL before SQL removal',report)
        self.assertEqual(report['pending_deletions'],[self.k])
        self.assertTrue(self.l.reconcile(True)['repaired'])
        self.assertFalse(self.l.reconcile()['differences'])
        self.assertEqual(self.l.list_documents(),[other])
        self.compare(3,self.l.retrieve(other['document_id']))

    def test_DV057(self):
        self.history()
        before = tree(self.path)
        self.delete_cli('delete',self.k,'--confirm')
        self.delete_cli('restore',self.k,ok=False)
        self.delete_cli('restore',self.k,'--confirm')
        self.assertEqual(before,tree(self.path))
        self.l.delete_document(self.k,confirm=True)
        replacement = self.l.register(files[3],'Context',loc,'New')
        untouched = tree(self.path)
        self.delete_cli('restore',self.k,'--confirm',ok=False)
        self.delete_cli('restore',self.k,'--location','Projects/Recovered','--confirm')
        self.assertEqual(untouched,tree(self.path))
        self.assertEqual(self.l.get_document(replacement['document_id']),replacement)
        recovered = tree(self.l.home/'Projects/Recovered/Context')
        d = json.loads(before.pop('document.json'))
        d['organizational_location'] = 'Projects/Recovered'
        self.assertEqual(d,json.loads(recovered.pop('document.json')))
        self.assertEqual(before,recovered)
        for i in range(3):
            self.compare(i,self.l.retrieve(self.k,i+1))

    def test_deletion_intent_before_move(self):
        before = tree(self.path)
        def stop_before_move(source, target):
            if source == self.path:
                raise OSError('simulated interruption before directory move')
            library_publish(source,target)
        library_publish = library.publish
        with patch.object(library,'publish',stop_before_move), self.assertRaises(OSError):
            self.l.delete_document(self.k,confirm=True)
        self.assertTrue(self.l.reconcile()['issues'])
        with self.assertRaises(library.DeletedDocument):
            self.l.retrieve(self.k)
        self.l.restore_document(self.k,confirm=True)
        self.assertEqual(before,tree(self.path))
        self.compare(0,self.l.retrieve(self.k))

    def test_restore_requires_integrity(self):
        self.l.delete_document(self.k,confirm=True)
        retired = self.l.trash/self.k/'document'/self.orig.relative_to(self.path)
        retired.write_bytes(b'bad')
        with self.assertRaises(Error):
            self.l.restore_document(self.k,confirm=True)
        self.assertFalse(self.path.exists())
        self.assertTrue(self.l.verify()['issues'])
        self.assertFalse(self.l.rebuild_registry()['installed'])
        self.assertEqual(retired.read_bytes(),b'bad')

    def test_restore_interrupted_metadata(self):
        self.l.delete_document(self.k,confirm=True)
        write = library.write
        def fail(path, data):
            if path.name == 'document.json':
                raise OSError('simulated failure after restore move')
            write(path,data)
        with patch.object(library,'write',fail), self.assertRaises(OSError):
            self.l.restore_document(self.k,confirm=True,location='Recovered')
        with self.assertRaises(library.DeletedDocument):
            self.l.retrieve(self.k)
        self.assertEqual(self.l.lifecycle_state(self.k), 'restore_pending')
        self.assertEqual(self.l.strict_inventory(), [])
        self.assert_reserved(self.k)
        self.l.restore_document(self.k,confirm=True,location='Recovered')
        self.assertEqual(self.l.lifecycle_state(self.k), 'active')
        self.compare(0,self.l.retrieve(self.k))

    def interrupt_delete(self, before_move):
        publish = library.publish

        def stop(source, target):
            if source == self.path:
                raise OSError('interrupted before move')
            publish(source, target)

        failure = (patch.object(library, 'publish', stop) if before_move else
                   patch.object(registry, 'remove', side_effect=OSError('before SQL commit')))
        with failure, self.assertRaises(OSError):
            self.l.delete_document(self.k, confirm=True)

    def assert_reserved(self, uid):
        before = tree(self.l.home), tree(self.l.trash), dump(self.l)
        with patch.object(library, 'uuid4', return_value=uid), self.assertRaises(library.IdentityConflict):
            self.l.register(files[3], 'Collision', loc, 'Verify')
        self.assertEqual(before, (tree(self.l.home), tree(self.l.trash), dump(self.l)))

    def test_CORE_V03_collisions(self):
        self.assert_reserved(self.k)
        self.interrupt_delete(before_move=False)
        self.assertEqual(self.l.lifecycle_state(self.k), 'deletion_pending')
        self.assertEqual(self.l.strict_inventory(), [])
        self.assert_reserved(self.k)
        self.assertTrue(self.l.reconcile(True)['repaired'])
        self.assertEqual(self.l.lifecycle_state(self.k), 'deleted')
        self.assert_reserved(self.k)
        self.assert_reserved(self.d['accepted_revision_ids'][0])

    def test_CORE_V04_reconstruction(self):
        other = self.l.register(files[3], 'Other', loc, 'Keep')
        retired = self.l.register(files[4], 'Retired', loc, 'Keep')
        self.l.delete_document(retired['document_id'], confirm=True)
        self.interrupt_delete(before_move=True)
        self.assert_reserved(self.k)
        self.l.db.unlink()
        self.assertEqual(self.l.verify()['pending'], {self.k: 'deletion_pending'})
        rebuilt = self.l.rebuild_registry()
        self.assertTrue(rebuilt['installed'])
        self.assertEqual(rebuilt['pending'], {self.k: 'deletion_pending'})
        self.assertEqual(self.l.lifecycle_state(self.k), 'deletion_pending')
        self.assertEqual(self.l.lifecycle_state(retired['document_id']), 'deleted')
        self.assertEqual(self.l.lifecycle_state(other['document_id']), 'active')
        self.assertEqual(self.l.lifecycle_state(str(library.uuid4())), 'missing')
        self.assertEqual([d for d, _ in self.l.strict_inventory()], [other])
        for doc in (self.d, retired, other):
            self.assert_reserved(doc['document_id'])
        for doc in (self.d, retired):
            self.assertEqual(self.l.restore_document(doc['document_id'], confirm=True), doc)
        self.assertEqual(len(self.l.strict_inventory()), 3)

    def test_CORE_V05_duplicate_across_states(self):
        self.l.delete_document(self.k, confirm=True)
        shutil.copytree(self.l.trash/self.k/'document', self.path)
        before = tree(self.l.home), tree(self.l.trash), self.l.db.read_bytes()
        self.assertIn('Conflicting identity '+self.k, str(self.l.verify()['issues']))
        for allow in (False, True):
            result = self.l.rebuild_registry(allow_incomplete=allow)
            self.assertFalse(result['installed'])
            self.assertIn('Conflicting identity '+self.k, str(result['issues']))
        with self.assertRaises(library.InventoryIncomplete):
            self.l.strict_inventory()
        with self.assertRaises(Error):
            self.l.restore_document(self.k, confirm=True)
        self.assertEqual(before, (tree(self.l.home), tree(self.l.trash), self.l.db.read_bytes()))

    def test_API_V08_strict_inventory(self):
        self.history()
        d, current = self.l.strict_inventory()[0]
        self.assertEqual(current['revision_id'], d['accepted_revision_ids'][2])
        stray = self.l.home/'unexpected'
        stray.write_text('unreadable inventory entry')
        self.assertEqual(self.l.list_documents(), [d])
        with self.assertRaises(library.InventoryIncomplete):
            self.l.strict_inventory()
        stray.unlink()
        self.sql("UPDATE documents SET purpose='stale'")
        with self.assertRaises(library.InventoryIncomplete):
            self.l.strict_inventory()
        self.l.db.unlink()
        with self.assertRaises(library.InventoryIncomplete):
            self.l.strict_inventory()
        self.assertFalse(self.l.db.exists())

    def test_API_V08_corrupt_original(self):
        self.l.register(files[3], 'Healthy', loc, 'Keep')
        self.orig.write_bytes(b'corrupt')
        self.assertTrue(self.l.rebuild_registry(allow_incomplete=True)['installed'])
        self.assertEqual(len(self.l.list_documents()), 1)
        with self.assertRaises(library.InventoryIncomplete):
            self.l.strict_inventory()
        with self.assertRaises(library.InventoryIncomplete):
            self.l.lifecycle_state(self.k)

    def test_CORE_V04_restore_intent(self):
        self.l.delete_document(self.k, confirm=True)
        with patch.object(library, 'publish', side_effect=OSError('before restore move')), \
                self.assertRaises(OSError):
            self.l.restore_document(self.k, confirm=True)
        self.assertTrue(self.l.rebuild_registry()['installed'])
        self.assertEqual(self.l.lifecycle_state(self.k), 'restore_pending')
        self.assert_reserved(self.k)
        self.assertEqual(self.l.strict_inventory(), [])
        self.assertEqual(self.l.restore_document(self.k, confirm=True), self.d)
        self.assertEqual(self.l.strict_inventory()[0][0], self.d)

    def test_CORE_V05_conflicting_trash(self):
        self.l.delete_document(self.k, confirm=True)
        duplicate = self.l.trash/str(library.uuid4())
        shutil.copytree(self.l.trash/self.k, duplicate)
        before = tree(self.l.trash)
        self.assertIn('Conflicting identity '+self.k, str(self.l.verify()['issues']))
        self.assertFalse(self.l.rebuild_registry(allow_incomplete=True)['installed'])
        with self.assertRaises(library.InventoryIncomplete):
            self.l.lifecycle_state(self.k)
        self.assertEqual(tree(self.l.trash), before)

    def test_CAT_V01_legacy(self):
        self.history()
        before = tree(self.l.home), self.l.document_history(self.k)
        # Recreate exactly the v1 index and absent catalog in this temporary root.
        self.l.db.unlink()
        with registry.connect(self.l.db, True) as db:
            registry.put(db, *before[1])
        shutil.rmtree(self.l.categories)
        self.assertEqual(self.l.list_documents(), [before[1][0]])
        choices = self.l.list_categories()
        self.assertEqual({item['name'] for item in choices.values()}, {'Personal', 'Institutional'})
        self.assertFalse(self.l.categories.exists())
        self.assertEqual(tree(self.l.home), before[0])
        self.assertEqual(self.l.document_history(self.k), before[1])
        category = next(iter(choices))
        with self.assertRaises(Error):
            self.l.register(files[1], 'Context', loc, 'Conflict', category_id=category)
        self.assertEqual(self.l.document_history(self.k), before[1])
        self.assertFalse(self.l.categories.exists())
        self.l.update_metadata(self.k, category_id=category)
        self.assertEqual(self.l.document_history(self.k)[1], before[1][1])
        with registry.connect(self.l.db) as db:
            self.assertEqual(registry.catalog(db), choices)

    def test_CAT_V02_cli(self):
        def cli(*args):
            return json.loads(self.delete_cli(*args))
        category = next(iter(cli('categories')))
        doc = cli('register', files[3], 'Other', loc, 'Test', '--category-id', category)
        self.assertEqual(doc['category_id'], category)
        self.assertEqual(cli('classify', self.k, category)['category_id'], category)
        self.assertNotIn('category_id', cli('unclassify', self.k))
        self.delete_cli('classify', self.k, 'unknown', ok=False)
        self.assertEqual(self.l.get_document(self.k), self.d)

    def test_CAT_V03_assignment(self):
        self.history()
        original, history = self.l.document_history(self.k)
        files_before = tree(self.path)
        for category in self.l.list_categories():
            updated = self.l.update_metadata(self.k, category_id=category)
            self.assertEqual(updated, dict(original, category_id=category))
            self.assertEqual(self.l.document_history(self.k)[1], history)
            self.assertEqual(self.l.strict_inventory()[0][0], updated)
            self.assertEqual(json.loads((self.path/'document.json').read_text()), updated)
        self.l.update_metadata(self.k, category_id=None)
        self.assertEqual(self.l.document_history(self.k), (original, history))
        self.assertEqual(tree(self.path), files_before)

    def test_CAT_V04_V05_CORE_V01_lifecycle(self):
        category = self.l.create_category('  Company   Archives ')
        self.assertEqual(self.l.list_categories()[category]['name'], 'Company Archives')
        self.l.update_metadata(self.k, category_id=category)
        self.l.update_metadata(self.k, name='Updated', purpose='Example', associations=['Updated'])
        self.l.relocate(self.k, 'New')
        self.l.submit_revision(self.k, files[1], note='Second')
        before = self.l.document_history(self.k)
        self.assertEqual(before[0]['category_id'], category)
        self.l.delete_document(self.k, confirm=True)
        self.l.rename_category(category, 'Archives')
        self.l.set_category_active(category, False)
        self.l.create_category('Unused')
        definitions = self.l.list_categories()
        self.l.db.unlink()
        self.assertTrue(self.l.rebuild_registry()['installed'])
        with registry.connect(self.l.db) as db:
            self.assertEqual(registry.catalog(db), definitions)
        self.l.restore_document(self.k, confirm=True)
        self.assertEqual(self.l.document_history(self.k), before)
        self.assertTrue(self.l.rebuild_registry()['installed'])
        self.assertEqual(self.l.document_history(self.k), before)
        self.assertEqual(self.l.list_categories()[category], dict(name='Archives', active=False))
        self.l.update_metadata(self.k, purpose='Keep', category_id=category)
        with self.assertRaises(Error):
            self.l.register(files[3], 'Other', loc, 'Test', category_id=category)

    def test_CORE_V02_names_and_removal(self):
        key = self.l.create_category('Café')
        for name in ('', '  ', 'cafe\u0301', 'ＣＡＦÉ', 'PERSONAL ', 'Unclassified',
                     'a\nb', 'hidden\u200b', 'x'*101):
            with self.subTest(name=name), self.assertRaises(Error):
                self.l.create_category(name)
        with self.assertRaises(Error):
            self.l.rename_category(key, 'Personal')
        with self.assertRaises(Error):
            self.l.remove_category(key)
        self.l.set_category_active(key, False)
        with self.assertRaises(Error):
            self.l.update_metadata(self.k, category_id=key)
        self.l.set_category_active(key, True)
        self.l.update_metadata(self.k, category_id=key)
        with self.assertRaisesRegex(Error, 'in use'):
            self.l.remove_category(key, confirm=True)
        self.interrupt_delete(before_move=True)
        with self.assertRaisesRegex(Error, 'in use'):
            self.l.remove_category(key, confirm=True)
        self.l.restore_document(self.k, confirm=True)
        self.l.delete_document(self.k, confirm=True)
        with self.assertRaisesRegex(Error, 'in use'):
            self.l.remove_category(key, confirm=True)
        self.l.restore_document(self.k, confirm=True)
        self.l.update_metadata(self.k, category_id=None)
        self.l.remove_category(key, confirm=True)
        self.assertNotIn(key, self.l.list_categories())

    def test_CORE_V01_catalog_integrity(self):
        category = self.l.create_category('Private')
        self.l.update_metadata(self.k, category_id=category)
        self.sql("UPDATE categories SET name='Incorrect'")
        with self.assertRaises(library.InventoryIncomplete):
            self.l.strict_inventory()
        self.assertTrue(self.l.rebuild_registry()['installed'])
        self.assertEqual(self.l.get_document(self.k)['category_id'], category)
        catalog = self.l.categories/'catalog.json'
        data = json.loads(catalog.read_text())
        del data['categories'][category]
        catalog.write_text(json.dumps(data))
        self.assertTrue(self.l.verify()['issues'])
        self.assertFalse(self.l.rebuild_registry()['installed'])
        with self.assertRaises(library.InventoryIncomplete):
            self.l.strict_inventory()

    def test_CORE_V01_catalog_interruption(self):
        category = self.l.create_category('Original')
        self.l.update_metadata(self.k, category_id=category)
        before = tree(self.l.home)
        save = library.categories.save

        def interrupted(*args):
            save(*args)
            raise OSError('interrupted after catalog publication')

        with patch.object(library.categories, 'save', interrupted), self.assertRaises(OSError):
            self.l.rename_category(category, 'Published')
        with self.assertRaises(library.InventoryIncomplete):
            self.l.strict_inventory()
        self.assertTrue(self.l.rebuild_registry()['installed'])
        self.assertEqual(self.l.list_categories()[category]['name'], 'Published')
        self.assertEqual(tree(self.l.home), before)
        self.assertEqual(self.l.get_document(self.k)['category_id'], category)

    def test_CORE_V06_trash_round_trip(self):
        category = self.l.create_category('Team')
        self.l.update_metadata(self.k, category_id=category)
        self.history()
        registration, revisions = self.l.document_history(self.k)
        original = tree(self.path)
        deletion = self.l.delete_document(self.k, confirm=True)
        self.l.set_category_active(category, False)
        report = self.l.trash_inventory()
        self.assertFalse(report['blocked'])
        item = report['entries'][self.k]
        self.assertEqual(item['state'], 'deleted')
        self.assertEqual(item['document'], registration)
        self.assertEqual(item['category'], dict(name='Team', active=False))
        self.assertEqual(item['deleted_at'], deletion['deleted_at'])
        self.assertEqual(item['revisions'], [{k:v for k,v in r.items() if k != 'storage_path'}
                                             for r in revisions])
        self.assertEqual(self.l.strict_inventory(), [])
        self.l.restore_document(self.k, confirm=True, expected=item)
        self.assertEqual(tree(self.path), original)
        self.assertEqual(self.l.document_history(self.k), (registration, revisions))
        self.assertEqual(self.l.strict_inventory(), [(registration, revisions[-1])])
        self.assertFalse(self.l.trash_inventory()['entries'])

    def test_TR_V03_pending_delete(self):
        self.interrupt_delete(before_move=False)
        item = self.l.trash_inventory()['entries'][self.k]
        self.assertEqual(item['state'], 'deletion_pending')
        with self.assertRaises(Error):
            self.l.restore_document(self.k, confirm=True, expected=item)
        self.assertEqual(self.l.list_documents(), [])
        self.assertTrue(self.l.reconcile(True)['repaired'])
        self.assertEqual(self.l.trash_inventory()['entries'][self.k]['state'], 'deleted')

    def test_TR_V04_conflict_and_changed_review(self):
        category = self.l.create_category('Work')
        self.l.update_metadata(self.k, category_id=category)
        self.l.delete_document(self.k, confirm=True)
        slot = self.l.trash/self.k
        item = self.l.trash_inventory()['entries'][self.k]
        self.l.rename_category(category, 'New label')
        with self.assertRaisesRegex(Error, 'changed'):
            self.l.restore_document(self.k, confirm=True, expected=item)
        shutil.copytree(slot/'document', self.path)
        before = tree(self.l.home), tree(slot), dump(self.l)
        report = self.l.trash_inventory()
        self.assertTrue(report['blocked'])
        self.assertEqual(report['entries'][self.k]['state'], 'integrity_error')
        with self.assertRaises(Error):
            self.l.restore_document(self.k, confirm=True)
        self.assertEqual(before, (tree(self.l.home), tree(slot), dump(self.l)))

    def test_TR_V05_interrupted_after_commit(self):
        self.history()
        before = self.l.document_history(self.k)
        self.l.delete_document(self.k, confirm=True)
        slot = self.l.trash/self.k
        publish = library.publish

        def stop(source, target):
            if source == slot:
                raise OSError('stop before slot archival')
            publish(source, target)

        with patch.object(library, 'publish', stop), self.assertRaises(OSError):
            self.l.restore_document(self.k, confirm=True)
        self.l = DocumentLibrary(self.l.root)
        self.assertIn(self.k, str(dump(self.l)))
        self.assertEqual(self.l.strict_inventory(), [])
        self.assertEqual(self.l.list_documents(), [])
        with self.assertRaises(library.DeletedDocument):
            self.l.retrieve(self.k)
        item = self.l.trash_inventory()['entries'][self.k]
        self.assertEqual(item['state'], 'restore_pending')
        self.l.restore_document(self.k, confirm=True, expected=item)
        self.assertEqual(self.l.document_history(self.k), before)
        self.assertEqual(len(self.l.strict_inventory()), 1)
