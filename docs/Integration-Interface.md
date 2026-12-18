# Existing Python interface

Use the [checkout environment](Installation.md). The following read example assumes an initialized library and an active UUID or urn:uuid key.

```python
from dms import DocumentLibrary, DeletedDocument, Error

def read_current(root, key):
    library = DocumentLibrary(root)
    try:
        return library.retrieve(key)
    except DeletedDocument:
        return None
```

Each operation takes its own lock. Separate calls can observe different states. Use document_history for one consistent metadata and history read. Returned dictionaries use the [stored fields](Architecture.md), with storage_path added to revision rows. Treat paths as derived information. Use references and retrieve for access.

| DocumentLibrary method | Result |
|---|---|
| init() | Initializes empty library, returns None |
| register(source, name, location, purpose, associations=(), note=None) | Registration dictionary |
| submit_revision(key, source, note=None) | Updated registration |
| list_documents(location=None, association=None, purpose=None) | Filtered list of registrations |
| list_locations() | Organizational locations |
| get_document(key), list_revisions(key) | Registration or ordered revision list respectively |
| document_history(key) | Pair of registration and revision list |
| get_reference(key) | Dictionary with label and reference |
| retrieve(key, sequence=None, output=None) | Current or numbered bytes, or resolved export path string when output supplied |
| update_metadata(key, *, name=None, purpose=None, location=None, associations=None) | Updated registration, None leaves a field unchanged |
| relocate(key, location) | Updated registration |
| delete_document(key, *, confirm=False, expected=None) | Requires True, optionally compares prior registration snapshot, returns deletion record |
| restore_document(key, *, confirm=False, location=None) | Requires True, returns restored registration |
| verify() | verified active count and issues |
| reconcile(repair=False) | verified, issues, differences, repaired, pending_deletions and staging |
| rebuild_registry(allow_incomplete=False) | verified, issues, candidate, installed and optional previous path |

Pass local file paths as sources and integer sequences starting at 1. DeletedDocument subclasses Error and also covers pending deletion. Validation may raise Error, while UUID parsing, filesystem and SQLite failures can propagate other exceptions. Inspect reports and state before retrying mutations. The CLI prints JSON for successful calls and signals errors, reported issues or unrepaired differences with nonzero status.

HTTP serves browser pages and form submissions under /, /register, /verify and /documents/<UUID> including current and revisions/<sequence>/download. No supported REST contract, authentication exchange, event feed or My-AI adapter exists.
