"""Local POSIX storage primitives. Callers hold the library lock."""
import hashlib
import json
import os
import tempfile
from pathlib import Path
from uuid import UUID


class Error(Exception):
    pass


def check(condition, message):
    if not condition:
        raise Error(str(message))


def component(s):
    check(isinstance(s, str) and s.strip() and s not in ('.', '..')
          and '/' not in s and '\0' not in s, f'Unsafe component {s!r}')
    return s


def location(s):
    for part in s.split('/'):
        component(part)
    return s


def identity(s):
    s = s.removeprefix('urn:uuid:')
    check(str(UUID(s)) == s, 'Invalid UUID')
    return s


def sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def publish(source, target):
    check(not os.path.lexists(target), f'Destination occupied {target}')
    source.rename(target)
    sync(target.parent)
    sync(source.parent)


def write(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write((json.dumps(data, ensure_ascii=False, indent=2)+'\n').encode())
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)
    sync(path.parent)


def read(path):
    def unique(pairs):
        obj = dict(pairs)
        check(len(obj) == len(pairs), 'Duplicate JSON key')
        return obj
    check(not path.is_symlink() and path.is_file(), f'Invalid metadata {path}')
    obj = json.loads(path.read_text('utf8'), object_pairs_hook=unique)
    check(type(obj) is dict, path)
    return obj


def copy_source(source, dest):
    digest = hashlib.sha256()
    size = 0
    with source.open('rb') as inp, dest.open('xb') as out:
        while block := inp.read(65536):
            digest.update(block)
            size += out.write(block)
        out.flush()
        os.fsync(out.fileno())
    sync(dest.parent)
    return size, digest.hexdigest()


def verify(path, revision):
    check(not path.is_symlink() and path.is_file(), f'Missing or unsafe original {path}')
    data = path.read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    check(len(data) == revision['file_size'] and actual == revision['sha256'],
          f"Integrity failure {path} expected {revision['sha256']} observed {actual}")
    return data
