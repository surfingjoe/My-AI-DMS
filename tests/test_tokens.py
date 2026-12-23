"""CORE-V07. Use a private disposable root and an in-memory pseudo-terminal."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from dms import DocumentLibrary, Error, tokens


class Credentials(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir='data')
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.lib = DocumentLibrary(self.root)
        self.lib.init()
        self.path = self.root/'.api-auth/tokens.sqlite3'

    def cli(self, *args, terminal=False, denied=False):
        cmd = [sys.executable, '-m', 'dms', '--root', str(self.root), 'token', *args]
        if terminal:
            master, slave = os.openpty()
            try:
                result = subprocess.run(cmd, stdout=slave, stderr=subprocess.PIPE)
                self.assertEqual(result.returncode, 0)
                return json.loads(os.read(master, 4096))
            finally:
                os.close(master)
                os.close(slave)
        result = subprocess.run(cmd, capture_output=True)
        self.assertEqual(bool(result.returncode), denied)
        if denied:
            self.assertFalse(result.stdout)
        else:
            return json.loads(result.stdout)

    def test_CORE_V07_admin(self):
        options = ('issue', '--application', 'Local-RAG', '--profile', 'active-read')
        self.cli(*options, denied=True)
        self.assertFalse(self.path.exists())
        first = self.cli(*options, terminal=True)
        other = self.cli('issue', '--application', 'Other', '--profile', 'inventory', terminal=True)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.path.parent.stat().st_mode & 0o777, 0o700)
        listing = self.cli('list')
        self.assertEqual(len(listing), 2)
        self.assertFalse(any('token' in row or 'verifier' in row for row in listing))
        self.assertEqual(tokens.authenticate(self.root, first['token'])[0], 'Local-RAG')
        self.cli('replace', first['token_id'], denied=True)
        replacement = self.cli('replace', first['token_id'], terminal=True)
        self.assertEqual(replacement['permissions'], first['permissions'])
        self.assertIsNone(tokens.authenticate(self.root, first['token']))
        self.assertTrue(tokens.authenticate(self.root, replacement['token']))
        self.cli('revoke', replacement['token_id'])
        self.cli('replace', replacement['token_id'], denied=True)
        self.assertTrue(self.lib.rebuild_registry()['installed'])
        self.assertIsNone(tokens.authenticate(self.root, replacement['token']))
        self.assertEqual(tokens.authenticate(self.root, other['token'])[1], {'documents:list'})
        for path in self.root.rglob('*'):
            if path.is_file():
                data = path.read_bytes()
                self.assertFalse(any(row['token'].encode() in data for row in (first, other, replacement)))

    def test_CORE_V07_expiry_and_atomicity(self):
        item = tokens.manage(self.root, 'issue', application='A', profile='metadata',
                             expires='2099-01-01T00:00:00Z')
        with patch.object(tokens.secrets, 'token_urlsafe', return_value=item['token']):
            with self.assertRaises(sqlite3.IntegrityError):
                tokens.manage(self.root, 'replace', token_id=item['token_id'])
        self.assertTrue(tokens.authenticate(self.root, item['token']))
        with patch.object(tokens, 'utc', return_value=tokens.datetime.fromisoformat('2100-01-01T00:00:00Z')):
            self.assertIsNone(tokens.authenticate(self.root, item['token']))
        with self.assertRaises(Error):
            tokens.manage(self.root, 'issue', application='B', profile='admin')
        self.path.chmod(0o644)
        with self.assertRaises(Error):
            tokens.authenticate(self.root, item['token'])
