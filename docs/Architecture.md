# Architecture

`dms.__main__` maps argparse commands to Python calls and serializes results as JSON. `web.server` runs a threaded HTTP server. Its handler validates forms and dispatches to the same `library.DocumentLibrary`. `web_views` renders HTML with local CSS and a small registration script. Python callers import the library directly. There is no separate database service.

## Files under one root

```text
Knowledge Library/<location>/<registered name>/
    document.json
    0001/revision.json
    0001/original/<submitted filename>
Trash/<document UUID>/
    deletion.json
    document/                 complete retained registration
    restore.json              during restoration
.dms/
    registry.sqlite3
    staging/
    library.lock
    integrity.log
```

Entries appear as needed. Location may have several components. Document JSON contains document_id (UUID4), document_name, purpose, organizational_location, sorted unique organizational_associations, registered_at, ordered accepted_revision_ids and current_revision. Sequence starts at one and folders use at least four digits. The accepted list binds each position to a revision UUID. Neither folder order alone nor a version in the file establishes acceptance.

Revision JSON contains document_id, revision_id, revision_sequence, original_filename, submitted_at, file_size, sha256 and nullable revision_note. New timestamps use UTC ISO format. Renaming and relocation move the whole registration and rewrite document metadata. Prior revision files remain intact.

## Registry and consistency

`registry.py` defines schema version 1 with STRICT tables and foreign keys enabled. Documents are keyed by document_id with a unique location/name pair and indexed purpose. A deferred composite foreign key selects the current revision. Revisions use revision_id as primary key, reference documents and uniquely constrain both (document_id, revision_sequence) and the derived storage_path relative to Knowledge Library. The document_associations join table uses (document_id, association) as primary key and indexes association. Inventory reconstructs accepted IDs in sequence order. Deleted records have no active SQL rows.

`storage.py` handles path checks, unique JSON keys, SHA-256, synchronized writes and renames. Under an exclusive advisory lock, submission checks existing state, copies and hashes into staging, verifies the copy, writes metadata and publishes a directory. A subsequent revision also updates document.json after publishing its folder. SQL replacement commits afterward. Shared reads scan authority and compare registry data. An individual lookup checks the requested pair. Listing compares all verified pairs.

Deletion first publishes a durable record with UUID, name, original location, revision count and deletion time. This reserves the UUID even before the move. After moving and validating the tree, DMS removes active SQL rows. Restore records intent, moves the tree back, updates metadata and SQL, and archives the slot under .dms/restored-* before SQL commit. These filesystem and SQL steps can be interrupted independently. See [recovery](User-Guide.md#recovery).
