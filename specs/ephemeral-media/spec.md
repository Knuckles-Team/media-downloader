# CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA — Ephemeral media downloads

Owner: media-downloader. Cross-repo IDs: none.

## Purpose and user stories

An agent harness downloads media only to produce a text artifact such as a transcript, metadata or analysis. The media itself must not survive the analysis. The connector therefore serves an ephemeral-media policy: scratch downloads with a reported content path and digest, a completion-triggered deletion with a text audit record, and a contract the watch skills and tool descriptions state.

## Why a new spec

Searched `specs/` with `git grep` for download, delete, cleanup, ephemeral, TTL, watch, retain, scratch, digest, hash, audit, purge, remove and expire. No existing row owns a download destination, a deletion, a TTL, or a watch cleanup contract:

- `CONN-MEDIA-DOWNLOADER` (specs/connector) owns channel video listing only, rows `R001` and `R001.1`.
- `CONN-MEDIA-DOWNLOADER-COMPETENCY-OPERATIONS` owns the `media_downloader_list_downloads` read only, row `R001`.
- `CONN-MEDIA-DOWNLOADER-CONNECTOR-CONTENT` owns packaged content serving only, row `R001`.

The `media-watch` and `media-downloader-video-watch` skills describe the watch procedure, but no spec row owns the media lifecycle around it. Today the bundle stays on disk and nothing deletes it. No spec owns this capability, so this spec owns it.

## Delivery mapping

Component: media-downloader connector
Part: conn.media.media-downloader — media-downloader

Code: ../../media_downloader/ephemeral_media.py ../../media_downloader/mcp_server.py ../../tests/test_ephemeral_media.py

## User Scenarios & Testing

### User Story 1 - Ephemeral download for analysis (Priority: P1)

The fleet operator and the engine rely on this behaviour of `media-downloader`: an agent downloads media for analysis into a scratch root and receives the content path, the digest and the job id. The media never enters long-lived storage in this mode. It is proven independently of the other stories.

**Acceptance Scenarios**:

1. **Given** the `media-downloader` connector built from the default branch, **When** `tests/test_ephemeral_media.py::test_ephemeral_download_reports_the_digest_and_scratch_path` runs, **Then** the download lands under the scratch root, the response carries the content path, the sha256 digest and the job id, and no knowledge-graph asset is returned.

### User Story 2 - Deletion once the text artifact is held (Priority: P1)

The fleet operator and the engine rely on this behaviour of `media-downloader`: the consumer confirms it holds the transcript, calls the completion signal, and the media is deleted with a text audit record. It is proven independently of the other stories.

**Acceptance Scenarios**:

1. **Given** the `media-downloader` connector built from the default branch, **When** `tests/test_ephemeral_media.py::test_release_media_deletes_the_file_and_writes_the_audit_record` runs, **Then** the media file is gone and the audit record names the job, the source origin, the digest, the size, both timestamps and the trigger.

### User Story 3 - Unconfirmed media expires (Priority: P1)

The fleet operator and the engine rely on this behaviour of `media-downloader`: media the consumer never confirmed is deleted when its TTL passes, and an overflow releases the oldest entry first. It is proven independently of the other stories.

**Acceptance Scenarios**:

1. **Given** the `media-downloader` connector built from the default branch, **When** `tests/test_ephemeral_media.py::test_sweep_deletes_expired_entries_and_audits_them` runs, **Then** an expired entry is deleted with a `ttl` audit record and an overflow evicts the oldest entry with an `eviction` record.

### User Story 4 - The contract is visible (Priority: P2)

The fleet operator and the engine rely on this behaviour of `media-downloader`: the watch skills and the tool descriptions state the delete-after-analysis contract, so a harness relies on it instead of improvising cleanup. It is proven independently of the other stories.

**Acceptance Scenarios**:

1. **Given** the `media-downloader` connector built from the default branch, **When** `tests/test_ephemeral_media.py::test_skills_and_tool_descriptions_state_the_ephemeral_contract` runs, **Then** both watch skills and the three tool descriptions state the ephemeral contract.

### Edge Cases

