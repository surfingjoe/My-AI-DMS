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
        if db.execute('PRAGMA user_version').fetchone() != (1,):
            raise sqlite3.DatabaseError('Unknown registry version')
        db.row_factory = sqlite3.Row
        with db:
            yield db
    finally:
        db.close()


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
    db.executemany('INSERT INTO document_associations VALUES(?,?)',
                   [(key[0], a) for a in doc['organizational_associations']])


def inventory(db):
    for row in db.execute('SELECT * FROM documents ORDER BY document_id'):
        d = dict(row)
        key = (d['document_id'],)
        d['organizational_associations'] = [r[0] for r in db.execute(
            'SELECT association FROM document_associations WHERE document_id=? ORDER BY association', key)]
        revs = [dict(r) for r in db.execute(
            'SELECT * FROM revisions WHERE document_id=? ORDER BY revision_sequence', key)]
        d['accepted_revision_ids'] = [r['revision_id'] for r in revs]
        yield key[0], (d, revs)
