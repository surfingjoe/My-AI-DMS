# DMS programmatic HTTPS API v1

Consumer contract for the v0.3.0 development build. The contract version is
`v1`, independent of DMS release numbers. Use only these endpoints. No HTML,
shared storage, database access, browser login, or AI runtime is required.

## Connection and permissions

Obtain an approved HTTPS origin, the issuing CA and an application-specific
opaque token from the DMS administrator. The expected site is
`https://my-ai.test:8675`. Confirm the actual origin, DNS or local host mapping,
network access and CA trust **from the consuming runtime**. Verify both the
certificate chain and the hostname on every request. Do not follow redirects,
disable verification, substitute an IP address for a DNS certificate, or
fall back to HTTP. Use a private runtime secret store. Never log request
headers, put credentials in a URL, embed them in source, or send them to
another origin. Send exactly one header on each request.

```http
Authorization: Bearer <application-token>
```

The credential identifies one application. DMS checks its current grants,
revocation and optional expiry for every request. Browser Basic credentials,
cookies and form tokens do not grant API access. API credentials cannot
access human UI actions. There is no refresh endpoint. Contact the
administrator to replace credentials.

| GET path relative to the origin | Required permission | 200 response |
|---|---|---|
| `/api/v1/documents` | `documents:list` | Complete active inventory |
| `/api/v1/documents/{document_id}` | `documents:read` | One document and full history |
| `/api/v1/documents/{document_id}/revisions/{sequence}/content` | `revisions:read` | Verified original bytes |

Paths are case-sensitive. Use no trailing slash, request body, query string,
pagination or filters. Supply a lowercase hyphenated UUID without a URN
prefix. Sequence is an unsigned decimal spelling of a positive integer
from 1 to 9223372036854775807, without leading zeros. No current alias,
range retrieval, search, Trash inspection, writes, administration or lifecycle
operations are provided. Send GET and expect exactly HTTP 200 for success.
Responses have `Cache-Control: no-store`. Use UTF-8 JSON for metadata and
application errors. Unknown additional JSON fields may be ignored. Reject
missing required fields, incorrect types and unknown contract versions.

## Inventory and consistency

A successful inventory is an object with `api_version` equal to `"v1"`,
`complete` equal to the Boolean `true`, `document_count` a nonnegative integer,
and `documents` an array of that many distinct summaries in UUID order.
The only successful empty result has count 0 and an empty array.
An illustrative one-document response follows.

```json
{
  "api_version": "v1",
  "complete": true,
  "document_count": 1,
  "documents": [
    {
      "document_id": "018c29d2-5d42-4a1c-81f4-ff4206d76301",
      "document_name": "Project Context",
      "purpose": "Project scope",
      "organizational_location": "Projects/Architecture",
      "organizational_associations": ["My-AI", "Research, notes"],
      "category_id": "39ac9122-e66e-4b4b-8f81-2d8b7cc92c7d",
      "category": "Personal",
      "registered_at": "2026-12-21T12:00:00+00:00",
      "current_revision": 2,
      "current_revision_id": "a84c8d04-6aab-497a-8795-ea6256a30367",
      "file_size": 43,
      "sha256": "5464d6c508fad87069eff4f6da5cd29fa7b5666d91b8b339fc2c321fc16de443"
    }
  ]
}
```

DMS validates authoritative records, originals, revision mappings, category
definitions, lifecycle reservations and the derived registry under one
shared lock. UI filters and page sizes cannot truncate this snapshot.
Deleted, deletion-pending and restoration-pending records are excluded.
Unverifiable inventory fails, including a registry mismatch or incomplete
scan. The snapshot is valid at read time. Separate calls can observe different
states. There is no cross-request snapshot handle or change feed.

**Consumer acceptance rule.** Read the complete response, validate transport,
status, media type, version, schema, completeness, count and unique identities
before replacing a previous inventory. On timeout, truncation, unexpected
HTML, parse failure, non-200 or any validation failure, keep the last good
inventory and mark acquisition unsuccessful. Never infer deletion from a
failure. Absence even from a valid snapshot means inactive at that instant.
Check the UUID directly for lifecycle status if needed. A restored document
will reappear under the same UUID. A rename or category change may occur
without changing revision identity. Refresh metadata independently of bytes.

### Required summary fields

| Field | Type and interpretation |
|---|---|
| document_id | Permanent document UUID string. Survives rename, relocation, reclassification, deletion and restoration. |
| document_name, purpose | Strings. Preserve empty strings. Names can change or be reused. |
| organizational_location | Logical slash-separated location string. Never use it to locate a file. |
| organizational_associations | Array of strings, possibly empty. Each entry is a complete value even when it contains punctuation. |
| category_id, category | Stable category UUID string and current display name string, or both JSON null for an unclassified registration, including legacy records. Renames change the label. Inactive assignments remain readable. No rights are implied. |
| registered_at | Original registration timestamp string in timezone-aware ISO 8601, possibly with fractional seconds. Preserve the offset and precision. |
| current_revision | Positive integer sequence identifying the current registered revision. |
| current_revision_id | UUID string of that revision. This is independent of any version printed in a document or filename. |
| file_size, sha256 | Current original's nonnegative integer size in bytes and 64 lowercase hexadecimal SHA-256 characters. |

