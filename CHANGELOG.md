# Change history

## Unreleased

The loopback Host check rejected requests forwarded with the authorized HTTPS site's hostname. The web interface now accepts one optional `DMS_PUBLIC_ORIGIN` for a separately authenticated reverse proxy. Invalid settings prevent startup. Leaving it unset preserves direct local HTTP access. The listener, form protections, storage, CLI, Python API and dependencies are unchanged.

## v0.1.0 — 2026-12-18

The December 17, 2026 evaluation records describe three stages.

1. Local CLI and Python document management with UUID references, staged revisions, JSON metadata, integrity checks and SQLite recovery.
2. Loopback web evaluation with search, preview and download. Follow-up changes improved conflict explanations, name suggestions, note visibility and navigation.
3. DM-13 added recoverable whole-document deletion, retained identity checks and controlled CLI and Python restoration.

December 18 preparation added consolidated documentation, repository exclusions and a fresh regression record. Application and test behavior are unchanged. Browser Trash management remains deferred.

## [0.2.0] - 2026-12-21

### Added

- HTTPS reverse-proxy compatibility through the configurable
  DMS_PUBLIC_ORIGIN environment variable.

### Security

- Host and Origin validation against the configured public origin.
- Rejection of invalid origin configurations and spoofed forwarding headers.
- Preservation of existing request-token protection and default
  loopback operation.

### Compatibility

- Existing document storage, registry, Python API, CLI and
  document lifecycle operations remain unchanged.
- No additional application dependencies.

### Verification

- HTTPS compatibility regression evaluation: 58 of 58
  automated tests passed.
