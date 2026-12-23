# Scope and limitations

* Intended for modest, local, single-operator evaluation. Reads may scan and hash the full active library. Unrelated damage can block changes. Listing requires agreement with verified records even when individual healthy lookups succeed. No capacity threshold or large deployment has been established.
* Process interruption tests cover selected boundaries. Power loss, storage failure, network filesystems, hostile concurrent modification and complete disaster recovery remain unverified. No scheduled verification, automatic staging cleanup, backup service or one-step rollback exists.
* Whole-document deletion retains history indefinitely unless storage is changed externally. There is no individual revision deletion, permanent purge or retention scheduler. Trash inspection verifies the active and retained trees. A failed integrity check can block restoration of other documents. Pending deletions require local review. Reconciliation and reconstruction require CLI or Python.
* No multi-user authorization, audit attribution, full-text content indexing, AI inference, KMS or My-AI integration. Browser bookmarks depend on server address and library. UUIDs identify documents within the selected library.
* [Verification](Verification-Summary.md) records interactive acceptance and outstanding checks. A passing HTTP client test does not establish browser rendering, accessibility, usability or operational approval.
* The v1 API is read-only and returns one full inventory. Each protected read
  checks the token store and verifies the library, including retained material.
  An unrelated integrity problem can block classification. The server buffers
  responses, including complete originals. The [fixture timings](Verification-Summary.md#fixture-performance)
  cover one modest collection. Production capacity remains unverified. Consumers must recognize transport failures
  independently of DMS errors. No snapshot spans multiple HTTP requests.
* The application trusts the dedicated loopback proxy and host boundary.
  Production network policy, TLS trust and actual consumer connectivity require
  independent verification. No token revocation can recall bytes already sent.
* Registry pagination is client-side. The server still verifies the library
  and sends the complete filtered HTML table. Page size limits rendered
  rows, not acquisition cost. Client preferences reset on reload. Without
  JavaScript the HTML fallback is unpaginated. Cross-browser and assistive
  technology testing remain open.