## Detail and exact content

Detail contains `api_version`, every summary field and a nonempty `revisions`
array ordered by ascending sequence. Each element contains the following
required fields, as illustrated here.

```json
{
  "api_version": "v1",
  "document_id": "018c29d2-5d42-4a1c-81f4-ff4206d76301",
  "document_name": "Project Context",
  "purpose": "Project scope",
  "organizational_location": "Projects/Architecture",
  "organizational_associations": ["My-AI", "Research, notes"],
  "category_id": "39ac9122-e66e-4b4b-8f81-2d8b7cc92c7d",
  "category": "Personal",
  "registered_at": "2026-12-21T12:00:00+00:00",
  "current_revision": 2,
  "current_revision_id": "a84c8d04-6aab-497a-8795-ea6256a30367",
  "file_size": 43,
  "sha256": "5464d6c508fad87069eff4f6da5cd29fa7b5666d91b8b339fc2c321fc16de443",
  "revisions": [
    {
      "document_id": "018c29d2-5d42-4a1c-81f4-ff4206d76301",
      "revision_id": "75267224-0312-467f-87ac-58f16bf6aa45",
      "revision_sequence": 1,
      "original_filename": "Draft.txt",
      "submitted_at": "2026-12-21T12:00:01+00:00",
      "revision_note": null,
      "file_size": 3,
      "sha256": "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    },
    {
      "document_id": "018c29d2-5d42-4a1c-81f4-ff4206d76301",
      "revision_id": "a84c8d04-6aab-497a-8795-ea6256a30367",
      "revision_sequence": 2,
      "original_filename": "Project Context.md",
      "submitted_at": "2026-12-22T12:00:00+00:00",
      "revision_note": "Scope clarified.",
      "file_size": 43,
      "sha256": "5464d6c508fad87069eff4f6da5cd29fa7b5666d91b8b339fc2c321fc16de443"
    }
  ]
}
```

Each `document_id` matches the parent. Each `revision_id` is a permanent
revision UUID string. `revision_sequence` is an integer starting at one,
contiguous within that document. `submitted_at` has the same timestamp type
as registration. `original_filename` is the submitted filename string.
Treat it as untrusted display metadata. `revision_note` is a string or null.
Null, an empty string and a populated note are distinct. The revision's
`file_size` and `sha256` describe its own original bytes. Match current by
both sequence and UUID, then check its size and digest against the summary.

To acquire a revision observed earlier, retain document UUID, revision UUID,
sequence, size and digest together. Request the numbered content route,
even if a newer revision has since arrived. DMS checks lifecycle, selects
the exact revision and verifies bytes while holding one lock. It never
substitutes another revision. Success returns the full unchanged binary
body with these headers (illustrative revision 2).

```http
Content-Type: application/octet-stream
Content-Length: 43
Content-Disposition: attachment; filename*=UTF-8''Project%20Context.md
X-DMS-Revision-ID: a84c8d04-6aab-497a-8795-ea6256a30367
X-DMS-SHA256: 5464d6c508fad87069eff4f6da5cd29fa7b5666d91b8b339fc2c321fc16de443
```

Check the returned revision UUID and digest against the selected record.
Count bytes and independently calculate SHA-256 over the original binary
body before accepting it. Do not decode text or normalize line endings first.
A failed check invalidates that acquisition. If detail and inventory disagree,
either restart acquisition or locate the exact prior revision in history.

## Errors and lifecycle

DMS application errors have a stable `error.code` and a human-readable
`error.message` string. Branch on code, never message text.

```json
{"api_version":"v1","error":{"code":"inventory_incomplete","message":"Cannot establish complete inventory."}}
```

| HTTP | Code | Consumer interpretation |
|---|---|---|
| 400 | invalid_request | Unsupported query, request body or transfer encoding. |
| 400 | invalid_document_id, invalid_revision_sequence | Correct the path parameter. |
| 401 | authentication_required | Missing Authorization. Challenge is Bearer. |
| 401 | invalid_token | Malformed, duplicate, unknown, expired, revoked or replaced credential. |
| 403 | insufficient_permission | Valid application lacks this grant. |
| 403 | invalid_host | Host does not match the configured origin. |
| 404 | endpoint_not_found | Unknown path or version. |
| 404 | document_not_found | No matching verified registration or reservation. No deletion inference. |
| 404 | revision_not_found | Sequence is absent from the active document. |
| 405 | method_not_allowed | Only GET is allowed. HEAD has no response body. |
| 409 | document_deletion_pending, document_restore_pending | Incomplete operation. Retain identity and check later. |
| 410 | document_deleted | Confirmed recoverable deletion at read time. Recheck on later synchronization. |
| 500 | integrity_failure | Inconsistent authority, missing or corrupt original, or registry disagreement. Preserve prior state and report for review. |
| 500 | internal_error | Unexpected failure. Reject the result. |
| 503 | inventory_incomplete | No usable snapshot. Keep prior state. |
| 503 | service_unavailable | Storage, credential service or HTTPS origin unavailable. Check configuration and retry later. |

