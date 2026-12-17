"""What Media Downloader provides to the core (SCION-CONNECTOR-CONTROL-R075.9).

Declared in typed code; the served ``connector://resources`` is derived from it.
The ``PROFILE`` block is what the README and the connector page are rendered from.
"""

from __future__ import annotations

from scion_sdk.manifest.connector_declaration import (
    ConnectorDeclaration,
)
from scion_sdk.manifest.connector_profile import (
    ConnectorProfile,
    ProfileExample,
    ProfilePurpose,
    ProfileSetting,
)

PROFILE = ConnectorProfile(
    sentence=(
        "Download video or audio from public sites, watch a video through its captions "
        "and key frames, and keep what you learn from it as a reusable skill."
    ),
    asks=(
        "Download the audio of this talk as an MP3 and tell me where it was saved.",
        "Watch this tutorial video and write down the steps it shows as a skill.",
        "List the videos on this channel and show me which downloads have finished.",
    ),
    example=ProfileExample(
        tool="media_downloader_list_downloads",
        arguments={},
        text="Returns the downloads this server has run, each with its job id, status and output path; nothing is downloaded.",
    ),
    purposes=(
        ProfilePurpose(
            purpose="Download",
            can_do="Download one video or its audio to a directory, or into a scratch area that is deleted after analysis.",
            tools=("media_downloader_download_media",),
        ),
        ProfilePurpose(
            purpose="Channel and download history",
            can_do="List the video links on a channel and the downloads this server has run.",
            tools=(
                "media_downloader_get_channel_videos",
                "media_downloader_list_downloads",
            ),
        ),
        ProfilePurpose(
            purpose="Watch a video",
            can_do="Fetch a video with its captions and scene-change key frames so what was said and shown can be read together.",
            tools=("media_downloader_watch_media",),
        ),
        ProfilePurpose(
            purpose="Video-built skills",
            can_do="List the skills built from videos and write a new one, or add another video's findings to an existing one.",
            tools=(
                "media_downloader_list_watch_skills",
                "media_downloader_build_watch_skill",
            ),
        ),
        ProfilePurpose(
            purpose="Release scratch media",
            can_do="Delete one ephemeral download or watch bundle once its text result is kept, with an audit record.",
            tools=("media_downloader_release_media",),
        ),
    ),
    settings=(
        ProfileSetting(
            name="MEDIA_DOWNLOADER_OUTPUT_ROOT",
            required=False,
            meaning="The folder downloads are saved under; it falls back to the workspace path, then your Downloads folder.",
            example="/data/media",
        ),
        ProfileSetting(
            name="WORKSPACE_PATH",
            required=False,
            meaning="The workspace folder used as the output root when no output root is set.",
            example="/workspace",
        ),
        ProfileSetting(
            name="MEDIA_DOWNLOADER_SKILLS_DIR",
            required=False,
            meaning="The folder video-built skills are written to.",
            example="/data/skills",
        ),
        ProfileSetting(
            name="MEDIA_DOWNLOADER_ALLOW_PRIVATE_HOSTS",
            required=False,
            meaning="Comma-separated private host names the server may fetch from; all private hosts are refused otherwise.",
            example="media.example.com",
        ),
        ProfileSetting(
            name="MEDIA_DOWNLOADER_MAX_WORKERS",
            required=False,
            meaning="How many downloads run at once, up to 4.",
            example="4",
        ),
    ),
)

DECLARATION = ConnectorDeclaration.provides_nothing(
    title="Media Downloader",
    profile=PROFILE,
)
