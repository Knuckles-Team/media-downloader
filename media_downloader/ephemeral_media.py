"""Ephemeral media policy: scratch downloads, completion release, TTL sweep, audit.

CONN-MEDIA-DOWNLOADER-EPHEMERAL-MEDIA-R001 (child rows R001.1-R001.4): an agent
harness downloads media only to produce a text artifact such as a transcript,
metadata or analysis. The media itself must not survive the analysis. This module
owns the media lifecycle around the watch procedure:

- a scratch root outside every persistent store (R001.1): ephemeral downloads
  land under it, and each one is registered with its content path, sha256
  digest and job id;
- a completion-triggered deletion (R001.2): the consumer confirms it holds the
  text artifact and calls :func:`release_media`; the media is deleted and one
  text audit record names the job, the public source origin, the digest, the
  size, both timestamps and the trigger;
- automatic deletion by TTL and eviction (R001.3): media the consumer never
  confirmed is deleted when its TTL passes, and an overflow releases the oldest
  entry first — every deletion is audited without a caller.

The registry is in-memory and bounded (nothing migrates, nothing persists but
the audit text); a path that escapes the scratch root is refused by the
contained-path check and is never deleted. The audit record never holds
credential material: the source is stored as the public origin only.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
import threading
import time
import uuid
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from media_downloader.security import public_source_url

#: The TTL an entry lives when the caller names none. A non-numeric TTL falls
#: back to this value (R001.3): the policy never refuses a sweep over a bad knob.
DEFAULT_TTL_SECONDS = 86_400

#: The registry bound: beyond it the oldest entry is evicted (and audited).
MAX_ENTRIES = 1_000

#: Refusal codes carried by :class:`EphemeralMediaError`.
NOT_FOUND = "NOT_FOUND"
SCRATCH_UNSAFE = "SCRATCH_UNSAFE"
SCRATCH_ESCAPE = "SCRATCH_ESCAPE"

_CHUNK = 1024 * 1024


class EphemeralMediaError(ValueError):
    """A typed refusal of the ephemeral-media policy; ``code`` names the cause."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _coerce_ttl(value: Any) -> int:
    """A numeric TTL as positive seconds; anything else falls back to the default."""
    try:
        ttl = int(value)
    except (TypeError, ValueError):
        return DEFAULT_TTL_SECONDS
    return ttl if ttl > 0 else DEFAULT_TTL_SECONDS