- The vendor service is unreachable or rejects the credential: the connector returns the SDK typed error and never a partial result.
- An argument outside the documented inputs is refused with the SDK typed refusal and causes no effect on the vendor service.
- A release for a job the registry does not hold is refused with NOT_FOUND and deletes nothing.
- A path that escapes the scratch root is refused by the contained-path check and is never deleted.
- The audit record never holds credential material: the source is stored as the public origin only.
- A sweep that meets an already-deleted file treats it as deleted and still writes the audit record.

## Requirements

- **FR-001**: Ephemeral download mode. Rows: `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.1`.
- **FR-002**: Completion-triggered deletion. Rows: `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.2`.
- **FR-003**: Automatic deletion by TTL and eviction. Rows: `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.3`.
- **FR-004**: Policy surfacing. Rows: `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.4`.

## Success Criteria

- **SC-001**: The ephemeral download response carries the scratch path, the sha256 digest and the job id, with no knowledge-graph asset. Rows: `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.1`.
- **SC-002**: A confirmed release deletes the media and appends exactly one audit record. Rows: `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.2`.
- **SC-003**: An expired or evicted entry is deleted and audited without a caller. Rows: `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.3`.
- **SC-004**: Both watch skills and the three tool descriptions state the delete-after-analysis contract. Rows: `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.4`.

## Assumptions

- The `media-downloader` package keeps the entry point and module layout named in the rows.
- The shared SDK supplies the transport, authentication, retry and certification helpers the rows reuse.
- A consumer that produces a text artifact confirms it by calling the completion signal.
- The scratch root sits outside every persistent store; the audit record is the only text the policy keeps.
- Durable archiving stays a separate intent, served by the existing non-ephemeral tools.

## Traceability

| Label | Rows | Design section | Test ID | Evidence |
|---|---|---|---|---|
| FR-001 | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.1` | plan.md Production caller chain | T-002, T-003 | tests/test_ephemeral_media.py::test_ephemeral_download_reports_the_digest_and_scratch_path |
| FR-002 | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.2` | plan.md Production caller chain | T-004 | tests/test_ephemeral_media.py::test_release_media_deletes_the_file_and_writes_the_audit_record |
| FR-003 | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.3` | plan.md Production caller chain | T-005 | tests/test_ephemeral_media.py::test_sweep_deletes_expired_entries_and_audits_them |
| FR-004 | `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.4` | plan.md Production caller chain | T-006 | tests/test_ephemeral_media.py::test_skills_and_tool_descriptions_state_the_ephemeral_contract |

## Cross-connector use cases

The downloaded media classes join with the classes other fleet connectors serve through the shared identities below. Each competency question joins this connector's classes with the classes served by at least two other fleet connectors.

### CQ-1 Which downloaded artifacts are also held by a media library or a file store?

- Join keys: the SHA-256 of the file content
- OWL: MediaArtifact mediaDigest xsd:string; MediaArtifact is a subclass of core:Artifact
- SHACL: every media artifact names its content digest exactly once
- UQL: SELECT ?a ?d WHERE { ?a a core:Artifact ; md:mediaDigest ?d }

The join properties the ontology declares for this question:

- `:renditionOf` joins `:MediaRendition` onto `:MediaArtifact`.

### CQ-2 Which renditions derive from one downloaded artifact?

- Join keys: the content digest of the source artifact
- OWL: MediaRendition renditionOf MediaArtifact
- SHACL: every rendition names exactly one source artifact
- UQL: SELECT ?r ?a WHERE { ?r md:renditionOf ?a }

The join properties the ontology declares for this question:

- `:renditionOf` joins `:MediaRendition` onto `:MediaArtifact`.

### CQ-3 Which source occurrences produced the same artifact?

- Join keys: the content digest shared by every occurrence
- OWL: MediaOccurrence is a subclass of core:Event; MediaArtifact is a subclass of core:Artifact
- SHACL: every occurrence names its media type
- UQL: SELECT ?o ?a WHERE { ?o a md:MediaOccurrence ; md:mediaDigest ?a }

The join properties the ontology declares for this question:

- `:mediaDigest` carries the content digest of `:MediaArtifact` and `:MediaOccurrence`.
