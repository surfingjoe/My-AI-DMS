import fcntl
import os
import stat
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from . import registry
from .storage import (Error, check, component, location, identity, publish,
                      sync, read, write, copy_source, verify)


def now():
    return datetime.now(timezone.utc).isoformat()


def timestamp(value):
    check(datetime.fromisoformat(value).utcoffset() is not None, 'Missing timezone')


def validate(d):
    check(set(d) == set('document_id document_name purpose organizational_location '
                        'organizational_associations registered_at current_revision accepted_revision_ids'.split()),
          'Unexpected registration fields')
    identity(d['document_id'])
    component(d['document_name'])
    location(d['organizational_location'])
    check(type(d['purpose']) is str, 'Invalid purpose')
    timestamp(d['registered_at'])
    a = d['organizational_associations']
    check(type(a) is list and all(type(s) is str and s.strip() for s in a)
          and len(set(a)) == len(a), 'Invalid associations')
    a.sort()
    ids = d['accepted_revision_ids']
    n = d['current_revision']
    check(type(ids) is list and type(n) is int and 1 <= n <= len(ids)
          and len(set(ids)) == len(ids), 'Invalid revision mapping')
    for rid in ids:
        identity(rid)


def entries(folder):
    result = {}
    for item in folder.iterdir():
        check(not item.is_symlink(), f'Symlink forbidden {item}')
        result[item.name] = item
    return result


class DeletedDocument(Error):
    """The permanent reference remains retired while its record is in Trash."""


class DestinationConflict(Error):
    def __init__(self, document, registered):
        self.name = document['document_name']
        self.location = document['organizational_location']
        self.registered = registered
        super().__init__(f'Name conflict for {self.name} in {self.location}')


