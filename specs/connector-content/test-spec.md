# CONN-MEDIA-DOWNLOADER-CONNECTOR-CONTENT — Test specification

Governing spec: [spec.md](spec.md).

| Test ID | Requirement | Proving test | Expected observation |
|---|---|---|---|
| T-001 | `CONN-MEDIA-DOWNLOADER-CONNECTOR-CONTENT-R001` | `tests/test_default_content_surfaces.py::test_default_content_surfaces` | `resources/list` includes `skill://` and `ontology://`; `prompts/list` includes each packaged prompt. |
| T-002 | `CONN-MEDIA-DOWNLOADER-CONNECTOR-CONTENT-R003` | `tests/test_repo_video_source.py::test_the_video_source_shape_is_valid` |
| T-003 | `CONN-MEDIA-DOWNLOADER-CONNECTOR-CONTENT-R003` | `tests/test_repo_video_source.py::test_the_video_source_stays_inside_the_sentence_ceiling` |
| T-004 | `CONN-MEDIA-DOWNLOADER-CONNECTOR-CONTENT-R003` | `tests/test_repo_video_source.py::test_the_video_source_names_its_grounding` |
| T-005 | `CONN-MEDIA-DOWNLOADER-CONNECTOR-CONTENT-R003` | `tests/test_repo_video_source.py::test_the_video_source_holds_no_private_content` |
| T-006 | `CONN-MEDIA-DOWNLOADER-CONNECTOR-CONTENT-R004` | `tests/test_repo_video_source.py::test_the_scene_content_digest_matches_the_sources` |
| T-007 | `CONN-MEDIA-DOWNLOADER-CONNECTOR-CONTENT-R004` | `tests/test_repo_video_source.py::test_the_readme_links_the_video_by_release_asset_url` |

## Negative and boundary cases

Each proving test above includes the refusal or error case that its row names. A vendor outage or an unauthorised call must return the SDK typed error.

## Quality and release proof

Run `uv run pytest tests` and `pre-commit run --all-files` from the repository root. A planned test is added by the code change that lands the row.

## Row test entries

- `CONN-MEDIA-DOWNLOADER-CONNECTOR-CONTENT-R003`: `tests/test_repo_video_source.py::test_the_video_source_shape_is_valid` (with the ceiling, grounding and privacy tests beside it): the committed source validates against its shape, stays inside the sentence ceiling, names the document each sentence echoes, and holds no private content.
- `CONN-MEDIA-DOWNLOADER-CONNECTOR-CONTENT-R004`: `tests/test_repo_video_source.py::test_the_scene_content_digest_matches_the_sources` (with the release-asset embed test beside it): the recorded scene content digest matches the committed scene sources, and the README links the video by release asset URL.

- `CONN-MEDIA-DOWNLOADER-CONNECTOR-CONTENT-R002`: `tests/test_surface_aggregator.py::test_the_served_surface_is_byte_identical` (planned): the served surface reads byte-identical through the declaration module alone and through the aggregator's reachable modules.

## Failure modes

| Row | Invalid input | Missing dependency | Concurrency or race | Partial failure | Retry and idempotency | Timeout or limit | Authz boundary | Upgrade, migration, rollback |
|---|---|---|---|---|---|---|---|---|
| `CONN-MEDIA-DOWNLOADER-CONNECTOR-CONTENT-R002` | `CONN-MEDIA-DOWNLOADER-CONNECTOR-CONTENT-R002` (a malformed aggregator re-export refuses at the reader, naming the module and the line). | `CONN-MEDIA-DOWNLOADER-CONNECTOR-CONTENT-R002` (the reader follows the aggregator's in-package imports; without the reachable modules it reads nothing rather than a partial surface). | n/a: the audit reads the package offline and holds no shared state. | n/a: the audit reads every reachable module in one run and reports all gaps at once. | n/a: the read is deterministic over the package content. | n/a: the read sets no limit and walks the package only. | n/a: the audit reads the package and holds no credentials. | n/a: the re-export is a module shape inside the package; a rollback restores the single-module declaration file. |
| `CONN-MEDIA-DOWNLOADER-CONNECTOR-CONTENT-R003` | `CONN-MEDIA-DOWNLOADER-CONNECTOR-CONTENT-R003` (an empty sentence or a broken palette color refuses, named by the bound test) | n/a: the bound test reads no external service | n/a: one test process reads the files | n/a: validation refuses before any upload | n/a: the suite reruns identically | n/a: the suite bounds the run | n/a: the test reads the checkout only | n/a: no state persists between releases |
| `CONN-MEDIA-DOWNLOADER-CONNECTOR-CONTENT-R004` | `CONN-MEDIA-DOWNLOADER-CONNECTOR-CONTENT-R004` (a stale digest refuses before any upload) | n/a: the README holds a plain release URL | n/a: one release cuts per version | n/a: a missing asset fails the release procedure | n/a: cutting the release is idempotent | n/a: the release procedure bounds the run | n/a: only the owner cuts a release | n/a: a removed release fails the embed check |
