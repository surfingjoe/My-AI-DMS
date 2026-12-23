"""Start isolated registries and run the optional Playwright browser suite."""
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from pathlib import Path
import os
import subprocess
import tempfile
import threading
from unittest.mock import patch

from dms import DocumentLibrary
from dms.web import server
from fixtures import files


def populate(lib):
    categories = list(lib.list_categories()) + [None, lib.create_category('Project research')]
    locations = ['Projects/Architecture', 'Notebooks/Design', 'Reference/Technical guides']
    subjects = ['Design review', 'Engineering notes', 'Field guide', 'Implementation plan',
                'Library register', 'Migration handbook', 'Operations review', 'Project brief',
                'Quality report', 'Release notes', 'Storage design', 'Verification record']
    purposes = ['Decision history and supporting evidence', 'Reference material for the project team',
                'Review milestones and open questions', 'Working notes for the next release']
    for i in range(115):
        name = f'{subjects[i % len(subjects)]} {i:03}'
        location = locations[i % 3]
        purpose = purposes[i % 4]
        if i == 0:
            name = 'Architecture and integration requirements for the personal knowledge library'
            location = 'Projects/Knowledge Library/Architecture/DocumentManagementAndRetrievalInterfaces'
            purpose = 'Preserve document identity and revision history across independent applications.'
        elif i == 1:
            name = 'Backup and recovery procedures'
        elif i == 2:
            name = 'Category management'
            purpose = 'Organize external references and personal research.'
        elif i == 3:
            name = 'Data stewardship'
        elif i == 102:
            purpose = 'Literal <img src=x onerror=alert(1)> & notes'
        if i >= 103:
            name = 'Archived '+name.lower()
        stamp = datetime(2026, 12, 20, 14, 15, tzinfo=timezone.utc) - timedelta(days=i)
        with patch('dms.library.now', return_value=stamp.isoformat()):
            doc = lib.register(files[0], name, location, purpose,
                               ['My-AI', 'Planning' if i % 2 == 0 else 'Team'],
                               'Initial review', category_id=categories[i % 4])
            if i in (0, 1, 3, 103):
                for n in range({0: 2, 1: 1, 3: 9, 103: 1}[i]):
                    lib.submit_revision(doc['document_id'], files[1], f'Review {n+2}')
        if i >= 103:
            with patch('dms.library.now', return_value=(stamp+timedelta(days=100)).isoformat()):
                lib.delete_document(doc['document_id'], confirm=True)


def start(stack, root):
    lib = DocumentLibrary(root)
    lib.init()
    http = server(root, 0)
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    stack.callback(http.server_close)
    stack.callback(thread.join)
    stack.callback(http.shutdown)
    return lib, http.origin


if __name__ == '__main__':
    os.environ.pop('DMS_PUBLIC_ORIGIN', None)
    with tempfile.TemporaryDirectory(dir='data') as tmp, ExitStack() as stack:
        lib, origin = start(stack, Path(tmp)/'registry')
        _, empty = start(stack, Path(tmp)/'empty')
        populate(lib)
        print('Ready with 103 active and 12 retained fixtures', flush=True)
        subprocess.run(['node', Path(__file__).with_suffix('.cjs'), origin, empty], check=True)
