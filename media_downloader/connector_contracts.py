"""Surface contracts: tool use, links, data locations and business roles."""

from scion_sdk.surface_contracts import (
    BusinessRole,
    DataLocation,
    Refusal,
    SurfaceLink,
    ToolStep,
    ToolUseContract,
)

CONTRACTS = (
    ToolUseContract(
        "media-downloader-manage-link-download",
        (
            ToolStep(
                "media_downloader_download_media",
                params=(
                    "audio_only",
                    "download_directory",
                    "ephemeral",
                    "video_url",
                ),
                result=("result",),
                refusals=(
                    Refusal(
                        "ACCESS_DENIED", "the credential lacks access to the operation"
                    ),
                    Refusal(
                        "INVALID_ARGUMENT", "the upstream system rejects the input"
                    ),
                ),
            ),
        ),
    ),
    ToolUseContract(
        "media-downloader-inspect-downloads",
        (
            ToolStep(
                "media_downloader_list_downloads",
                params=(),
                result=("result",),
                refusals=(
                    Refusal(
                        "ACCESS_DENIED", "the credential lacks access to the operation"
                    ),
                ),
            ),
        ),
    ),
    ToolUseContract(
        "media-downloader-inspect-channel",
        (
            ToolStep(
                "media_downloader_get_channel_videos",
                params=(
                    "channel",
                    "limit",
                ),
                result=("result",),
                refusals=(
                    Refusal(
                        "ACCESS_DENIED", "the credential lacks access to the operation"
                    ),
                    Refusal("NOT_FOUND", "the requested record does not exist"),
                ),
            ),
        ),
    ),
    ToolUseContract(
        "media-downloader-manage-watch-skill",
        (
            ToolStep(
                "media_downloader_list_watch_skills",
                params=("skills_root",),
                result=("result",),
                refusals=(
                    Refusal(
                        "ACCESS_DENIED", "the credential lacks access to the operation"
                    ),
                    Refusal("NOT_FOUND", "the requested record does not exist"),
                ),
            ),
            ToolStep(
                "media_downloader_build_watch_skill",
                params=(
                    "body",
                    "description",
                    "manifest_path",
                    "mode",
                    "name",
                    "skills_root",
                    "tags",
                ),
                result=("result",),
                refusals=(
                    Refusal(
                        "ACCESS_DENIED", "the credential lacks access to the operation"
                    ),
                    Refusal(
                        "INVALID_ARGUMENT", "the upstream system rejects the input"
                    ),
                ),
            ),
        ),
    ),
    ToolUseContract(
        "media-downloader-manage-watch",
        (
            ToolStep(
                "media_downloader_watch_media",
                params=(
                    "download_directory",
                    "ephemeral",
                    "max_frames",
                    "scene_threshold",
                    "subtitle_languages",
                    "video_url",
                ),
                result=("result",),
                refusals=(
                    Refusal(
                        "ACCESS_DENIED", "the credential lacks access to the operation"
                    ),
                    Refusal(
                        "INVALID_ARGUMENT", "the upstream system rejects the input"
                    ),
                ),
            ),
            ToolStep(
                "media_downloader_release_media",
                params=("job_id",),
                result=("status", "released", "code", "message"),
                refusals=(
                    Refusal(
                        "NOT_FOUND", "no ephemeral media is registered for the job id"
                    ),
                    Refusal(
                        "SCRATCH_ESCAPE",
                        "the registered path escaped the ephemeral scratch root and is never deleted",
                    ),
                ),
            ),
        ),
    ),
)

LINKS = (
    SurfaceLink(
        "media-downloader-manage-link-download",
        tools=("media_downloader_download_media",),
        prompts=(
            "media-downloader-media-archivist",
            "media-downloader-operator",
        ),
        skills=("media-downloader-link-queue",),
    ),
    SurfaceLink(
        "media-downloader-inspect-downloads",
        tools=("media_downloader_list_downloads",),
        prompts=("media-downloader-media-archivist", "media-downloader-operator"),
        skills=("media-downloader-link-queue",),
    ),
    SurfaceLink(
        "media-downloader-inspect-channel",
        tools=("media_downloader_get_channel_videos",),
        prompts=(
            "media-downloader-media-archivist",
            "media-downloader-operator",
        ),
        skills=("media-downloader-link-queue",),
    ),
    SurfaceLink(
        "media-downloader-manage-watch-skill",
        tools=(
            "media_downloader_build_watch_skill",
            "media_downloader_list_watch_skills",
        ),
        prompts=(
            "media-downloader-operator",
            "media-downloader-video-analyst",
        ),
        skills=("media-downloader-video-watch",),
    ),
    SurfaceLink(
        "media-downloader-manage-watch",
        tools=(
            "media_downloader_watch_media",
            "media_downloader_release_media",
        ),
        prompts=(
            "media-downloader-operator",
            "media-downloader-video-analyst",
        ),
        skills=("media-downloader-video-watch",),
    ),
    SurfaceLink(
        "media-audio",
        tools=("media_downloader_download_media",),
        prompts=("media-downloader-operator",),
        skills=("media-audio",),
    ),
    SurfaceLink(
        "media-download",
        tools=("media_downloader_download_media",),
        prompts=("media-downloader-operator",),
        skills=("media-download",),
    ),
    SurfaceLink(
        "media-downloader-operations",
        tools=(
            "media_downloader_list_watch_skills",
            "media_downloader_get_channel_videos",
        ),
        prompts=("media-downloader-operator",),
        skills=("media-downloader-operations",),
    ),
    SurfaceLink(
        "media-watch",
        tools=(
            "media_downloader_build_watch_skill",
            "media_downloader_list_watch_skills",
            "media_downloader_watch_media",
        ),
        prompts=("media-downloader-operator",),
        skills=("media-watch",),
    ),
)

LOCATIONS = (
    DataLocation(
        "media-channel-videos",
        ("MediaOccurrence",),
        "MEDIA_DOWNLOADER_OUTPUT_ROOT",
        "media_downloader_get_channel_videos",
    ),
    DataLocation(
        "media-watch-skills",
        ("MediaArtifact",),
        "MEDIA_DOWNLOADER_SKILLS_DIR",
        "media_downloader_list_watch_skills",
    ),
)

ROLES = (
    BusinessRole(
        "media archivist",
        tasks=(
            "media-downloader-inspect-channel",
            "media-downloader-manage-link-download",
        ),
    ),
    BusinessRole(
        "video analyst",
        tasks=(
            "media-downloader-manage-watch",
            "media-downloader-manage-watch-skill",
        ),
    ),
)


# The effect of each hand-written tool.
EFFECTS = {
    "media_downloader_build_watch_skill": "write",
    "media_downloader_download_media": "write",
    "media_downloader_get_channel_videos": "read",
    "media_downloader_list_downloads": "read",
    "media_downloader_list_watch_skills": "read",
    "media_downloader_release_media": "destructive",
    "media_downloader_watch_media": "write",
}
