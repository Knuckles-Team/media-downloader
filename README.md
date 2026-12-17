# Media Downloader

[Pages](https://knuckles-team.github.io/media-downloader/) | [Canopy](https://knuckles-team.github.io/architecture/#repo=media-downloader) | [Organization](https://knuckles-team.github.io/)

[![PyPI](https://img.shields.io/pypi/v/media-downloader)](https://pypi.org/project/media-downloader/) [![License](https://img.shields.io/pypi/l/media-downloader)](LICENSE) [![CI](https://github.com/Knuckles-Team/media-downloader/actions/workflows/connector.yml/badge.svg)](https://github.com/Knuckles-Team/media-downloader/actions/workflows/connector.yml)

Download video or audio from public sites, watch a video through its captions and key frames, and keep what you learn from it as a reusable skill.

## What you can ask

- Download the audio of this talk as an MP3 and tell me where it was saved.
- Watch this tutorial video and write down the steps it shows as a skill.
- List the videos on this channel and show me which downloads have finished.

## Use it through Arbora

```bash
arbora plugin install --harness <harness>
```

`<harness>` is one of `claude-code`, `opencode`, `codex`, `grok`. Then ask your harness to find the tools: `find(intent="Media Downloader tools")`. Arbora serves this connector as the fleet server `media-downloader`.

If `find` does not list the tools, the connector is not enabled in your Arbora yet. Ask the operator of your Arbora to enable `media-downloader`, or start it yourself as below.

Without Arbora, install the package and start the server yourself:

```bash
pip install media-downloader
media-downloader --transport stdio
```

## Example

Returns the downloads this server has run, each with its job id, status and output path; nothing is downloaded.

```python
act(
    op="fleet.call",
    params={
        "server": "media-downloader",
        "tool": "media_downloader_list_downloads",
        "arguments": {},
    },
)
```

## Tools by purpose

7 tools; 3 only read and change nothing. The last column names every tool that changes or removes data.

| Purpose | What you can do | Tools that change or remove data |
|---|---|---|
| Download | Download one video or its audio to a directory, or into a scratch area that is deleted after analysis. | `media_downloader_download_media` |
| Channel and download history | List the video links on a channel and the downloads this server has run. | none |
| Watch a video | Fetch a video with its captions and scene-change key frames so what was said and shown can be read together. | `media_downloader_watch_media` |
| Video-built skills | List the skills built from videos and write a new one, or add another video's findings to an existing one. | `media_downloader_build_watch_skill` |
| Release scratch media | Delete one ephemeral download or watch bundle once its text result is kept, with an audit record. | `media_downloader_release_media` |

## Settings

| Setting | Required | What it does |
|---|---|---|
| `MEDIA_DOWNLOADER_OUTPUT_ROOT` | no | The folder downloads are saved under; it falls back to the workspace path, then your Downloads folder. |
| `WORKSPACE_PATH` | no | The workspace folder used as the output root when no output root is set. |
| `MEDIA_DOWNLOADER_SKILLS_DIR` | no | The folder video-built skills are written to. |
| `MEDIA_DOWNLOADER_ALLOW_PRIVATE_HOSTS` | no | Comma-separated private host names the server may fetch from; all private hosts are refused otherwise. |
| `MEDIA_DOWNLOADER_MAX_WORKERS` | no | How many downloads run at once, up to 4. |

Transport, port, TLS profile and telemetry settings that every connector shares come from the SDK (`SCION_*` and `MCP_*`; see the scion-sdk documentation). Secrets are never written to logs.

## Development

```bash
scripts/bootstrap.sh
uv run pytest
```

Architecture and the full environment-variable reference are in [`docs/`](docs/).

## License

MIT. See [LICENSE](LICENSE).
