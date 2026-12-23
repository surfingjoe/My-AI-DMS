"""Authoritative category definitions. The caller holds the library lock."""
import os
import tempfile
import unicodedata
from pathlib import Path

from .storage import Error, check, identity, publish, read, write


class CategoryError(Error):
    """Only fixed user-facing validation messages belong here."""


def normalize(value):
    if not isinstance(value, str) or any(unicodedata.category(c).startswith('C') for c in value):
        raise CategoryError('Enter a category name without control characters.')
    name = ' '.join(unicodedata.normalize('NFKC', value).split())
    if not 1 <= len(name) <= 100 or name.casefold() == 'unclassified':
        raise CategoryError('Use 1 to 100 characters. Unclassified is reserved.')
    return name


def defaults():
    return {
        '39ac9122-e66e-4b4b-8f81-2d8b7cc92c7d': dict(name='Personal', active=True),
        'ad4b8023-e930-4579-8d53-8544fc0df411': dict(name='Institutional', active=True),
    }


def load(folder):
    if not os.path.lexists(folder):
        return defaults()
    check(not folder.is_symlink() and folder.is_dir(), 'Unsafe category catalog')
    data = read(folder/'catalog.json')
    check(set(data) == {'version', 'categories'} and type(data['version']) is int
          and data['version'] == 1 and isinstance(data['categories'], dict), 'Invalid category catalog')
    names = set()
    for key, item in data['categories'].items():
        check(identity(key) == key and isinstance(item, dict) and set(item) == {'name', 'active'}
              and type(item['active']) is bool and normalize(item['name']) == item['name'],
              'Invalid category definition')
        name = item['name'].casefold()
        check(name not in names, 'Duplicate category definition')
        names.add(name)
    return data['categories']


def save(folder, stage, catalog):
    data = dict(version=1, categories=catalog)
    if os.path.lexists(folder):
        check(not folder.is_symlink() and folder.is_dir(), 'Unsafe category catalog')
        write(folder/'catalog.json', data)
    else:
        work = tempfile.mkdtemp(dir=stage)
        write(Path(work)/'catalog.json', data)
        publish(Path(work), folder)


def assign(doc, key, catalog):
    if key is None:
        doc.pop('category_id', None)
    elif not isinstance(key, str) or key not in catalog:
        raise CategoryError('Choose an existing category.')
    elif not catalog[key]['active'] and doc.get('category_id') != key:
        raise CategoryError('This category is inactive. Choose an active category.')
    else:
        doc['category_id'] = key