def sha256_file(path: Path) -> str:
    """The sha256 of one file's bytes."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_path(path: Path) -> str:
    """The sha256 of a file, or of a directory's sorted member digests.

    A watch bundle is a directory; its digest is a tree digest over the sorted
    ``(relative path, file digest)`` pairs, so one value names the whole bundle.
    """
    if path.is_file():
        return sha256_file(path)
    digest = hashlib.sha256()
    for member in sorted(p for p in path.rglob("*") if p.is_file()):
        digest.update(member.relative_to(path).as_posix().encode("utf-8"))
        digest.update(sha256_file(member).encode("ascii"))
    return digest.hexdigest()


def path_size(path: Path) -> int:
    """The byte size of a file, or the total byte size of a directory tree."""
    if path.is_file():
        return path.stat().st_size
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def default_scratch_root() -> Path:
    """The default scratch root: outside every persistent store."""
    return Path(tempfile.gettempdir()) / "media-downloader-ephemeral"


def default_audit_path() -> Path:
    """The default audit log: the only text the policy keeps."""
    return Path(tempfile.gettempdir()) / "media-downloader-ephemeral-audit.log"


@dataclass(frozen=True)
class EphemeralEntry:
    """One registered piece of ephemeral media."""

    job_id: str
    path: str
    origin: str
    digest: str
    size_bytes: int
    registered_at: float
    expires_at: float


class EphemeralRegistry:
    """Thread-safe, bounded registry of ephemeral media under one scratch root.

    The registry is in-memory: nothing migrates and nothing persists but the
    audit text. Every mutation serialises on the registry lock, so a sweep and
    a release never race; the bound evicts the oldest entry first, with an
    audit record.
    """

    def __init__(
        self,
        scratch_root: str | Path,
        *,
        audit_path: str | Path | None = None,
        ttl_seconds: Any = DEFAULT_TTL_SECONDS,
        limit: int = MAX_ENTRIES,
    ) -> None:
        root = Path(scratch_root)
        if root.is_symlink():
            raise EphemeralMediaError(
                SCRATCH_UNSAFE, "the ephemeral scratch root may not be a symbolic link"
            )
        root.mkdir(parents=True, exist_ok=True)
        resolved = root.resolve(strict=True)
        if resolved != root.absolute():
            # The root escapes through a symbolic link component: refuse it
            # rather than administer a directory the operator did not name.
            raise EphemeralMediaError(
                SCRATCH_UNSAFE,
                "the ephemeral scratch root escapes through a symbolic link",
            )
        self.scratch_root = resolved
        self.audit_path = (
            Path(audit_path) if audit_path is not None else default_audit_path()
        )
        self.ttl_seconds = _coerce_ttl(ttl_seconds)
        self.limit = int(limit)
        self._entries: OrderedDict[str, EphemeralEntry] = OrderedDict()
        self._lock = threading.RLock()

    # -- contained paths -------------------------------------------------- #

    def _contained(self, path: str | Path) -> Path:
        """Resolve ``path`` and refuse anything outside the scratch root.

        An escaping path is refused here and is never deleted (R001.1).
        """
        candidate = Path(path).expanduser().resolve(strict=False)
        try:
            candidate.relative_to(self.scratch_root)
        except ValueError as exc:
            raise EphemeralMediaError(
                SCRATCH_ESCAPE, f"{path} escapes the ephemeral scratch root"
            ) from exc
        return candidate

    # -- registration (R001.1) ------------------------------------------- #

    def register(
        self,
        path: str | Path,
        source_url: str,
        *,
        job_id: str | None = None,
        ttl_seconds: Any = None,
        now: float | None = None,
    ) -> EphemeralEntry:
        """Register downloaded media for the ephemeral lifecycle.

        The entry carries the content path, the sha256 digest, the size and the
        public source origin. Expired entries are swept first, and an overflow
        evicts the oldest entry with an ``eviction`` audit record (R001.3).
        A repeated download creates a fresh job and entry.
        """
        target = self._contained(path)
        if not target.exists():
            raise EphemeralMediaError(
                NOT_FOUND, f"the downloaded media is missing: {path}"
            )
        moment = time.time() if now is None else float(now)
        ttl = _coerce_ttl(self.ttl_seconds if ttl_seconds is None else ttl_seconds)
        entry = EphemeralEntry(
            job_id=job_id or uuid.uuid4().hex,
            path=str(target),
            origin=public_source_url(str(source_url)),
            digest=sha256_path(target),
            size_bytes=path_size(target),
            registered_at=moment,
            expires_at=moment + ttl,
        )
        with self._lock:
            self._sweep_locked(now=moment)
            self._entries[entry.job_id] = entry
            while len(self._entries) > self.limit:
                old_id, oldest = next(iter(self._entries.items()))
                del self._entries[old_id]
                self._remove_and_audit(oldest, trigger="eviction", now=moment)
        return entry

    # -- completion release (R001.2) -------------------------------------- #

    def release(
        self, job_id: str, *, trigger: str = "release", now: float | None = None
    ) -> dict:
        """Delete one registered entry and append exactly one audit record.

        A job the registry does not hold is refused with ``NOT_FOUND`` and
        deletes nothing; a second release is refused the same way, so nothing
        deletes twice. A job a sweep already deleted is refused here too.
        """
        moment = time.time() if now is None else float(now)
        with self._lock:
            entry = self._entries.get(job_id)
            if entry is None:
                raise EphemeralMediaError(
                    NOT_FOUND, f"no ephemeral media is registered for job {job_id}"
                )
            del self._entries[job_id]
            return self._remove_and_audit(entry, trigger=trigger, now=moment)

    # -- automatic deletion (R001.3) ------------------------------------- #

    def sweep(self, *, now: float | None = None) -> list[dict]:
        """Delete every expired entry and audit each deletion without a caller.

        An entry whose file is already gone is treated as deleted and still
        audited. A second sweep finds nothing expired. The TTL the sweep
        applies is the registry's (a non-numeric TTL fell back to
        :data:`DEFAULT_TTL_SECONDS` at construction).
        """
        moment = time.time() if now is None else float(now)
        with self._lock:
            return self._sweep_locked(now=moment)

    def _sweep_locked(self, *, now: float) -> list[dict]:
        records: list[dict] = []
        for job_id, entry in list(self._entries.items()):
            if entry.expires_at > now:
                continue
            del self._entries[job_id]
            try:
                self._contained(entry.path)
            except EphemeralMediaError:
                # The entry's path escaped the scratch root after registration:
                # it is never deleted. The entry leaves the registry unswept.
                continue
            records.append(self._remove_and_audit(entry, trigger="ttl", now=now))
        return records

    # -- deletion and audit -------------------------------------------------- #

    def _remove(self, entry: EphemeralEntry) -> str:
        """Delete an entry's media. An already-deleted file is still 'deleted'."""
        target = self._contained(entry.path)
        if target.is_dir():
            shutil.rmtree(target)
        elif target.exists():
            target.unlink()
        return "deleted"

    def _remove_and_audit(
        self, entry: EphemeralEntry, *, trigger: str, now: float
    ) -> dict:
        status = self._remove(entry)
        record = {
            "job_id": entry.job_id,
            # The public origin only: the audit record never holds credential
            # material, query strings or fragments.
            "origin": entry.origin,
            "digest": entry.digest,
            "size_bytes": entry.size_bytes,
            "registered_at": entry.registered_at,
            "deleted_at": now,
            "trigger": trigger,
            "status": status,
        }
        self.audit_path.parent.mkdir(parents=True, exist_ok=True)
        with self.audit_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True) + "\n")
        return record

    # -- reads --------------------------------------------------------------- #

    def entries(self) -> list[dict]:
        """A snapshot of the registered entries (oldest first)."""
        with self._lock:
            return [
                {
                    "job_id": entry.job_id,
                    "path": entry.path,
                    "origin": entry.origin,
                    "digest": entry.digest,
                    "size_bytes": entry.size_bytes,
                    "registered_at": entry.registered_at,
                    "expires_at": entry.expires_at,
                }
                for entry in self._entries.values()
            ]

    def audit_records(self) -> list[dict]:
        """The audit log as records, oldest first."""
        if not self.audit_path.exists():
            return []
        return [
            json.loads(line)
            for line in self.audit_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]


_REGISTRY: EphemeralRegistry | None = None
_REGISTRY_LOCK = threading.Lock()


def get_registry() -> EphemeralRegistry:
    """The process-wide registry, created on first use."""
    global _REGISTRY
    if _REGISTRY is None:
        with _REGISTRY_LOCK:
            if _REGISTRY is None:
                _REGISTRY = EphemeralRegistry(default_scratch_root())
    return _REGISTRY


def set_registry(registry: EphemeralRegistry | None) -> None:
    """Install a controlled registry (test seam); ``None`` restores laziness."""
    global _REGISTRY
    _REGISTRY = registry


def release_media(
    job_id: str, *, trigger: str = "release", now: float | None = None
) -> dict:
    """The completion signal: delete one registered ephemeral item and audit it.

    Raises :class:`EphemeralMediaError` with ``NOT_FOUND`` when the registry
    does not hold the job — nothing is deleted.
    """
    return get_registry().release(job_id, trigger=trigger, now=now)


def sweep_media(*, now: float | None = None) -> list[dict]:
    """Delete expired ephemeral media and audit each deletion."""
    return get_registry().sweep(now=now)
