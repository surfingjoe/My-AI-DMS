"""Create a fresh synthetic library. Never reuse an existing destination."""
import sys
from pathlib import Path
from dms import DocumentLibrary
from fixtures import files

root = Path(sys.argv[1])
root.mkdir(mode=0o700)
lib = DocumentLibrary(root)
lib.init()
d = lib.register(files[0], 'Project Context', 'Notebooks/My-AI',
                 'Describe the synthetic evaluation project.', ['Project: Test','Notebook: My-AI'])
key = d['document_id']
lib.submit_revision(key, files[1], 'Clarify the project scope.')
lib.submit_revision(key, files[2], 'Expand the context for version 1.1.')
lib.register(files[3], 'Project Requirements', 'Projects/Test',
             'Establish the project requirements.', ['Project: Test'])
lib.register(files[4], 'Reference Document', 'Reference Libraries/Examples',
             'Exercise PDF viewing and downloads.', ['Reference Library: Examples'])
lib.register(files[0], 'Project Context', 'Projects/Test',
             'Compare registrations with the same name.', ['Project: Test'])
print(lib.verify(), lib.list_locations(), lib.get_reference(key))
