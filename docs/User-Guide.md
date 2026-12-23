# Working with documents

After [installation](Installation.md), use the same shell and empty evaluation root. Define a shell helper and capture the registration UUID from the JSON response.

```sh
dms_local() { .venv/bin/python -m dms --root "$root" "$@"; }
registration=$(dms_local register 'tests/fixtures/0/Project Context.md' Context Projects/Test Planning --associations Test --note Initial)
key=$(printf '%s' "$registration" | .venv/bin/python -c 'import json,sys; print(json.load(sys.stdin)["document_id"])')
dms_local list --location Projects/Test --association Test --purpose Planning
dms_local show "$key"
dms_local reference "$key"
dms_local revise "$key" 'tests/fixtures/1/Project Context.md' --note 'Updated context'
dms_local history "$key"
exports=$(mktemp -d)
dms_local retrieve "$key" "$exports/first.md" --sequence 1
dms_local retrieve "$key" "$exports/current.md"
dms_local rename "$key" Overview
dms_local update "$key" 'Project overview'
dms_local associate "$key" Test Planning
dms_local relocate "$key" Projects/Archive
```

Save the UUID or urn:uuid reference. Filters are optional exact matches. A name must be free at its location. Use slash-separated relative locations without empty, dot or parent components. Avoid document.json as a name or location component. Associations are labels. The command replaces the set and omitting labels clears it. Notes belong to the submitted revision. Metadata edits create no revision. Export requires a new path outside the root.

## Browser

Filter the registry by name or purpose text, location, association and category. Register with a file, name, purpose and location. Enter associations one per line. Open a registration to bookmark its UUID page, edit, relocate, submit with a note or inspect history. Current follows the current sequence. Select a specific revision for a stable submission. Text and Markdown display as escaped text, apparent PDFs open inline where supported and other formats download. Use Download for exact bytes. Verify checks files independently of SQLite.

### Registry controls

Home shows the matching count against the active collection. Choose 10, 25,
50 or 100 rows per page. The default is 25. First, Prev, Next and Last move
through pages. Wide windows also show page numbers. Filter searches the
entire active collection. Clear removes the filters. A new page load, including
submitting filters, resets the page size, sort and column widths.

Select a heading to sort all matches and select it again to reverse order.
Document sorts by name. Purpose appears below the link. Revision is the
current registered sequence. Registered shows the recorded calendar date.
Drag a heading divider to resize. Keyboard users can focus a heading,
press Enter or Space to sort, and use Shift with Left or Right to resize.
Follow the document link to view full details and history.

On narrow screens, choose **Filters** to reveal the search controls.
Additional fields appear below each document. The sort list includes fields
that no longer have visible headings. Trash uses the same page and sort
controls, with deletion time, status, identity and revision count.
Without JavaScript the full matching HTML table and links remain available.

## Categories

Choose **Manage Categories** to create, rename, deactivate or reactivate a
category. Personal and Institutional are the initial choices. Use **Unclassified**
to leave a document without a category. Classification is independent of location,
associations and usage rights. Select a category during registration or under
**Edit registration**. Changing it creates no content revision.

An inactive category remains visible on existing documents and in the registry
filter. You can keep or clear it on an existing registration. To remove an unused
category, check the confirmation box and choose **Remove**. If any active, pending
or recoverably deleted document still references it, deactivate it instead.

In the CLI, copy a category UUID from the output of `dms_local categories`.
Use `--category-id "$category_id"` with register, or edit an existing document
with the following commands.

```sh
dms_local classify "$key" "$category_id"
dms_local unclassify "$key"
```

### Compatibility and recovery

Follow the [upgrade procedure](Installation.md#upgrade-from-v020) and preserve a consistent backup of the entire library root.
Legacy registrations remain unclassified until assigned. New libraries start
with a catalog. On a v0.2.0 library, the first category assignment or catalog
change creates `Categories/catalog.json` and upgrades the derived registry to
version 2. Older software cannot use this registry or classified registrations.
Rollback requires the matching complete pre-upgrade backup.

Keep the Categories directory with the document and Trash trees. If catalog
publication succeeds but the SQLite commit is interrupted, preserve the state,
inspect the authoritative catalog, run verification and rebuild the derived
index from intact authority. If definitions are lost or damaged, recover them
from backup. Rebuilding cannot reconstruct missing definitions from UUIDs.

## Delete and restore

Run `dms_local delete "$key"` to preview and exit nonzero with no change. Check the name, location, count and UUID. After approval use `dms_local delete "$key" --confirm`. In the UI review the confirmation and cancel or confirm. All revisions leave active use together. Old browser document links return 410 while the slot exists. Reusing the name creates a different UUID.

### Restore from the browser

1. Open **Trash** and select a document. Check its UUID, original location,
   deletion timestamp, category, associations and revision notes. The history
   includes each original filename, submission time, size, UUID and SHA-256.
2. For a **Recoverable** entry, leave the alternate location blank to restore
   the original registration. If the destination is occupied, choose a free
   relative location such as `Projects/Recovered`. Only the location changes.
3. Check the confirmation box and choose **Restore document**. The original
   document page opens on success. Check the history and registry entry.

If a request fails, check both Trash and Home before retrying. **Restoration
pending** allows a fresh review and **Resume restoration** at the recorded
destination only. **Deletion pending** requires local review. An **Integrity
problem** or a blocked registry disables restoration. Preserve the library,
run Integrity, and follow the recovery procedure below. Never move folders
manually to clear a warning.

### Local recovery

For authorized recovery stop other operations, back up the entire root and inspect Trash/<UUID>/deletion.json, verify and reconcile. Run `dms_local restore "$key" --confirm`. If occupied, choose a free location using `--location Projects/Recovered`. Never overwrite a replacement. Check show, history, saved reference, exported hashes, verify and reconcile afterward.

## Recovery

1. Preserve a full copy before intervention. Run `dms_local verify` for active and retained integrity, then `dms_local reconcile` for SQL differences, pending deletions and staging. Review .dms/integrity.log. Leave locks, ambiguous folders and SQLite journals intact.
2. With sound authority and reviewed differences, `dms_local reconcile --repair` updates SQL, including removing stale rows after a completed Trash move. This leaves retained content deleted. For an intent with the original still active, inspect the intact registration before authorizing restore to cancel deletion. For interrupted restore repeat the recorded destination. A committed SQL row with a matching restore intent remains hidden until the slot is archived. Resume the reviewed restore to finish. For older interrupted operations with an archived slot and missing SQL row, review reconciliation first.
3. For missing or unusable SQL, `dms_local rebuild` creates a candidate, checks SQLite integrity, foreign keys and inventory, and normally installs only a clean result. Sidecars block replacement. Preserve previous-* backups. With issues the default leaves a separate candidate. Only after explicit review, `rebuild --allow-incomplete` permits verified records alone. Check installed even on nonzero exit. Never use this to bypass deletion conflicts.
4. If authority is damaged, stop and investigate against a known-good independent backup. Reconstruction cannot recreate lost bytes, adopt stray revisions or infer missing Trash records.
