import sqlite3
from contextlib import contextmanager

SCHEMA = """
PRAGMA user_version=1;
CREATE TABLE documents(
 document_id TEXT PRIMARY KEY NOT NULL, document_name TEXT NOT NULL,
 purpose TEXT NOT NULL, organizational_location TEXT NOT NULL,
 registered_at TEXT NOT NULL, current_revision INTEGER NOT NULL CHECK(current_revision>0),
 UNIQUE(organizational_location,document_name),
 FOREIGN KEY(document_id,current_revision) REFERENCES revisions(document_id,revision_sequence)
 DEFERRABLE INITIALLY DEFERRED) STRICT;
CREATE TABLE revisions(
 revision_id TEXT PRIMARY KEY NOT NULL, document_id TEXT NOT NULL REFERENCES documents,
 revision_sequence INTEGER NOT NULL CHECK(revision_sequence>0), original_filename TEXT NOT NULL,
 submitted_at TEXT NOT NULL, file_size INTEGER NOT NULL CHECK(file_size>=0),
 sha256 TEXT NOT NULL CHECK(length(sha256)=64), revision_note TEXT,
 storage_path TEXT UNIQUE NOT NULL, UNIQUE(document_id,revision_sequence)) STRICT;
CREATE TABLE document_associations(
 document_id TEXT REFERENCES documents, association TEXT, PRIMARY KEY(document_id,association)) STRICT;
CREATE INDEX associations ON document_associations(association);
CREATE INDEX purposes ON documents(purpose);
"""


@contextmanager
def connect(path, create=False):
    db = sqlite3.connect(path.as_uri() + ('?mode=rwc' if create else '?mode=rw'), uri=True)
    try:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA synchronous=FULL')
        if create:
            db.executescript(SCHEMA)
        if db.execute('PRAGMA user_version').fetchone() not in ((1,), (2,)):
            raise sqlite3.DatabaseError('Unknown registry version')
        db.row_factory = sqlite3.Row
        with db:
            yield db
    finally:
        db.close()


def indexed(db):
    return db.execute('PRAGMA user_version').fetchone()[0] == 2


def catalog(db):
    if not indexed(db):
        return None
    return {key: dict(name=name, active=bool(active))
            for key, name, active in db.execute('SELECT category_id,name,active FROM categories')}


def sync_catalog(db, definitions):
    if not db.in_transaction:
        db.execute('BEGIN IMMEDIATE')
    if not indexed(db):
        db.execute("""CREATE TABLE categories(
            category_id TEXT PRIMARY KEY NOT NULL, name TEXT NOT NULL,
            active INTEGER NOT NULL CHECK(active IN (0,1))) STRICT""")
        db.execute("""CREATE TABLE document_categories(
            document_id TEXT PRIMARY KEY NOT NULL REFERENCES documents ON DELETE CASCADE,
            category_id TEXT NOT NULL REFERENCES categories) STRICT""")
        db.execute('PRAGMA user_version=2')
    for key in catalog(db).keys() - definitions.keys():
        db.execute('DELETE FROM categories WHERE category_id=?', (key,))
    db.executemany("""INSERT INTO categories VALUES(?,?,?)
        ON CONFLICT(category_id) DO UPDATE SET name=excluded.name, active=excluded.active""",
        [(key, item['name'], item['active']) for key, item in definitions.items()])


def remove(db, document_id):
    key = (document_id,)
    for table in ('document_associations', 'revisions', 'documents'):
        db.execute(f'DELETE FROM {table} WHERE document_id=?', key)


def put(db, doc, revs):
    key = (doc['document_id'],)
    remove(db, key[0])
    db.execute("""INSERT INTO documents VALUES(:document_id,:document_name,:purpose,
               :organizational_location,:registered_at,:current_revision)""", doc)
    db.executemany("""INSERT INTO revisions VALUES(:revision_id,:document_id,:revision_sequence,
                   :original_filename,:submitted_at,:file_size,:sha256,:revision_note,:storage_path)""", revs)
    if 'category_id' in doc:
        db.execute('INSERT INTO document_categories VALUES(?,?)', (key[0], doc['category_id']))
    db.executemany('INSERT INTO document_associations VALUES(?,?)',
                   [(key[0], a) for a in doc['organizational_associations']])


def inventory(db):
    assignments = dict(db.execute('SELECT document_id,category_id FROM document_categories')) if indexed(db) else {}
    for row in db.execute('SELECT * FROM documents ORDER BY document_id'):
        d = dict(row)
        key = (d['document_id'],)
        if key[0] in assignments:
            d['category_id'] = assignments[key[0]]
        d['organizational_associations'] = [r[0] for r in db.execute(
            'SELECT association FROM document_associations WHERE document_id=? ORDER BY association', key)]
        revs = [dict(r) for r in db.execute(
            'SELECT * FROM revisions WHERE document_id=? ORDER BY revision_sequence', key)]
        d['accepted_revision_ids'] = [r['revision_id'] for r in revs]
        yield key[0], (d, revs)