class DocumentLibrary:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.home = self.root / 'Knowledge Library'
        self.trash = self.root / 'Trash'
        self.state = self.root / '.dms'
        self.db = self.state / 'registry.sqlite3'
        self.stage = self.state / 'staging'

    @contextmanager
    def lock(self, exclusive=False):
        check(self.home.is_dir() and not self.home.is_symlink(), 'Missing or unsafe Knowledge Library')
        for p in (self.state, self.stage):
            p.mkdir(mode=0o700, exist_ok=True)
            check(not p.is_symlink(), p)
        with open(self.state/'library.lock', 'a', opener=self._open) as f:
            fcntl.flock(f, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
            try:
                for p in self.state.iterdir():
                    check(not p.is_symlink(), p)
                yield
            except Exception as exc:
                self.log(str(exc))
                raise

    @staticmethod
    def _open(path, flags):
        return os.open(path, flags | os.O_NOFOLLOW, 0o600)

    def log(self, message):
        with open(self.state/'integrity.log', 'a', opener=self._open) as f:
            print(now(), repr(message), file=f)

    def init(self):
        self.home.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self.lock(True):
            check(not self.db.exists() and not any(self.home.iterdir()), 'Existing library, use rebuild')
            with registry.connect(self.db, True):
                pass

    def folder(self, d):
        return self.home / location(d['organizational_location']) / component(d['document_name'])

    def inspect(self, path, d, *, retained=False):
        validate(d)
        check(retained or path == self.folder(d), f'Location mismatch {path}')
        ids = d['accepted_revision_ids']
        expected = {'document.json'} | {f'{i:04}' for i in range(1, len(ids)+1)}
        diff = set(entries(path)) ^ expected
        check(not diff, f'Ambiguous revision or missing entry {diff}')
        revs = []
        for i, rid in enumerate(ids, 1):
            sub = path/f'{i:04}'
            check(set(entries(sub)) == {'revision.json','original'}, sub)
            r = read(sub/'revision.json')
            check(set(r) == set('document_id revision_id revision_sequence original_filename '
                                'file_size sha256 revision_note submitted_at'.split()), sub)
            check(r['document_id'] == d['document_id'] and rid == r['revision_id']
                  and type(r['revision_sequence']) is int and r['revision_sequence'] == i
                  and type(r['file_size']) is int and r['file_size'] >= 0
                  and isinstance(r['revision_note'], (str, type(None))), sub)
            timestamp(r['submitted_at'])
            name = component(r['original_filename'])
            check(set(entries(sub/'original')) == {name}, f'Missing or extra original {sub}')
            original = sub/'original'/name
            verify(original, r)
            r['storage_path'] = str(self.folder(d).relative_to(self.home) / original.relative_to(path))
            revs.append(r)
        return d, revs

    def scan(self, *, deleted=None, ignore=None):
        valid, issues, owners = {}, [], {}
        def walk(path):
            try:
                # Validate each child inside its own error boundary. Never descend
                # into symlinks or treat a damaged document as an organization.
                mode = path.lstat().st_mode
                check(not stat.S_ISLNK(mode), 'Symlink forbidden')
                check(stat.S_ISDIR(mode), 'Unexpected organizational entry')
                children = list(path.iterdir())
                metadata = path/'document.json'
                if metadata in children:
                    d = read(metadata)
                    key = identity(d['document_id'])
                    for uid in [key, *d.get('accepted_revision_ids', [])]:
                        owners.setdefault(uid, []).append(key)
                    valid[key] = self.inspect(path, d, retained=(key == ignore))
                else:
                    for child in children:
                        walk(child)
            except (Error, OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
                issues.append(f'{path}: {exc}')
        walk(self.home)
        for key, slot in self._slots().items():
            if key == ignore:
                continue
            if key in valid:
                valid.pop(key)
                issues.append(f'Unresolved deletion or restoration {key}')
            if deleted is not None:
                try:
                    record, pair = self._retained(key, slot)
                    deleted[key] = pair
                except (Error, OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
                    issues.append(f'Unverified Trash entry {key}: {exc}')
        for uid, keys in owners.items():
            if len(keys) > 1:
                issues.append(f'Conflicting identity {uid}')
                for key in keys:
                    valid.pop(key, None)
        for issue in issues:
            self.log(issue)
        return valid, issues

    def checked(self, db, partial=False):
        valid, issues = self.scan()
        if not partial:
            check(not issues, issues)
        stored = dict(registry.inventory(db))
        check(valid == stored and not db.execute('PRAGMA foreign_key_check').fetchall(),
              'Registry mismatch, run reconcile')
        return stored

    def list_documents(self, location=None, association=None, purpose=None):
        with self.lock(), registry.connect(self.db) as db:
            return [d for d, _ in self.checked(db, partial=True).values()
                    if (location is None or location == d['organizational_location'])
                    and (association is None or association in d['organizational_associations'])
                    and (purpose is None or purpose == d['purpose'])]

    def _get(self, db, key):
        key = identity(key)
        if key in self._slots():
            raise DeletedDocument(f'Document {key} was deleted or its deletion is pending. Access is blocked.')
        records = dict(registry.inventory(db))
        check(key in records, f'Unknown document {key}')
        d, revs = records[key]
        folder = self.folder(d)
        current = self.home
        for part in folder.relative_to(self.home).parts:
            check(not (current/'document.json').exists(), 'Nested document')
            current /= part
            check(not current.is_symlink(), current)
        # An otherwise valid path is unsafe if another document claims its identity.
        valid, issues = self.scan()
        check(key in valid, issues or f'Missing authority {key}')
        actual = valid[key]
        check(actual == (d, revs), f'Registry mismatch {key}')
        return actual

    def get_document(self, key):
        with self.lock(), registry.connect(self.db) as db:
            return self._get(db, key)[0]

    def list_revisions(self, key):
        with self.lock(), registry.connect(self.db) as db:
            return self._get(db, key)[1]

    def get_reference(self, key):
        d = self.get_document(key)
        return dict(label=d['organizational_location']+'/'+d['document_name'],
                    reference='urn:uuid:'+d['document_id'])

    def retrieve(self, key, sequence=None, output=None):
        with self.lock(), registry.connect(self.db) as db:
            d, revs = self._get(db, key)
            n = d['current_revision'] if sequence is None else sequence
            check(type(n) is int and 1 <= n <= len(revs), 'Unknown revision')
            r = revs[n-1]
            data = verify(self.home/r['storage_path'], r)
            if output is None:
                return data
            out = Path(output).resolve()
            check(not out.is_relative_to(self.root), 'Export outside library only')
            with tempfile.NamedTemporaryFile(dir=out.parent) as f:
                f.write(data)
                f.flush()
                verify(Path(f.name), r)
                os.link(f.name, out)
            return str(out)

    def destination(self, d):
        validate(d)
        target = self.folder(d)
        parent = self.home
        for part in d['organizational_location'].split('/'):
            check(part != 'document.json', 'Reserved organizational component')
            parent /= part
            check(not parent.is_symlink() and not (parent/'document.json').exists(),
                  f'Cannot enter document {parent}')
            parent.mkdir(exist_ok=True)
            sync(parent.parent)
        check(target.name != 'document.json', 'Reserved document name')
        if os.path.lexists(target):
            raise DestinationConflict(d, not target.is_symlink() and (target/'document.json').is_file())
        check(parent.stat().st_dev == self.stage.stat().st_dev, 'Cross-device destination')
        return target

    def register(self, source, name, location, purpose, associations=(), note=None):
        d = dict(document_id=str(uuid4()), document_name=name, purpose=purpose,
                 organizational_location=location, organizational_associations=list(associations),
                 registered_at=now(), current_revision=1, accepted_revision_ids=[])
        return self._submit(source, note, d, None)

    def submit_revision(self, key, source, note=None):
        return self._submit(source, note, None, key)

    def _submit(self, source, note, d, key):
        with self.lock(True), registry.connect(self.db) as db:
            new = d is not None
            self.checked(db)
            if not new:
                d, _ = self._get(db, key)
            check(isinstance(note, (str, type(None))), 'Invalid note')
            source = Path(source)
            check(source.is_file(), 'Invalid source')
            rid = str(uuid4())
            d['accepted_revision_ids'].append(rid)
            n = d['current_revision'] = len(d['accepted_revision_ids'])
            target = self.destination(d) if new else self.folder(d)
            work = Path(tempfile.mkdtemp(dir=self.stage))
            sub = work/f'{n:04}'
            (sub/'original').mkdir(parents=True)
            dest = sub/'original'/component(source.name)
            size, digest = copy_source(source, dest)
            r = dict(document_id=d['document_id'], revision_id=rid, revision_sequence=n,
                     original_filename=source.name, file_size=size, sha256=digest,
                     submitted_at=now(), revision_note=note)
            verify(dest, r)
            write(sub/'revision.json', r)
            if new:
                write(work/'document.json', d)
                publish(work, target)
            else:
                publish(sub, target/sub.name)
                write(target/'document.json', d)
                work.rmdir()
            registry.put(db, *self.inspect(target, d))
            return d

    def update_metadata(self, key, *, name=None, purpose=None, location=None, associations=None):
        with self.lock(True), registry.connect(self.db) as db:
            d, _ = self._get(db, key)
            self.checked(db)
            old = self.folder(d)
            if name is not None:
                d['document_name'] = name
            if purpose is not None:
                d['purpose'] = purpose
            if location is not None:
                d['organizational_location'] = location
            if associations is not None:
                d['organizational_associations'] = list(associations)
            validate(d)
            target = self.folder(d)
            if old != target:
                publish(old, self.destination(d))
            write(target/'document.json', d)
            registry.put(db, *self.inspect(target, d))
            return d

    def relocate(self, key, location):
        return self.update_metadata(key, location=location)

    def reconcile(self, repair=False):
        with self.lock(repair):
            deleted = {}
            valid, issues = self.scan(deleted=deleted)
            with registry.connect(self.db) as db:
                stored = dict(registry.inventory(db))
                differences = {k: dict(authority=valid.get(k), registry=stored.get(k))
                               for k in valid.keys() | stored.keys() if valid.get(k) != stored.get(k)}
                if db.execute('PRAGMA foreign_key_check').fetchall() and not differences:
                    issues.append('Foreign key conflict, rebuild required')
                if stored.keys() - valid.keys() - deleted.keys():
                    issues.append('Registry records without verified authority')
                retired = stored.keys() & deleted.keys()
                if repair and not issues:
                    for k in retired:
                        registry.remove(db, k)
                    for k in differences.keys() - retired:
                        registry.put(db, *valid[k])
                    self.checked(db)
            return dict(issues=issues, pending_deletions=sorted(retired), differences=differences, repaired=repair and not issues,
                        staging=[p.name for p in self.stage.iterdir()], verified=len(valid))

    def verify(self):
        """Check authoritative files without opening or creating a registry."""
        with self.lock():
            valid, issues = self.scan(deleted={})
            return dict(verified=len(valid), issues=issues)

    def rebuild_registry(self, allow_incomplete=False):
        with self.lock(True):
            valid, issues = self.scan(deleted={})
            candidate = self.state/f'candidate-{uuid4()}.sqlite3'
            with registry.connect(candidate, True) as db:
                for pair in valid.values():
                    registry.put(db, *pair)
            with registry.connect(candidate) as db:
                check(db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
                      and not db.execute('PRAGMA foreign_key_check').fetchall()
                      and dict(registry.inventory(db)) == valid, 'Candidate validation failed')
            sync(candidate)
            sync(self.state)
            result = dict(issues=issues, verified=len(valid), installed=False, candidate=str(candidate))
            if issues and allow_incomplete is not True:
                return result
            if any(self.state.glob('registry.sqlite3-*')):
                raise Error(f'Resolve SQLite sidecars before replacement, validated {candidate}')
            if self.db.exists():
                backup = self.state/f'previous-{uuid4()}.sqlite3'
                os.link(self.db, backup)
                sync(self.state)
                result['previous'] = str(backup)
            os.replace(candidate, self.db)
            sync(self.state)
            result.update(installed=True, candidate=str(self.db))
            return result

    def list_locations(self):
        """Return existing organizational paths, stopping at document boundaries."""
        with self.lock():
            def visit(folder):
                children = entries(folder)
                if 'document.json' in children:
                    return
                if folder != self.home:
                    yield folder.relative_to(self.home).as_posix()
                for child in children.values():
                    if child.is_dir():
                        yield from visit(child)
            return sorted(visit(self.home))

    def document_history(self, key):
        """Return registration and revision metadata from the same locked read."""
        with self.lock(), registry.connect(self.db) as db:
            return self._get(db, key)

    def _slots(self):
        """Reserve identities even when an operation or deletion record is incomplete."""
        try:
            info = self.trash.lstat()
        except FileNotFoundError:
            return {}
        check(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid()
              and not info.st_mode & 0o077, 'Trash must be a private local directory')
        slots = entries(self.trash)
        for key, path in slots.items():
            check(identity(key) == key and path.is_dir(), 'Invalid Trash destination')
        return slots

    def _retained(self, key, slot, *, resuming=False):
        expected = {'deletion.json','document'}
        if resuming:
            expected.add('restore.json')
        check(set(entries(slot)) == expected, 'Incomplete Trash operation')
        record = read(slot/'deletion.json')
        timestamp(record['deleted_at'])
        folder = slot/'document'
        d = read(folder/'document.json')
        check(record['document_id'] == key == d['document_id']
              and record['original_location'] == d['organizational_location']
              and record['document_name'] == d['document_name']
              and record['revision_count'] == len(d['accepted_revision_ids']), 'Deletion record mismatch')
        return record, self.inspect(folder, d, retained=True)

    def delete_document(self, key, *, confirm=False, expected=None):
        check(confirm is True, 'Explicit deletion confirmation required')
        key = identity(key)
        with self.lock(True), registry.connect(self.db) as db:
            d, revisions = self._get(db, key)
            self.checked(db)
            check(expected is None or d == expected, 'Registration changed. Review deletion again.')
            source = self.folder(d)
            self.trash.mkdir(mode=0o700, exist_ok=True)
            sync(self.root)
            check(key not in self._slots(), 'Trash destination occupied')
            check(source.stat().st_dev == self.trash.stat().st_dev == self.stage.stat().st_dev,
                  'Cross-device Trash move')
            record = dict(document_id=key, document_name=d['document_name'],
                          original_location=d['organizational_location'],
                          revision_count=len(revisions), deleted_at=now())
            work = Path(tempfile.mkdtemp(dir=self.stage))
            write(work/'deletion.json', record)
            slot = self.trash/key
            publish(work, slot)
            publish(source, slot/'document')
            self._retained(key, slot)
            registry.remove(db, key)
        return record

    def restore_document(self, key, *, confirm=False, location=None):
        """Restore verified content or finish recovery of a move interrupted before commit."""
        check(confirm is True, 'Explicit restoration confirmation required')
        key = identity(key)
        with self.lock(True), registry.connect(self.db) as db:
            slot = self._slots().get(key)
            check(slot is not None, 'No matching Trash record')
            active, issues = self.scan(ignore=key)
            check(not issues, issues)
            contents = entries(slot)
            if 'document' in contents:
                check(key not in active, 'Identity already exists in active library')
                record, (d, revisions) = self._retained(key, slot, resuming='restore.json' in contents)
                if location is not None:
                    d['organizational_location'] = location
                if 'restore.json' in contents:
                    check(read(slot/'restore.json') == d, 'Repeat the original recovery destination')
                target = self.destination(d)
                check(target.parent.stat().st_dev == slot.stat().st_dev, 'Cross-device restoration')
                write(slot/'restore.json', d)
                publish(slot/'document', target)
            else:
                # A durable intent exists but the directory is already on the active side.
                check(set(contents) <= {'deletion.json','restore.json'}, 'Unexpected Trash entries')
                record = read(slot/'deletion.json')
                timestamp(record['deleted_at'])
                check(record['document_id'] == key, 'Wrong deletion identity')
                if 'restore.json' in contents:
                    d = read(slot/'restore.json')
                else:
                    check(key in active, 'Missing preserved document')
                    d = active[key][0]
                validate(d)
                check(d['document_id'] == key and (location is None or location == d['organizational_location']),
                      'Review the recorded recovery destination')
                target = self.folder(d)
                parent = self.home
                for part in target.relative_to(self.home).parts:
                    parent /= part
                    check(not parent.is_symlink() and parent.is_dir(), 'Unsafe restoration path')
                check(record['document_name'] == d['document_name']
                      and record['revision_count'] == len(d['accepted_revision_ids']), 'Deletion record mismatch')
                old = read(target/'document.json')
                check(old == d or old == dict(d, organizational_location=record['original_location']),
                      'Unexpected active document')
                self.inspect(target, old, retained=True)
            if read(target/'document.json') != d:
                write(target/'document.json', d)
            pair = self.inspect(target, d)
            registry.put(db, *pair)
            publish(slot, self.state/f'restored-{key}-{uuid4()}')
        return d