Authentication precedes data access. A failed check elsewhere in the library
can prevent a trustworthy classification for a particular UUID. Treat TLS,
HTTP parsing and intermediary failures separately. Apache can return its own
non-JSON errors. Never interpret a generic 404 or 410 page as a lifecycle
decision. A verified DMS `document_deleted` response is specific to the
requested UUID and does not authorize permanent deletion.

## Authenticated examples

The operator supplies `DMS_ORIGIN` (HTTPS, no trailing slash), `DMS_CA_FILE`
(a trusted PEM CA bundle), `DMS_TOKEN_FILE` (a private consumer-side secret
containing only the token) and, for curl, `DMS_DOCUMENT_ID` and
`DMS_SEQUENCE` from a successful read. Use a protected working directory.
Keep tracing off. These examples do not send a UI password.

### Bash and curl

This demonstrates request construction. Validate responses as specified
above before importing anything. The header travels through standard input.

```bash
set -eu
set +x
umask 077
fetch_dms() {
    printf 'Authorization: Bearer %s\n' "$(< "$DMS_TOKEN_FILE")" |
        curl --disable --proto '=https' --cacert "$DMS_CA_FILE" --fail --silent --show-error \
             --max-time 60 --header @- "$DMS_ORIGIN/api/v1/documents$1"
}
fetch_dms ''
fetch_dms "/$DMS_DOCUMENT_ID"
fetch_dms "/$DMS_DOCUMENT_ID/revisions/$DMS_SEQUENCE/content" > revision.bin
wc -c < revision.bin
sha256sum revision.bin
```

### Python 3 standard library

This example reads a snapshot and verifies the revision it observed for
the first document. It keeps bytes in memory, follows no redirects and
does not update a persistent inventory. Apply the schema checks above to
every item before committing a full synchronization.

```python
import hashlib
import http.client
import json
import os
import ssl
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

origin = urlsplit(os.environ["DMS_ORIGIN"])
if (origin.scheme != "https" or not origin.hostname or origin.username is not None
        or origin.path or origin.query or origin.fragment):
    raise ValueError("Expected a trusted HTTPS origin")
context = ssl.create_default_context(cafile=os.environ["DMS_CA_FILE"])
token = Path(os.environ["DMS_TOKEN_FILE"]).read_text("ascii").strip()

def get(suffix="", binary=False):
    conn = http.client.HTTPSConnection(origin.hostname, origin.port or 443,
                                      context=context, timeout=60)
    try:
        conn.request("GET", "/api/v1/documents" + suffix,
                     headers={"Authorization": "Bearer " + token})
        res = conn.getresponse()
        if res.status != 200:
            raise RuntimeError(f"DMS request failed ({res.status})")
        expected = "application/octet-stream" if binary else "application/json"
        if res.headers.get_content_type() != expected:
            raise ValueError("Unexpected response type")
        body = res.read()
        if len(body) != int(res.headers["Content-Length"]):
            raise ValueError("Incomplete response")
        if binary:
            return body, res.headers
        obj = json.loads(body.decode("utf-8"))
        if obj["api_version"] != "v1":
            raise ValueError("Unknown contract")
        return obj
    finally:
        conn.close()

snapshot = get()
docs = snapshot["documents"]
if (snapshot["complete"] is not True or type(snapshot["document_count"]) is not int
        or not isinstance(docs, list) or len(docs) != snapshot["document_count"]
        or len({d["document_id"] for d in docs}) != len(docs)
        or any(str(UUID(d["document_id"])) != d["document_id"] for d in docs)):
    raise ValueError("Invalid inventory")
if docs:
    item = docs[0]
    key, n = item["document_id"], item["current_revision"]
    detail = get("/" + key)
    if detail["document_id"] != key or type(n) is not int or n < 1:
        raise ValueError("Unexpected identity")
    rev = detail["revisions"][n - 1]
    if (rev["document_id"] != key or rev["revision_sequence"] != n
            or rev["revision_id"] != item["current_revision_id"]
            or rev["sha256"] != item["sha256"] or rev["file_size"] != item["file_size"]):
        raise ValueError("Revision mismatch")
    data, headers = get(f"/{key}/revisions/{n}/content", binary=True)
    if (headers["X-DMS-Revision-ID"] != rev["revision_id"]
            or headers["X-DMS-SHA256"] != rev["sha256"]
            or len(data) != rev["file_size"]
            or hashlib.sha256(data).hexdigest() != rev["sha256"]):
        raise ValueError("Integrity failure")
    print("Verified", key, rev["revision_id"], len(data))
```

For administrator procedures, see [credential management](Security.md#application-credentials)
and [Apache routing](Installation.md#apache-routing-for-v1).
