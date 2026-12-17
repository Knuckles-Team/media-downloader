# CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA — Implementation plan

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Summary

This plan states how `media-downloader` delivers the rows of `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA`. The live callers are the MCP tools registered by `register_server_surface` and the `media-downloader` console script. The owner is the `media_downloader` package. The rows add one small module, one tool, and text surfacing in the watch skills. The rows reuse the `scion-sdk` surface, the security helpers and the existing job records. The plan changes no runtime code.

## Technical Context

- **Language/Version**: Python >=3.12
- **Primary Dependencies**: scion-sdk[mcp]>=0.17.1,<0.18; fastmcp; further pins in `pyproject.toml` (scion-sdk[mcp]>=0.17.1,<0.18, pyyaml>=6.0.4, yt-dlp[default]>=2026.11.23, requests>=2.34.2)
- **Storage**: N/A for media; the scratch root is outside every persistent store. The audit file is a text log, not a store. The in-memory registry mirrors `DownloadJobs`.
- **Testing**: pytest; each row names the proving test as `path::name`
- **Target Platform**: Linux container and stdio or streamable HTTP MCP clients
- **Project Type**: connector
- **Performance Goals**: N/A, the vendor service sets the latency; the digest streams in bounded chunks
- **Constraints**: vendor calls go through the SDK governed client; no connector-local transport; every path stays inside the scratch root
- **Scale/Scope**: 5 active row(s) in this spec

## Constitution Check

- Organization constitution 1.5.0, spec-first change: pass. Every behaviour is a row of this spec with a bound or planned test.
- Repository article R-I, connector scope: pass. The policy stays inside this connector's one external system. The registry mirrors the existing bounded in-memory `DownloadJobs`. The audit file is a text log. There is no store, no policy table and no second client.

## Project Structure

- `media_downloader/ephemeral_media.py` (new)
- `media_downloader/mcp_server.py` (existing)
- `media_downloader/media_downloader.py` (existing)
- `media_downloader/connector_contracts.py` (existing)
- `media_downloader/skills/media-watch/SKILL.md` (existing)
- `media_downloader/skills/media-watch/WORKFLOW.md` (existing)
- `media_downloader/skills/media-downloader-video-watch/SKILL.md` (existing)
- `tests/test_ephemeral_media.py` (new)

## Phase 0: Research

No unknowns. Every row names its code and test; the caller chain of each row was read from the code.

## Phase 1: Design

### Architecture

The policy is one module plus one tool. The download tools gain an `ephemeral` argument. The new tool `media_downloader_release_media` deletes a confirmed job. Every deletion appends one JSON Lines audit record. The watch skills and the tool descriptions state the contract.

### Pre-untangled design

- **Owner.** The `media-downloader` connector owns every part; the unit is the `media_downloader` package. No part routes to another repository.
- **Cohesion.** The scratch resolver, the digest helper, the registry and the audit writer change together and live in `media_downloader/ephemeral_media.py`. The skill text and the tool docstrings change for surfacing and stay in their own files.
- **Dependency direction.** `media_downloader/ephemeral_media.py` imports only the standard library and `media_downloader.security`. `media_downloader/mcp_server.py` and `media_downloader/media_downloader.py` import the new module downward. No upward import and no cycle exists.
- **Interface depth.** The public surface is the module-level `EPHEMERAL_MEDIA` registry with `register`, `release` and `sweep`. Its two current call sites are `media_downloader/mcp_server.py` (the tools) and `media_downloader/media_downloader.py` (`_end_job`).
- **Special cases.** Completion, TTL and eviction all flow through one release path. Only the trigger label differs. There is no per-trigger branch beyond that label.
- **State.** The registry is an explicit state machine. An entry is `held` from registration until a `release`, `expire` or `evict` event moves it to the terminal `deleted` state. The audit record is written on every transition. An entry never returns to `held`.
- **Environment.** `MEDIA_DOWNLOADER_EPHEMERAL_ROOT` places the scratch root. `MEDIA_DOWNLOADER_EPHEMERAL_TTL_SECONDS` sets the TTL, starting at 86400. `MEDIA_DOWNLOADER_EPHEMERAL_AUDIT` places the audit file. All three are connector configuration, like the existing `MEDIA_DOWNLOADER_OUTPUT_ROOT`.

### Interfaces and data model

The audit record is one JSON object per line. It holds `job_id`, `source_origin`, `digest`, `size_bytes`, `media_path`, `downloaded_at`, `deleted_at` and `trigger`. The source is the public origin only, via `public_source_url`. The trigger is `completion`, `ttl` or `eviction`.

### Live integration path

The fleet gateway calls `media_downloader_download_media`, `media_downloader_watch_media` and `media_downloader_release_media`. The tool surface builds a client with `get_client` and returns the tool result.

### Secret-bearing data

The audit record keeps credential material out by storing the source origin only. The digest and the size are not secret-bearing. No row returns a newly minted secret.

## Phase 2: Task approach

`tasks.md` holds one task per row, producer first. Rows that depend on none run in parallel. A task is checked when its `Spec:` trailer is on the default branch.

## Complexity Tracking

None. The constitution check passed.

## Build contract

- `pre-commit run --all-files` runs ruff check, ruff format, the shared `connector-standard`, `spec`, `secrets` and `dependency-readiness` gates at the pinned shared revision.
- `uv run pytest tests` runs the proving tests; the shared complexity, duplication and KISS gates apply their org thresholds and this repository sets no local override.
- A change adds no scanner suppression and no duplicate implementation of an SDK helper.

## Production caller chain

- `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.1`: an MCP client reaches `media_downloader_download_media` (`media_downloader/mcp_server.py:61`) or `media_downloader_watch_media` (`media_downloader/mcp_server.py:109`), which build `MediaDownloader` (`media_downloader/media_downloader.py:956`); `_end_job` (`media_downloader/media_downloader.py:989`) registers the entry in `media_downloader/ephemeral_media.py` (planned).
- `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.2`: an MCP client reaches the planned `media_downloader_release_media` tool in `media_downloader/mcp_server.py`; the tool calls `EphemeralMedia.release` in `media_downloader/ephemeral_media.py` (planned); `contained_output_path` (`media_downloader/security.py:165`) bounds the deletion.
- `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.3`: `media_downloader_download_media` (`media_downloader/mcp_server.py:61`), `media_downloader_watch_media` (`media_downloader/mcp_server.py:109`) and the planned `media_downloader_release_media` call `EphemeralMedia.sweep` and `EphemeralMedia.register` in `media_downloader/ephemeral_media.py` (planned).
- `CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.4`: the packaged skills are served through the `connector` object (`media_downloader/__init__.py:98`); the tool descriptions reach the client through `register_server_surface` (`media_downloader/mcp_server.py:57`).

## Cross-repo seams

None. The rows depend only on the published `scion-sdk` package, which the connector imports.
