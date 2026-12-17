import warnings

# Filter RequestsDependencyWarning early to prevent log spam
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    try:
        from requests.exceptions import RequestsDependencyWarning

        warnings.filterwarnings("ignore", category=RequestsDependencyWarning)
    except ImportError:
        pass

# General urllib3/chardet mismatch warnings
warnings.filterwarnings("ignore", message=".*urllib3.*or chardet.*")
warnings.filterwarnings("ignore", message=".*urllib3.*or charset_normalizer.*")
"""
Media Downloader MCP Server.

Wraps the MediaDownloader class using yt-dlp to download video or audio from various platforms.
"""

import logging
import os
import sys
from pathlib import Path
from typing import Any

from fastmcp import Context, FastMCP
from fastmcp.utilities.logging import get_logger
from pydantic import Field
from scion_sdk.config import load_config
from scion_sdk.connector import build_server
from scion_sdk.connector_identity import connector_version
from scion_sdk.mcp.tool_surface import register_tool_surface

from media_downloader.media_downloader import MediaDownloader

__version__ = connector_version("media_downloader")

logger = get_logger("MediaDownloaderMCPServer")
logger.setLevel(logging.INFO)


async def _ephemeral_download(
    video_url: str, audio_only: bool, ctx: Context | None
) -> dict:
    """One ephemeral download: scratch root, digest, job id, no KG asset.

    CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001.1: the media lands under the
    scratch root with ingestion off, and the registry holds its content path,
    sha256 digest and job id. A failed download registers nothing.
    """
    from media_downloader.ephemeral_media import (
        EphemeralMediaError,
        get_registry,
    )
    from media_downloader.media_downloader import MediaDownloader

    try:
        registry = get_registry()
        downloader = MediaDownloader(
            links=[video_url],
            download_directory=str(registry.scratch_root),
            audio=audio_only,
            ingest_to_kg=False,
            output_root=str(registry.scratch_root),
        )
        result_file = downloader.download_all()
        if not result_file or not os.path.exists(result_file):
            return {
                "status": "error",
                "message": "Download failed or did not return a valid file path.",
            }
        entry = registry.register(result_file, video_url)
        if ctx:
            await ctx.info(f"Ephemeral download registered: {entry.job_id}")
        return {
            "status": "success",
            "ephemeral": True,
            "job_id": entry.job_id,
            "content_path": entry.path,
            "sha256": entry.digest,
            "size_bytes": entry.size_bytes,
            "expires_at": entry.expires_at,
        }
    except EphemeralMediaError as exc:
        return {"status": "error", "code": exc.code, "message": str(exc)}
    except Exception as e:
        logger.error("Ephemeral download error (%s)", type(e).__name__)
        return {"status": "error", "message": "Download request failed"}


def get_mcp_instance(*, command_args=None) -> tuple[Any, Any, Any, list[str]]:
    """Initialize and return the MCP instance, args, and middlewares."""
    load_config()

    args, mcp = build_server("media_downloader", command_args=command_args)
    return mcp, args, list(mcp.middleware), mcp._media_registered_tags


