# CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA — Implementation tasks

Governing spec: [spec.md](spec.md). Design: [plan.md](plan.md). Rows: [requirements.md](requirements.md).

Each task line reads `- [ ] T001 [P] [US1] <ID>-R012.4 description`. Tasks run producer first; a checked task has landed.

- [ ] T001 [US1] CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001 Ephemeral media policy rollup.
- [ ] T002 [US1] CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.1 Ephemeral download mode: scratch root, content path and sha256 digest, no knowledge-graph ingestion.
- [ ] T003 [US2] CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.2 Completion-triggered deletion: `media_downloader_release_media` tool and the text audit record.
- [ ] T004 [US3] CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.3 Automatic deletion by TTL sweep and bounded-registry eviction.
- [ ] T005 [US4] CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.4 Policy surfacing in the watch skills and the tool descriptions.
