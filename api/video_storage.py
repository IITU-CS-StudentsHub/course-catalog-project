"""Lesson video files on disk (VID-03, SEC-14).

- The format comes from the file signature, never from Content-Type or the client's file name.
- The body is streamed to a temporary file with a byte count; it never sits in memory as a whole.
- The final name is <random UUID>.<ext>; it is set by an atomic rename after all checks passed.
- On any failure (too large, wrong type, client disconnect) the partial file is deleted.
- VIDEO_DIR is never mounted as static files; paths never reach responses or logs.
"""

import logging
import os
import re
import uuid
from collections.abc import AsyncIterator
from pathlib import Path
from typing import BinaryIO

from config import settings

log = logging.getLogger("api.video")

KEY_PATTERN = re.compile(r"^[0-9a-f]{32}\.(mp4|webm|jpg)$")
MIME = {"mp4": "video/mp4", "webm": "video/webm"}
WEBM_MAGIC = b"\x1a\x45\xdf\xa3"


class VideoTooLarge(Exception):
    pass


class UnsupportedVideo(Exception):
    pass


def byte_range(header: str, size: int) -> tuple[int, int]:
    """Parse a single inclusive byte range. Invalid or unsatisfiable ranges raise ValueError."""
    match = re.fullmatch(r"bytes=([0-9]*)-([0-9]*)", header.strip(), flags=re.IGNORECASE)
    if not match or size == 0:
        raise ValueError("Invalid byte range")
    first, last = match.groups()
    if not first:
        suffix = int(last)
        if suffix == 0:
            raise ValueError("Empty suffix")
        return max(0, size - suffix), size - 1
    start = int(first)
    end = min(int(last), size - 1) if last else size - 1
    if start > end:
        raise ValueError("Unsatisfiable byte range")
    return start, end


def read_bytes(file: BinaryIO, start: int, length: int):
    with file:
        file.seek(start)
        remaining = length
        while remaining:
            chunk = file.read(min(256 * 1024, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk


def max_bytes() -> int:
    return settings.max_video_mb * 1024 * 1024


def video_dir() -> Path:
    path = Path(settings.video_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path


def detect_type(head: bytes) -> str | None:
    """MP4: 'ftyp' at bytes 4-7. WebM (Matroska/EBML): 1A 45 DF A3 at the start."""
    if len(head) >= 8 and head[4:8] == b"ftyp":
        return "mp4"
    if head[:4] == WEBM_MAGIC:
        return "webm"
    return None


def path_for(key: str) -> Path:
    """Resolve a stored key to a path; keys that are not ours are rejected (no traversal)."""
    if not KEY_PATTERN.fullmatch(key):
        raise ValueError("invalid storage key")
    return video_dir() / key


def exists(key: str | None) -> bool:
    if not key:
        return False
    try:
        return path_for(key).is_file()
    except ValueError:
        return False


def delete(key: str | None) -> None:
    if not key:
        return
    try:
        path_for(key).unlink(missing_ok=True)
    except (ValueError, OSError):
        log.warning("could not delete a stored file")


async def receive(stream: AsyncIterator[bytes], limit: int) -> tuple[str, str, int]:
    """Stream the request body to disk. Returns (key, type, size)."""
    directory = video_dir()
    tmp = directory / f".upload-{uuid.uuid4().hex}"
    size = 0
    head = b""
    kind: str | None = None
    try:
        with open(tmp, "wb") as out:
            async for chunk in stream:
                if not chunk:
                    continue
                size += len(chunk)
                if size > limit:
                    raise VideoTooLarge
                if kind is None:
                    head += chunk[: 16 - len(head)]
                    if len(head) >= 8:
                        kind = detect_type(head)
                        if kind is None:
                            raise UnsupportedVideo  # stop reading a non-video body early
                out.write(chunk)
        if kind is None:  # fewer than 8 bytes in total
            raise UnsupportedVideo
        key = f"{uuid.uuid4().hex}.{kind}"
        os.replace(tmp, directory / key)
        return key, kind, size
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def remove_stale_uploads() -> None:
    """Remove temporary uploads and poster frames left by a crash."""
    directory = video_dir()
    for pattern in (".upload-*", ".poster-*.jpg"):
        for leftover in directory.glob(pattern):
            leftover.unlink(missing_ok=True)