def register_server_surface(mcp: FastMCP) -> list[str]:
    """Register existing media tools without changing their bodies."""

    @mcp.tool(name="media_downloader_download_media")
    async def download_media(
        video_url: str = Field(description="URL of the video/media to download"),
        download_directory: str = Field(
            default=".", description="Directory to save downloads"
        ),
        audio_only: bool = Field(
            default=False, description="Extract audio and convert to MP3"
        ),
        ephemeral: bool = Field(
            default=False,
            description=(
                "Download into the ephemeral scratch root for analysis: the "
                "response carries the content path, the sha256 digest and the "
                "job id, and no knowledge-graph asset is created. The media is "
                "delete-after-analysis: release it with media_downloader_release_media once the "
                "text artifact is held, or the TTL deletes it."
            ),
        ),
        ctx: Context | None = Field(
            default=None, description="MCP context for progress reporting"
        ),
    ) -> dict:
        """Download video or audio from supported sites (YouTube, Rumble, etc.).

        Ephemeral mode (``ephemeral=true``) is delete-after-analysis: the media
        lands under the scratch root, the response carries the content path,
        the sha256 digest and the job id, and nothing is ingested into the
        knowledge graph. Confirm the artifact by calling ``media_downloader_release_media``, or
        let the TTL delete the media; the audit record is the only text the
        policy keeps. Default mode is the durable download: the file stays
        where asked and a reachable engine ingests it as a ``:MediaAsset``.
        """
        if ctx:
            await ctx.info("Downloading the requested media URL")

        if ephemeral:
            return await _ephemeral_download(video_url, audio_only, ctx)

        try:
            from media_downloader.media_downloader import MediaDownloader

            downloader = MediaDownloader(
                links=[video_url],
                download_directory=download_directory,
                audio=audio_only,
            )

            result_file = downloader.download_all()
            if result_file and os.path.exists(result_file):
                relative_file = os.path.relpath(
                    result_file, downloader.output_root
                ).replace(os.sep, "/")
                if ctx:
                    await ctx.info(f"Download complete: {relative_file}")
                resp: dict[str, Any] = {"status": "success", "file": relative_file}
                # Native medulla ingestion result (blob + :MediaAsset), when
                # a live engine was reachable; None otherwise. CONCEPT:AU-KG.ingest.list-durable-media
                if downloader.last_kg_asset:
                    resp["kg_asset"] = downloader.last_kg_asset
                return resp
            else:
                return {
                    "status": "error",
                    "message": "Download failed or did not return a valid file path.",
                }
        except Exception as e:
            logger.error("Download error (%s)", type(e).__name__)
            return {"status": "error", "message": "Download request failed"}

    @mcp.tool(name="media_downloader_watch_media")
    async def watch_media(
        video_url: str = Field(description="URL of the video/media to watch"),
        download_directory: str = Field(
            default=".", description="Directory to save the watch bundle"
        ),
        max_frames: int = Field(
            default=24, description="Maximum key frames to extract (1-200)"
        ),
        scene_threshold: float = Field(
            default=0.3,
            description="ffmpeg scene-change sensitivity; lower finds more frames",
        ),
        subtitle_languages: str = Field(
            default="en,en-orig",
            description="Comma-separated yt-dlp caption language codes",
        ),
        ephemeral: bool = Field(
            default=False,
            description=(
                "Watch into the ephemeral scratch root: ingestion stays off and "
                "the manifest carries the job id and digest. The bundle is "
                "delete-after-analysis: release it with media_downloader_release_media once the "
                "skill built from it is written, or the TTL deletes it."
            ),
        ),
        ctx: Context | None = Field(
            default=None, description="MCP context for progress reporting"
        ),
    ) -> dict:
        """Watch a video: download it with captions and extract key frames.

        Returns a manifest describing a bundle on disk - the caption transcript
        plus scene-change key frames whose filenames carry their timestamp, so
        what was on screen can be lined up against what was said. Use this to
        analyse a tutorial, demo, talk, or screen recording rather than merely
        archive it.

        Check `status` before trusting the bundle: `partial` means the captions
        or the frames are missing, and `captions.fallback` then names the
        audio-transcriber skill to recover a transcript.

        Ephemeral mode (``ephemeral=true``) is delete-after-analysis: the bundle
        lands under the scratch root with ingestion off, and the manifest
        carries the job id and the digest. Once the skill built from the bundle
        is written, release it with ``media_downloader_release_media``; the bundle itself never
        survives the analysis, the skill is the text artifact that does.
        """
        if ctx:
            await ctx.info("Watching the requested media URL")

        try:
            from media_downloader.media_downloader import (
                DEFAULT_SUBTITLE_LANGS,
                MediaDownloader,
            )

            languages = tuple(
                lang.strip() for lang in subtitle_languages.split(",") if lang.strip()
            )
            if ephemeral:
                from media_downloader.ephemeral_media import get_registry

                registry = get_registry()
                downloader = MediaDownloader(
                    links=[video_url],
                    download_directory=str(registry.scratch_root),
                    ingest_to_kg=False,
                    output_root=str(registry.scratch_root),
                )
            else:
                downloader = MediaDownloader(
                    links=[video_url],
                    download_directory=download_directory,
                )
            manifest = downloader.watch(
                video_url,
                max_frames=max(1, min(int(max_frames), 200)),
                scene_threshold=float(scene_threshold),
                subtitle_langs=languages or DEFAULT_SUBTITLE_LANGS,
            )
            if ephemeral:
                from media_downloader.ephemeral_media import EphemeralMediaError

                bundle = manifest.get("bundle_dir")
                if bundle and os.path.exists(bundle):
                    try:
                        entry = registry.register(bundle, video_url)
                        manifest["job_id"] = entry.job_id
                        manifest["digest"] = entry.digest
                        manifest["expires_at"] = entry.expires_at
                    except EphemeralMediaError:
                        # The bundle could not be registered (a vanished or
                        # escaping path): the watch result still stands, the
                        # bundle is simply not under the ephemeral policy.
                        logger.warning("Ephemeral watch bundle was not registered")
            if ctx:
                await ctx.info(f"Watch complete: {manifest['status']}")
            return manifest
        except Exception as e:
            logger.error("Watch error (%s)", type(e).__name__)
            return {"status": "error", "message": "Watch request failed"}

    @mcp.tool(name="media_downloader_build_watch_skill")
    async def build_watch_skill(
        skills_root: str = Field(
            description="Directory the skill lives in (one subdirectory per skill)"
        ),
        name: str = Field(description="Skill name; becomes the directory name"),
        body: str = Field(
            description=(
                "The markdown body you wrote from the bundle, starting with a "
                "'# Title' heading and ending with a "
                "'## What would change this skill' section naming the evidence "
                "that would revise it. Do not include a Sources section - it is "
                "generated from the manifest."
            )
        ),
        manifest_path: str = Field(
            description="Path to the watch bundle's manifest.json, for provenance"
        ),
        description: str = Field(
            default="", description="Skill description; required when creating"
        ),
        mode: str = Field(
            default="create",
            description="'create' a new skill, 'append' a video's findings, or 'replace' the body",
        ),
        tags: str = Field(default="", description="Comma-separated frontmatter tags"),
        ctx: Context | None = Field(
            default=None, description="MCP context for progress reporting"
        ),
    ) -> dict:
        """Write a video-built skill, or append another video's findings to one.

        You supply the body - reading the transcript and frames is your job, not
        this tool's. It owns the mechanics: frontmatter, the provenance table
        every claim stays traceable to, the version bump, and WORKFLOW.md.

        Appending a video the skill already lists is refused rather than
        duplicated, so re-running a pipeline is safe. Call `media_downloader_list_watch_skills`
        first to see which skill a new video belongs to.

        Default to `append`. Use `replace` when the new source contradicts the
        skill, changes a conclusion, supersedes rather than extends it, leaves
        the body no longer reading as one document, or outgrows the description.
        A `create` or `replace` without a "What would change this skill" section
        is refused.

        The skill is the text artifact the ephemeral contract protects: media
        is delete-after-analysis. Once the skill is written from a watch
        bundle, release the bundle with `media_downloader_release_media` (the manifest carries
        its job id) — the bundle never survives the analysis; the skill does.
        """
        if ctx:
            await ctx.info(f"Writing skill '{name}' ({mode})")

        try:
            import json as _json

            from media_downloader.media_downloader import build_skill

            manifest = _json.loads(Path(manifest_path).read_text(encoding="utf-8"))
            return build_skill(
                skills_root,
                name=name,
                body=body,
                manifest=manifest,
                description=description or None,
                tags=[t.strip() for t in tags.split(",") if t.strip()] or None,
                mode=mode,
            )
        except ValueError as e:
            # Caller-correctable: wrong mode, missing description, skill exists.
            logger.error("Skill build rejected (%s)", type(e).__name__)
            return {"status": "error", "message": str(e)}
        except Exception as e:
            logger.error("Skill build error (%s)", type(e).__name__)
            return {"status": "error", "message": "Skill build failed"}

    @mcp.tool(
        name="media_downloader_release_media", annotations={"destructiveHint": True}
    )
    async def release_media(
        job_id: str = Field(
            description="Job id of the ephemeral download or watch bundle to release"
        ),
        ctx: Context | None = Field(
            default=None, description="MCP context for progress reporting"
        ),
    ) -> dict:
        """Release one ephemeral media item: the completion signal.

        The consumer confirms it holds the text artifact (transcript, metadata,
        analysis) and calls this; the media is deleted and one audit record
        names the job, the public source origin, the digest, the size, both
        timestamps and the trigger. The contract is delete-after-analysis:
        media the consumer never confirmed is deleted when its TTL passes, and
        an overflow releases the oldest entry first — every deletion audited.

        A job the registry does not hold is refused with NOT_FOUND and deletes
        nothing; a second release is refused the same way, so nothing deletes
        twice.
        """
        if ctx:
            await ctx.info(f"Releasing ephemeral media {job_id}")

        from media_downloader.ephemeral_media import (
            EphemeralMediaError,
        )
        from media_downloader.ephemeral_media import (
            release_media as _release_media,
        )

        try:
            record = _release_media(job_id)
            return {"status": "success", "released": record}
        except EphemeralMediaError as exc:
            return {"status": "error", "code": exc.code, "message": str(exc)}

    @mcp.tool(
        name="media_downloader_list_downloads", annotations={"readOnlyHint": True}
    )
    async def list_downloads(
        ctx: Context | None = Field(
            default=None, description="MCP context for progress reporting"
        ),
    ) -> dict:
        """List the downloads this server has run.

        Each entry carries the job id, source URL, status, error, completedAt
        and the output path relative to the output root.
        """
        if ctx:
            await ctx.info("Listing downloads")
        downloads = MediaDownloader.jobs.list()
        return {"status": "success", "count": len(downloads), "downloads": downloads}

    @mcp.tool(name="media_downloader_list_watch_skills")
    async def list_watch_skills(
        skills_root: str = Field(
            default="",
            description="Directory holding video-built skills; empty uses the shared skills directory",
        ),
        ctx: Context | None = Field(
            default=None, description="MCP context for progress reporting"
        ),
    ) -> dict:
        """List video-built skills under a root and the videos each already has.

        Use it before building: it says whether a new video extends an existing
        skill and whether that skill already covers it.
        """
        if ctx:
            await ctx.info("Listing video-built skills")
        try:
            from media_downloader.media_downloader import find_watch_skills

            skills = find_watch_skills(skills_root or None)
            return {"status": "success", "count": len(skills), "skills": skills}
        except Exception as e:
            logger.error("Skill listing error (%s)", type(e).__name__)
            return {"status": "error", "message": "Skill listing failed"}

    @mcp.tool(
        name="media_downloader_get_channel_videos", annotations={"readOnlyHint": True}
    )
    async def get_channel_videos(
        channel: str = Field(description="Channel name or handle to list videos for"),
        limit: int = Field(
            default=-1,
            description="Maximum links to return; -1 returns every link found",
        ),
        ctx: Context | None = Field(
            default=None, description="MCP context for progress reporting"
        ),
    ) -> dict:
        """Find a channel's video links and return them.

        Read-only: nothing is queued or downloaded. Pass a link to
        ``media_downloader_download_media`` to fetch one video.
        """
        if ctx:
            await ctx.info("Listing the channel's videos")
        try:
            links = MediaDownloader(links=[]).get_channel_videos(channel, limit)
            return {"status": "success", "count": len(links), "links": list(links)}
        except Exception as e:
            logger.error("Channel listing error (%s)", type(e).__name__)
            return {"status": "error", "message": "Channel listing failed"}

    registered_tags = register_tool_surface(
        mcp,
        service="media-downloader",
        tools_module=sys.modules[__name__],
    )

    return registered_tags


def mcp_server() -> None:
    mcp, args, middlewares, registered_tags = get_mcp_instance()
    print(f"{'media-downloader'} MCP v{__version__}", file=sys.stderr)
    print("\nStarting MCP Server", file=sys.stderr)
    print(f"  Transport: {args.transport.upper()}", file=sys.stderr)
    print(f"  Auth: {args.auth_type}", file=sys.stderr)
    print(f"  Dynamic Tags Loaded: {len(set(registered_tags))}", file=sys.stderr)

    if args.transport == "stdio":
        mcp.run(transport="stdio")
    elif args.transport == "streamable-http":
        mcp.run(transport="streamable-http", host=args.host, port=args.port)
    elif args.transport == "sse":
        mcp.run(transport="sse", host=args.host, port=args.port)
    else:
        logger.error("Invalid transport", extra={"transport": args.transport})
        sys.exit(1)


if __name__ == "__main__":
    mcp_server()
