---
name: media-downloader-video-watch
skill_type: skill
description: >-
  Download a video with captions, extract scene-change key frames and build or list
  video-derived skills. Do NOT use for tasks outside the media-downloader connector.
license: MIT
tags: [media-downloader, mcp]
metadata:
  author: Knuckles-Team
  version: '1.0.0'
---

# Video watching and watch skills

Use the typed tools of the `media-downloader` connector: one tool per upstream API operation, named `<operation>`. Each tool takes typed parameters; there is no `action` or `params_json` routing.

## Steps

1. List the existing watch skills with `media_downloader_list_watch_skills`, and verify the video is not already covered.
2. Watch the video with `media_downloader_watch_media` using `video_url`, `max_frames` and `scene_threshold`, and verify the response lists captions and frames.
3. Read the frames and transcript the `media_downloader_watch_media` bundle points to, and verify each frame filename carries its timestamp.
4. Write the skill with `media_downloader_build_watch_skill` using `name`, `description`, `body` and `mode`, and verify the skill appears in a new `media_downloader_list_watch_skills` call.

## Failure recovery

| Failure | Cause | Recovery |
|---|---|---|
| The response reports frames as unavailable | `ffmpeg` or `ffprobe` is missing from `PATH` | Install both on the server host and call `media_downloader_watch_media` again |
| No captions are returned | The video has no captions in the requested languages | Set `subtitle_languages` to the available codes or transcribe with `transcribe_audio` |
| `media_downloader_build_watch_skill` refuses to overwrite | The skill exists and `mode` does not allow replacing | Use `mode` append to extend it or choose a new `name` |

## Where the data lives

- **media-channel-videos** (`MEDIA_DOWNLOADER_OUTPUT_ROOT`): holds MediaOccurrence; read with `media_downloader_get_channel_videos`.
- **media-watch-skills** (`MEDIA_DOWNLOADER_SKILLS_DIR`): holds MediaArtifact; read with `media_downloader_list_watch_skills`.

## Workflows (tool-use contracts)

Each workflow is a tool-use contract in the connector ontology. Run the steps in order; read before you write.

### `media-downloader-manage-watch-skill`

1. `media_downloader_list_watch_skills` (`skills_root`) - List watch skills.
2. `media_downloader_build_watch_skill` (`body`, `description`, `manifest_path`, `mode`, `name`, `skills_root`, `tags`) - Run build watch skill.

### `media-downloader-manage-watch`

1. `media_downloader_watch_media` (`download_directory`, `ephemeral`, `max_frames`, `scene_threshold`, `subtitle_languages`, `video_url`) - Watch a video.
2. `media_downloader_release_media` (`job_id`) - Release the ephemeral bundle once the skill is written.

## Guardrails

- Read before you write: list what exists (channel videos, watch skills) before downloading.
- Download only content the operator is entitled to fetch; stay inside the configured output root.
- Never print cookies, tokens or private source URLs.
- Report a tool refusal or HTTP error as it is; never retry past a refusal or invent a result.
- Media is delete-after-analysis: watch with `ephemeral=true` so the bundle lands under the scratch root with ingestion off, and once the skill is written release the bundle with `media_downloader_release_media` (its `job_id` rides in the manifest). The bundle never survives the analysis; unconfirmed media expires by TTL and an overflow releases the oldest entry first, each deletion audited.
