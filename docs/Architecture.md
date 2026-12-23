# Architecture

`dms.__main__` maps argparse commands to Python calls and serializes results as JSON. `web.server` runs a threaded HTTP server. Its handler validates forms and dispatches to the same `library.DocumentLibrary`. `web_views` renders HTML with local CSS, a registration script and optional registry enhancement. Python callers import the library directly. There is no separate database service.

## Files under one root

```text
Knowledge Library/<location>/<registered name>/
    document.json
    0001/revision.json
    0001/original/<submitted filename>
Categories/catalog.json       category definitions
Trash/<document UUID>/
    deletion.json
    document/                 complete retained registration
    restore.json              during restoration
.dms/
    registry.sqlite3
    staging/
    library.lock
    integrity.log
.api-auth/tokens.sqlite3      application credential verifiers, when provisioned
```

Entries appear as needed. Location may have several components. Document JSON contains document_id (UUID4), document_name, purpose, organizational_location, sorted unique organizational_associations, registered_at, ordered accepted_revision_ids, current_revision and optional category_id. Sequence starts at one and folders use at least four digits. The accepted list binds each position to a revision UUID. Neither folder order alone nor a version in the file establishes acceptance.

Revision JSON contains document_id, revision_id, revision_sequence, original_filename, submitted_at, file_size, sha256 and nullable revision_note. New timestamps use UTC ISO format. Renaming and relocation move the whole registration and rewrite document metadata. Prior revision files remain intact.

## Registry and consistency

`registry.py` supports versions 1 and 2 with STRICT tables and foreign keys enabled. Documents are keyed by document_id with a unique location/name pair and indexed purpose. A deferred composite foreign key selects the current revision. Revisions use revision_id as primary key, reference documents and uniquely constrain both (document_id, revision_sequence) and the derived storage_path relative to Knowledge Library. The document_associations join table uses (document_id, association) as primary key and indexes association. Inventory reconstructs accepted IDs in sequence order. Deleted records have no active SQL rows.

`storage.py` handles path checks, unique JSON keys, SHA-256, synchronized writes and renames. Under an exclusive advisory lock, submission checks existing state, copies and hashes into staging, verifies the copy, writes metadata and publishes a directory. A subsequent revision also updates document.json after publishing its folder. SQL replacement commits afterward. Shared reads scan authority and compare registry data. An individual lookup checks the requested pair. Listing compares all verified pairs.

Deletion first publishes a durable record with UUID, name, original location, revision count and deletion time. This reserves the UUID even before the move. After moving and validating the tree, DMS removes active SQL rows. Restore records intent, moves the tree back, verifies metadata and originals, commits the checked SQL rows and then archives the slot under .dms/restored-*. These filesystem and SQL steps can be interrupted independently. See [recovery](User-Guide.md#recovery).

## WP-02 category storage

The authoritative catalog is Categories/catalog.json under the library root,
alongside Knowledge Library and Trash. Its versioned JSON holds stable UUIDs,
display names and active flags. Registration JSON has an optional category_id.
Absence means unclassified. No ownership or classification is inferred.
Names use Unicode NFKC, collapsed whitespace and case-folded comparison across
active and inactive names. Reject control/format characters, empty names,
names longer than 100 characters and the reserved Unclassified label.
Rename and deactivate retain the UUID. Removal requires explicit confirmation
and a complete locked inspection with no active, retained or pending reference.

SQLite v2 adds derived categories and document_categories tables. Legacy v1
reads use the two fixed initial definitions without rewriting registrations.
First category assignment or catalog change materializes the catalog and upgrades the derived index
under the exclusive library lock. Rebuild uses the same catalog. Backup must
include the complete library root, including Categories, Trash and .dms.

## WP-03 recovery boundary

The Trash view uses the existing identity scan, category catalog and SQL
comparison under a shared lock. A damaged slot remains visible by UUID.
If verification fails, the view disables restoration. Pending deletions
require local review. Verified restore intents can resume at the recorded
destination. A new restore can use a free alternate location.

The handler checks the signed review and passes the reviewed entry to the
core. The exclusive lock covers a fresh comparison, destination checks,
publication, original verification, SQL commit and final slot archival.
An existing slot reserves the UUID even when the tree and committed SQL
row are already on the active side. Normal listing, strict inventory and
direct retrieval exclude the document until that slot leaves Trash.
A retry after SQL commit verifies the same tree and finishes archival.

## WP-01 application interface

The loopback handler reserves the lowercase /api namespace and passes it to
api.py before browser routing. It rejects Bearer credentials on human pages.
The proxy terminates TLS and authenticates the UI. DMS verifies application
credentials independently for each API call. tokens.py owns the separate
owner-only credential database. Registry initialization, recovery and
reconstruction never import or modify credential records.

strict_inventory(with_categories=True) returns verified active pairs and
category definitions from one shared lock. read_active uses the same strict
snapshot and classifies reserved UUIDs before lookup. A numbered read uses
the same byte verification helper as retrieve. Metadata and any selected
bytes are captured before releasing the lock. The API projects explicit
public fields and constructs the complete response before sending headers.
Consumers must still check for incomplete transfer. See the [v1 contract](Programmatic-API.md).

## WP-04 registry presentation

The active and Trash views render escaped HTML tables under the human UI
authorization boundary. The existing active search and exact category,
location and association filters run before pagination. A local adapter
reads text and server-generated links from the fallback table and supplies
the complete matching set to Tabulator. It uses DOM text nodes for metadata,
including the responsive detail fields. No browser API token, registry
JSON endpoint or external service is involved. The adapter hides the fallback
only after the table is built. The server allows only named local asset paths.
The API, lifecycle operations, authoritative data and SQLite schema are unchanged.
See [Tabulator](Tabulator.md) for dependency and verification details.
