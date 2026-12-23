import fcntl
import os
import sqlite3
import stat
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from . import categories, registry
from .categories import CategoryError
from .storage import (Error, check, component, location, identity, publish,
                      sync, read, write, copy_source, verify)


def now():
    return datetime.now(timezone.utc).isoformat()


def timestamp(value):
    check(datetime.fromisoformat(value).utcoffset() is not None, 'Missing timezone')


_UNCHANGED = object()


def validate(d):
    if 'category_id' in d:
        check(isinstance(d['category_id'], str) and identity(d['category_id']) == d['category_id'],
              'Invalid category identity')
    check(set(d) - {'category_id'} == set('document_id document_name purpose organizational_location '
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


class InventoryIncomplete(Error):
    """The authoritative active set could not be established."""


class IdentityConflict(Error):
    """A generated identity is already reserved."""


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
        self.categories = self.root / 'Categories'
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
            catalog = categories.load(self.categories)
            with registry.connect(self.db, True) as db:
                self._save_catalog(db, catalog)

    def _save_catalog(self, db, catalog):
        registry.sync_catalog(db, catalog)
        categories.save(self.categories, self.stage, catalog)

    def _check_catalog(self, db):
        stored = registry.catalog(db)
        if stored is not None:
            check(self.categories.is_dir() and stored == categories.load(self.categories),
                  'Registry mismatch in categories, rebuild required')
        else:
            check(not os.path.lexists(self.categories), 'Registry mismatch in categories, rebuild required')

    def list_categories(self):
        with self.lock():
            if not os.path.lexists(self.categories) and self.db.exists():
                with registry.connect(self.db) as db:
                    check(not registry.indexed(db), 'Missing category catalog')
            return categories.load(self.categories)

    def _ensure_catalog(self, db, doc):
        if 'category_id' in doc and not registry.indexed(db):
            self._save_catalog(db, categories.load(self.categories))
            # Complete the legacy upgrade before publishing document changes.
            db.commit()

    def create_category(self, name):
        return self._change_category(None, name=categories.normalize(name))

    def rename_category(self, key, name):
        return self._change_category(identity(key), name=categories.normalize(name))

    def set_category_active(self, key, active):
        check(type(active) is bool, 'Invalid category status')
        return self._change_category(identity(key), active=active)

    def remove_category(self, key, *, confirm=False):
        if confirm is not True:
            raise CategoryError('Confirm category removal first.')
        return self._change_category(identity(key), remove=True)

    def _change_category(self, key, *, name=None, active=None, remove=False):
        with self.lock(True), registry.connect(self.db) as db:
            current, deleted, pending = self._snapshot(db)
            catalog = categories.load(self.categories)
            if name and any(k != key and c['name'].casefold() == name.casefold()
                            for k, c in catalog.items()):
                raise CategoryError('That category name is already in use.')
            if key is None:
                key = str(uuid4())
                check(key not in catalog, 'Category identity conflict')
                catalog[key] = dict(name=name, active=True)
            elif key not in catalog:
                raise CategoryError('This category no longer exists.')
            elif remove:
                pairs = [*current.values(), *deleted.values(), *(pair for _, pair in pending.values())]
                if any(d.get('category_id') == key for d, _ in pairs):
                    raise CategoryError('Category is in use by an active, deleted or pending document.')
                del catalog[key]
            elif name is not None:
                catalog[key]['name'] = name
            else:
                catalog[key]['active'] = active
            self._save_catalog(db, catalog)
            return key

    def folder(self, d):
        return self.home / location(d['organizational_location']) / component(d['document_name'])

    def inspect(self, path, d, *, retained=False):
        validate(d)
        if 'category_id' in d:
            check(self.categories.is_dir() and d['category_id'] in categories.load(self.categories),
                  'Unknown category reference')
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

    def scan(self, *, deleted=None, pending=None, conflicts=None):
        valid, issues, owners = {}, [], {}
        slots = self._slots()
        paths = {}

        def claim(key, d):
            claimed = identity(d['document_id'])
            if claimed != key:
                owners.setdefault(claimed, []).append(key)
            for uid in [key, *d.get('accepted_revision_ids', [])]:
                owners.setdefault(identity(uid), []).append(key)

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
                    claim(key, d)
                    paths[key] = path
                    # A restore move may precede the location metadata update.
                    moving = pending is not None and key in slots
                    valid[key] = self.inspect(path, d, retained=moving)
                else:
                    for child in children:
                        walk(child)
            except (Error, OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
                issues.append(f'{path}: {exc}')
        walk(self.home)
        for key, slot in slots.items():
            active = valid.pop(key, None)
            if deleted is None:
                if active:
                    issues.append(f'Unresolved deletion or restoration {key}')
                continue
            try:
                self._inspect_slot(key, slot, active, paths.get(key), deleted, pending, claim)
            except (Error, OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
                issues.append(f'Unverified Trash entry {key}: {exc}')
        for uid, keys in owners.items():
            if len(keys) > 1:
                if conflicts is not None:
                    conflicts.add(uid)
                issues.append(f'Conflicting identity {uid}')
                for key in keys:
                    valid.pop(key, None)
                    if deleted is not None:
                        deleted.pop(key, None)
                    if pending is not None:
                        pending.pop(key, None)
        for issue in issues:
            self.log(issue)
        return valid, issues

    def _inspect_slot(self, key, slot, active, path, deleted, pending, claim):
        contents = entries(slot)
        if 'document' in contents:
            retained = read(slot/'document'/'document.json')
            claim(key, retained)
            check(path is None, f'Unresolved deletion or restoration {key}')
            restoring = 'restore.json' in contents
            _, pair = self._retained(key, slot, resuming=restoring)
            if restoring:
                self._restore_intent(slot, pair[0])
                check(pending is not None, 'Unresolved restoration')
                pending[key] = ('restore_pending', pair)
            else:
                deleted[key] = pair
        else:
            check(active and pending is not None, 'Unresolved deletion or restoration')
            check(set(contents) <= {'deletion.json', 'restore.json'}, 'Unexpected Trash entries')
            record = read(slot/'deletion.json')
            timestamp(record['deleted_at'])
            d = active[0]
            original = dict(d, organizational_location=location(record['original_location']))
            check(record['document_id'] == key and record['document_name'] == d['document_name']
                  and record['revision_count'] == len(active[1]), 'Deletion record mismatch')
            restoring = 'restore.json' in contents
            target = self._restore_intent(slot, original) if restoring else original
            check(d in (original, target) and path == self.folder(target),
                  'Unexpected pending document')
            pending[key] = ('restore_pending' if restoring else 'deletion_pending', active)

    @staticmethod
    def _restore_intent(slot, original):
        target = read(slot/'restore.json')
        validate(target)
        check(target == dict(original, organizational_location=target['organizational_location']),
              'Restore intent mismatch')
        return target

    def _snapshot(self, db):
        """Caller holds the library lock. Reconcile without repairing any state."""
        deleted, pending = {}, {}
        self._check_catalog(db)
        active, issues = self.scan(deleted=deleted, pending=pending)
        check(not issues, issues)
        return self._compare_registry(db, active, deleted, pending)

    @staticmethod
    def _compare_registry(db, active, deleted, pending):
        check(db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok', 'Registry integrity failure')
        stored = dict(registry.inventory(db))
        check(not db.execute('PRAGMA foreign_key_check').fetchall(), 'Registry foreign key conflict')
        for key, pair in deleted.items():
            # The directory move can commit before the registry transaction.
            if key in stored:
                pending[key] = ('deletion_pending', pair)
        for key, (_, pair) in pending.items():
            if key in stored:
                check(stored.pop(key) == pair, 'Pending registry mismatch')
        check(active == stored, 'Registry mismatch')
        return stored, deleted, pending

    def strict_inventory(self, *, with_categories=False):
        """Return UUID-ordered pairs and optionally the same snapshot's catalog."""
        try:
            with self.lock(), registry.connect(self.db) as db:
                active, _, _ = self._snapshot(db)
                pairs = [(d, revs[d['current_revision'] - 1]) for d, revs in active.values()]
                if with_categories:
                    return pairs, categories.load(self.categories)
                return pairs
        except (Error, OSError, sqlite3.Error, ValueError, TypeError, KeyError,
                AttributeError, RecursionError) as exc:
            raise InventoryIncomplete('Cannot establish complete inventory') from exc

    def read_active(self, key, sequence=None):
        """Classify and read one verified document without releasing the shared lock."""
        key = identity(key)
        with self.lock(), registry.connect(self.db) as db:
            active, deleted, pending = self._snapshot(db)
            if key in pending:
                return pending[key][0], None
            if key in deleted:
                return 'deleted', None
            if key not in active:
                return 'missing', None
            d, revs = active[key]
            category = categories.load(self.categories).get(d.get('category_id'))
            content = None
            if sequence is not None:
                if type(sequence) is not int or not 1 <= sequence <= len(revs):
                    return 'revision_missing', None
                content = self._revision_bytes(revs[sequence - 1])
            return 'active', (d, revs, category, content)

    def lifecycle_state(self, key):
        """Classify a verified UUID. Inconclusive inspection raises InventoryIncomplete."""
        key = identity(key)
        try:
            return self.read_active(key)[0]
        except (Error, OSError, sqlite3.Error, ValueError, TypeError, KeyError,
                AttributeError, RecursionError) as exc:
            raise InventoryIncomplete('Cannot establish complete inventory') from exc

    def checked(self, db, partial=False):
        self._check_catalog(db)
        valid, issues = self.scan()
        if not partial:
            check(not issues, issues)
        stored = dict(registry.inventory(db))
        if partial and stored.keys() & self._slots().keys():
            # An interrupted move can leave a matching SQL row under reservation.
            return self._snapshot(db)[0]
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
        self._check_catalog(db)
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

    def _revision_bytes(self, revision):
        return verify(self.home/revision['storage_path'], revision)

    def retrieve(self, key, sequence=None, output=None):
        with self.lock(), registry.connect(self.db) as db:
            d, revs = self._get(db, key)
            n = d['current_revision'] if sequence is None else sequence
            check(type(n) is int and 1 <= n <= len(revs), 'Unknown revision')
            r = revs[n-1]
            data = self._revision_bytes(r)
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

    def register(self, source, name, location, purpose, associations=(), note=None, *, category_id=None):
        d = dict(document_name=name, purpose=purpose,
                 organizational_location=location, organizational_associations=list(associations),
                 registered_at=now(), current_revision=1, accepted_revision_ids=[])
        return self._submit(source, note, d, None, category_id)

    def submit_revision(self, key, source, note=None):
        return self._submit(source, note, None, key)

    def _submit(self, source, note, d, key, category_id=None):
        with self.lock(True), registry.connect(self.db) as db:
            new = d is not None
            active, deleted, pending = self._snapshot(db)
            reserved = set(active) | set(deleted) | set(pending)
            for records in (active, deleted):
                for doc, _ in records.values():
                    reserved.update(doc['accepted_revision_ids'])
            for _, (doc, _) in pending.values():
                reserved.update(doc['accepted_revision_ids'])

            def allocate():
                uid = str(uuid4())
                if uid in reserved:
                    raise IdentityConflict(f'Identity already reserved {uid}')
                reserved.add(uid)
                return uid

            if new:
                d['document_id'] = allocate()
                categories.assign(d, category_id, categories.load(self.categories))
            else:
                d, _ = self._get(db, key)
            check(isinstance(note, (str, type(None))), 'Invalid note')
            source = Path(source)
            check(source.is_file(), 'Invalid source')
            rid = allocate()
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
                self._ensure_catalog(db, d)
                publish(work, target)
            else:
                publish(sub, target/sub.name)
                write(target/'document.json', d)
                work.rmdir()
            registry.put(db, *self.inspect(target, d))
            return d

    def update_metadata(self, key, *, name=None, purpose=None, location=None, associations=None, category_id=_UNCHANGED):
        with self.lock(True), registry.connect(self.db) as db:
            d, _ = self._get(db, key)
            self.checked(db)
            old = self.folder(d)
            if category_id is not _UNCHANGED:
                categories.assign(d, category_id, categories.load(self.categories))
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
                self.destination(d)
            self._ensure_catalog(db, d)
            if old != target:
                publish(old, target)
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
                self._check_catalog(db)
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
            pending = {}
            try:
                categories.load(self.categories)
            except (Error, OSError, ValueError, TypeError) as exc:
                return dict(verified=0, issues=[f'Invalid category catalog: {exc}'], pending={})
            valid, issues = self.scan(deleted={}, pending=pending)
            return dict(verified=len(valid), issues=issues,
                        pending={key: state for key, (state, _) in pending.items()})

    def rebuild_registry(self, allow_incomplete=False):
        with self.lock(True):
            conflicts, pending = set(), {}
            valid, issues = self.scan(deleted={}, pending=pending, conflicts=conflicts)
            catalog = categories.load(self.categories) if os.path.lexists(self.categories) else None
            if catalog is None and self.db.is_file():
                try:
                    with registry.connect(self.db) as existing:
                        check(not registry.indexed(existing), 'Missing category catalog')
                except sqlite3.DatabaseError:
                    pass  # A damaged legacy index can still be rebuilt from authority.
            candidate = self.state/f'candidate-{uuid4()}.sqlite3'
            with registry.connect(candidate, True) as db:
                if catalog is not None:
                    registry.sync_catalog(db, catalog)
                for pair in valid.values():
                    registry.put(db, *pair)
            with registry.connect(candidate) as db:
                check(db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
                      and not db.execute('PRAGMA foreign_key_check').fetchall()
                      and registry.catalog(db) == catalog and dict(registry.inventory(db)) == valid, 'Candidate validation failed')
            sync(candidate)
            sync(self.state)
            result = dict(issues=issues, verified=len(valid), installed=False, candidate=str(candidate),
                          pending={key: state for key, (state, _) in pending.items()})
            if conflicts or (issues and allow_incomplete is not True):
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

    def _trash_entry(self, key, slot, deleted, pending, catalog):
        if key in pending:
            state, pair = pending[key]
        elif key in deleted:
            state, pair = 'deleted', deleted[key]
        else:
            return dict(document_id=key, state='integrity_error')
        d, revs = pair
        record = read(slot/'deletion.json')
        destination = record['original_location']
        if state == 'restore_pending':
            destination = read(slot/'restore.json')['organizational_location']
        return dict(document_id=key, state=state, document=d,
                    category=catalog.get(d.get('category_id')),
                    deleted_at=record['deleted_at'], original_location=record['original_location'],
                    destination=destination,
                    revisions=[{k: v for k, v in r.items() if k != 'storage_path'} for r in revs])

    def trash_inventory(self):
        """Inspect under one shared lock. Keep damaged slots visible but block writes."""
        with self.lock(), registry.connect(self.db) as db:
            slots = self._slots()
            deleted, pending = {}, {}
            active, issues = self.scan(deleted=deleted, pending=pending)
            catalog = categories.load(self.categories)
            blocked = bool(issues)
            try:
                self._check_catalog(db)
                self._compare_registry(db, active, deleted, pending)
            except Error:
                blocked = True
            items = {key: self._trash_entry(key, slot, deleted, pending, catalog)
                     for key, slot in sorted(slots.items())}
            return dict(entries=items, blocked=blocked)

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

    def restore_document(self, key, *, confirm=False, location=None, expected=None):
        """Restore verified content or finish recovery of a move interrupted before commit."""
        check(confirm is True, 'Explicit restoration confirmation required')
        key = identity(key)
        with self.lock(True), registry.connect(self.db) as db:
            slot = self._slots().get(key)
            check(slot is not None, 'No matching Trash record')
            # Validate all claims before allowing this slot to move or resume.
            _, deleted, pending = self._snapshot(db)
            if expected is not None:
                reviewed = self._trash_entry(key, slot, deleted, pending, categories.load(self.categories))
                check(reviewed['state'] in ('deleted', 'restore_pending') and reviewed == expected,
                      'Trash entry changed. Review restoration again.')
                if reviewed['state'] == 'restore_pending':
                    check(location in (None, reviewed['destination']), 'Repeat the original recovery destination')
                    location = reviewed['destination']
            pair = deleted[key] if key in deleted else pending[key][1]
            d = pair[0]
            contents = entries(slot)
            if 'document' in contents:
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
            check(dict(registry.inventory(db)).get(key) == pair, 'Registry mismatch after restoration')
            # Keep the intent and UUID reservation until the SQL row is durable.
            # A failed final rename can be retried without exposing the document.
            db.commit()
            publish(slot, self.state/f'restored-{key}-{uuid4()}')
        return d
