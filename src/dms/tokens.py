"""Owner-administered application credentials, independent of the document index."""
import hashlib
import os
import re
import secrets
import sqlite3
import stat
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from uuid import uuid4

from .storage import check

PROFILES = {
    'inventory': ('documents:list',),
    'metadata': ('documents:list', 'documents:read'),
    'active-read': ('documents:list', 'documents:read', 'revisions:read'),
}


def utc():
    return datetime.now(timezone.utc)


def digest(secret):
    return hashlib.sha256(secret.encode('ascii')).digest()


@contextmanager
def database(root, *, write=False, create=False):
    owner = root.stat()
    check(owner.st_uid == os.geteuid() and not owner.st_mode & 0o022, 'Use a protected owner-controlled root')
    folder = root/'.api-auth'
    path = folder/'tokens.sqlite3'
    if create:
        folder.mkdir(mode=0o700, exist_ok=True)
    mode = folder.lstat()
    check(stat.S_ISDIR(mode.st_mode) and mode.st_uid == os.geteuid() and not mode.st_mode & 0o077,
          'Unsafe application credential directory')
    if create:
        try:
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        except FileExistsError:
            pass
    mode = path.lstat()
    check(stat.S_ISREG(mode.st_mode) and mode.st_uid == os.geteuid() and mode.st_nlink == 1
          and not mode.st_mode & 0o077, 'Unsafe application credential file')
    uri = path.as_uri() + ('?mode=rw' if write else '?mode=ro')
    with closing(sqlite3.connect(uri, uri=True)) as db, db:
        db.execute('PRAGMA trusted_schema=OFF')
        db.row_factory = sqlite3.Row
        if write:
            db.execute('BEGIN IMMEDIATE')
        if create:
            db.execute("""CREATE TABLE IF NOT EXISTS credentials(
                token_id TEXT PRIMARY KEY, application TEXT NOT NULL, permissions TEXT NOT NULL,
                verifier BLOB UNIQUE NOT NULL, created_at TEXT NOT NULL,
                expires_at TEXT, revoked_at TEXT) STRICT""")
        yield db


def authenticate(root, secret):
    if not re.fullmatch(r'[A-Za-z0-9_-]{43}', secret):
        return None
    verifier = digest(secret)
    with database(root) as db:
        for row in db.execute('SELECT * FROM credentials WHERE revoked_at IS NULL'):
            if secrets.compare_digest(row['verifier'], verifier):
                if row['expires_at'] and datetime.fromisoformat(row['expires_at']) <= utc():
                    return None
                return row['application'], frozenset(row['permissions'].split())
    return None


def manage(root, action, *, application=None, profile=None, token_id=None, expires=None):
    check(action in ('issue', 'replace', 'revoke', 'list'), 'Unknown token operation')
    with database(root, write=action != 'list', create=action == 'issue') as db:
        if action == 'list':
            rows = db.execute("""SELECT token_id, application, permissions, created_at,
                                 expires_at, revoked_at FROM credentials ORDER BY created_at""")
            return [dict(row, permissions=row['permissions'].split()) for row in rows]
        now = utc()
        if action == 'issue':
            check(re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}', application or ''),
                  'Invalid application name')
            check(profile in PROFILES, 'Unknown permission profile')
            permissions = ' '.join(PROFILES[profile])
        else:
            row = db.execute('SELECT * FROM credentials WHERE token_id=? AND revoked_at IS NULL',
                             (token_id,)).fetchone()
            check(row is not None, 'Token ID unknown or already revoked')
            db.execute('UPDATE credentials SET revoked_at=? WHERE token_id=?', (now.isoformat(), token_id))
            if action == 'revoke':
                return dict(token_id=token_id, revoked_at=now.isoformat())
            application, permissions = row['application'], row['permissions']
            if expires is None:
                expires = row['expires_at']
        if expires is not None:
            deadline = datetime.fromisoformat(expires)
            check(deadline.utcoffset() is not None and deadline > now, 'Specify a future timestamp with offset')
            expires = deadline.astimezone(timezone.utc).isoformat()
        secret = secrets.token_urlsafe(32)
        key = str(uuid4())
        db.execute('INSERT INTO credentials VALUES(?,?,?,?,?,?,NULL)',
                   (key, application, permissions, digest(secret), now.isoformat(), expires))
        return dict(token_id=key, application=application, permissions=permissions.split(),
                    expires_at=expires, token=secret)


def add_commands(subs):
    commands = subs.add_parser('token').add_subparsers(dest='action', required=True)
    issue = commands.add_parser('issue')
    issue.add_argument('--application', required=True)
    issue.add_argument('--profile', choices=PROFILES, required=True)
    issue.add_argument('--expires')
    commands.add_parser('list')
    commands.add_parser('revoke').add_argument('token_id')
    replace = commands.add_parser('replace')
    replace.add_argument('token_id')
    replace.add_argument('--expires')
