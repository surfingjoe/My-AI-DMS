# DMS interfaces

For independent application clients use the [self-contained HTTPS API v1 contract](Programmatic-API.md).
It specifies the three GET endpoints, credentials, permissions, examples, errors and integrity checks.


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
| register(source, name, location, purpose, associations=(), note=None, *, category_id=None) | Registration dictionary |
| submit_revision(key, source, note=None) | Updated registration |
| list_documents(location=None, association=None, purpose=None) | Filtered list of registrations |
| strict_inventory(with_categories=False) | UUID-ordered document/current-revision pairs. With categories enabled, returns the pairs and catalog from one snapshot. Raises InventoryIncomplete on incomplete reads. |
| read_active(key, sequence=None) | State and, for active documents, registration, revisions, category definition and optional verified bytes in a single locked read |
| list_locations() | Organizational locations |
| get_document(key), list_revisions(key) | Registration or ordered revision list respectively |
| document_history(key) | Pair of registration and revision list |
| get_reference(key) | Dictionary with label and reference |
| retrieve(key, sequence=None, output=None) | Current or numbered bytes, or resolved export path string when output supplied |
| update_metadata(key, *, name=None, purpose=None, location=None, associations=None, category_id=…) | Omit category_id to preserve the assignment. Pass an active category UUID to assign or None to clear. Other fields retain their previous None semantics. |
| list_categories() | Mapping of category UUID to name and active flag |
| create_category(name), rename_category(key, name) | Stable category UUID |
| set_category_active(key, active) | Set a Boolean flag and return the UUID |
| remove_category(key, confirm=True) | Remove only an unreferenced definition and return its UUID |
| relocate(key, location) | Updated registration |
| delete_document(key, *, confirm=False, expected=None) | Requires True, optionally compares prior registration snapshot, returns deletion record |
| trash_inventory() | Shared-lock report with entries keyed by document UUID and a blocked flag. Entries distinguish deleted, deletion_pending, restore_pending and integrity_error. Only verified entries include history. |
| restore_document(key, *, confirm=False, location=None, expected=None) | Requires explicit confirmation. A supplied reviewed entry is checked under the write lock. Returns the restored registration. |
| verify() | verified active count and issues |
| reconcile(repair=False) | verified, issues, differences, repaired, pending_deletions and staging |
| rebuild_registry(allow_incomplete=False) | verified, issues, candidate, installed and optional previous path |

Pass local file paths as sources and integer sequences starting at 1. DeletedDocument subclasses Error and also covers pending deletion. Validation may raise Error, while UUID parsing, filesystem and SQLite failures can propagate other exceptions. Inspect reports and state before retrying mutations. The CLI prints JSON for successful calls and signals errors, reported issues or unrepaired differences with nonzero status.

## Browser interface

The web server reads `DMS_PUBLIC_ORIGIN` once at startup. Restart to change it. The HTTP listener always binds `127.0.0.1` on the backend port selected by `--port`. The following examples show the only accepted header values for each configuration.

| Setting | Host | POST Origin |
|---|---|---|
| Unset, backend port 8765 | `127.0.0.1:8765` | `http://127.0.0.1:8765` |
| `https://docs.example:9443` | `docs.example:9443` | `https://docs.example:9443` |
| `https://docs.example` or `https://docs.example:443` | `docs.example` | `https://docs.example` |

Supply one `https://hostname[:port]` with a lowercase ASCII DNS name. Labels use letters, digits and internal hyphens, up to 63 characters each and 253 total including dots. IP literals, decimal or hexadecimal numeric final labels, trailing dots and raw Unicode are unsupported. Use a decimal port from 1 through 65535 without leading zeros. Explicit 443 is removed. Empty settings, whitespace, controls, credentials, paths (even a trailing slash), queries, fragments, wildcards and lists fail before binding.

Serve the site at the root. Forward the original Host and Origin unchanged. DMS requires exactly one matching Host and, for browser POST, exactly one matching Origin and a valid form token. Header values must match the canonical forms above. Configuring HTTPS replaces the local HTTP origin. Links, form targets and redirects remain relative to the browser origin.

HTTP serves browser pages and form submissions under /, /register, /categories, /trash, /verify and /documents/<UUID> including current and revisions/<sequence>/download. Browser routes are separate from the versioned application API. There is no event feed or My-AI adapter.

The HTML Trash registry links to `/trash/<UUID>`. The review form submits
only by POST to `/trash/<UUID>/restore`. It uses the existing human-interface
authorization boundary. It offers no download of retained originals, purge
action or machine endpoint. A successful submission redirects to the active
document under its original UUID. If a request is interrupted, refresh Trash
and check the active registration before retrying.

The Home and Trash registries use [locally bundled Tabulator](Tabulator.md).
The browser submits the existing Home filters as query parameters and uses
the resulting HTML for local sorting and paging. No paging, filtering or
credential changes apply to the [application API](Programmatic-API.md).
