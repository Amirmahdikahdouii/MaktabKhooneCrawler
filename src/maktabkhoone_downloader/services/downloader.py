"""Download engine: resumable HLS (and direct file) downloads to MP4."""

from __future__ import annotations

import asyncio
import logging
import os
import random
import shutil
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from maktabkhoone_downloader.services import hls
from maktabkhoone_downloader.services.errors import DownloadCancelled, DownloadError
from maktabkhoone_downloader.services.models import DownloadProgress, StreamInfo
from maktabkhoone_downloader.services.user_agents import UserAgentRotator

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[DownloadProgress], Awaitable[None]]
LogCallback = Callable[[str, str], Awaitable[None]]


def _display_url(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}{parts.path}"


def _backoff(attempt: int) -> float:
    return min(8.0, 0.5 * (2**attempt)) + random.uniform(0.0, 0.25)


def _finalize_file(source: Path, destination: Path) -> None:
    """Move a completed download to its final path without partial files."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.replace(source, destination)
        return
    except OSError:
        pass
    tmp = destination.with_name(destination.name + ".tmp")
    try:
        shutil.copyfile(source, tmp)
        os.replace(tmp, destination)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
    if source.exists():
        try:
            source.unlink()
        except OSError:
            pass


class VideoDownloader:
    """Downloads one video at a time, driven by the job manager."""

    def __init__(
        self,
        http: httpx.AsyncClient,
        user_agents: UserAgentRotator,
        *,
        ffmpeg_bin: str = "ffmpeg",
    ) -> None:
        self.http = http
        self.user_agents = user_agents
        self.ffmpeg_bin = ffmpeg_bin

    def _headers(self) -> dict[str, str]:
        return {
            "User-Agent": self.user_agents.next(),
            "Accept": "*/*",
            "Accept-Language": "fa-IR,fa;q=0.9,en-US;q=0.8,en;q=0.7",
            "Referer": "https://maktabkhooneh.org/",
            "Origin": "https://maktabkhooneh.org",
        }

    @staticmethod
    async def _sleep_or_cancel(delay: float, cancel_event: asyncio.Event) -> None:
        try:
            await asyncio.wait_for(cancel_event.wait(), timeout=delay)
        except TimeoutError:
            return
        raise DownloadCancelled()

    async def _get_with_retry(
        self,
        url: str,
        cancel_event: asyncio.Event,
        *,
        retries: int = 4,
    ) -> httpx.Response:
        last_error: str = "unknown error"
        for attempt in range(retries + 1):
            if cancel_event.is_set():
                raise DownloadCancelled()
            try:
                resp = await self.http.get(url, headers=self._headers())
            except httpx.HTTPError as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                resp = None
            if resp is not None:
                if resp.status_code == 200:
                    return resp
                if resp.status_code in (401, 403, 404, 410):
                    raise DownloadError(f"GET {_display_url(url)} returned {resp.status_code}")
                last_error = f"status {resp.status_code}"
            if attempt < retries:
                await self._sleep_or_cancel(_backoff(attempt), cancel_event)
        raise DownloadError(f"Request to {_display_url(url)} failed after retries: {last_error}")

    async def _download_segment(
        self,
        url: str,
        dest: Path,
        cancel_event: asyncio.Event,
        *,
        retries: int = 4,
    ) -> int:
        tmp = dest.with_name(dest.name + ".part")
        last_error = "unknown error"
        for attempt in range(retries + 1):
            if cancel_event.is_set():
                raise DownloadCancelled()
            try:
                async with self.http.stream("GET", url, headers=self._headers()) as resp:
                    if resp.status_code != 200:
                        if resp.status_code in (401, 403, 404, 410):
                            raise DownloadError(f"Segment request returned {resp.status_code}")
                        last_error = f"status {resp.status_code}"
                    else:
                        with open(tmp, "wb") as fh:
                            async for chunk in resp.aiter_bytes(64 * 1024):
                                if cancel_event.is_set():
                                    raise DownloadCancelled()
                                fh.write(chunk)
                        os.replace(tmp, dest)
                        return dest.stat().st_size
            except DownloadError:
                raise
            except httpx.HTTPError as exc:
                last_error = f"{type(exc).__name__}: {exc}"
            finally:
                if tmp.exists():
                    try:
                        tmp.unlink()
                    except OSError:
                        pass
            if attempt < retries:
                await self._sleep_or_cancel(_backoff(attempt), cancel_event)
        raise DownloadError(f"Segment download failed after retries: {last_error}")

    async def download(
        self,
        *,
        stream: StreamInfo,
        output_path: Path,
        work_dir: Path,
        cancel_event: asyncio.Event,
        on_progress: ProgressCallback,
        on_log: LogCallback | None = None,
    ) -> None:
        output_path = Path(output_path)
        work_dir = Path(work_dir)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        work_dir.mkdir(parents=True, exist_ok=True)
        if stream.kind == "hls":
            await self._download_hls(
                stream,
                output_path,
                work_dir,
                cancel_event,
                on_progress,
                on_log,
            )
        elif stream.kind == "dash":
            await self._download_dash(
                stream,
                output_path,
                work_dir,
                cancel_event,
                on_progress,
            )
        else:
            await self._download_direct(
                stream,
                output_path,
                work_dir,
                cancel_event,
                on_progress,
            )

    async def _download_hls(
        self,
        stream: StreamInfo,
        output_path: Path,
        work_dir: Path,
        cancel_event: asyncio.Event,
        on_progress: ProgressCallback,
        on_log: LogCallback | None,
    ) -> None:
        playlist_text = (await self._get_with_retry(stream.url, cancel_event)).text
        playlist_url = stream.url
        if hls.is_master_playlist(playlist_text):
            try:
                variant = hls.pick_best_variant(
                    hls.parse_master_playlist(playlist_text, playlist_url)
                )
            except hls.HlsError as exc:
                raise DownloadError(str(exc)) from exc
            if on_log and variant.height:
                await on_log(
                    "info",
                    f"Selected stream quality {variant.width}x{variant.height}",
                )
            playlist_url = variant.url
            playlist_text = (await self._get_with_retry(playlist_url, cancel_event)).text
        try:
            media = hls.parse_media_playlist(playlist_text, playlist_url)
        except hls.HlsError as exc:
            raise DownloadError(str(exc)) from exc

        if media.key and media.key.method not in ("NONE", "AES-128"):
            raise DownloadError(f"Unsupported HLS encryption method: {media.key.method}")
        if media.key and media.key.method == "AES-128":
            if not media.key.uri:
                raise DownloadError("Encrypted HLS playlist has no key URI")
            key_resp = await self._get_with_retry(media.key.uri, cancel_event)
            (work_dir / "enc.key").write_bytes(key_resp.content)

        segment_names: list[tuple[str, float]] = []
        total_duration = media.total_duration
        done_duration = 0.0
        total_bytes = 0
        fetched_bytes = 0
        started = time.monotonic()
        segment_count = len(media.segments)

        for index, segment in enumerate(media.segments):
            if cancel_event.is_set():
                raise DownloadCancelled()
            name = f"seg_{index:05d}.ts"
            dest = work_dir / name
            existed = dest.exists() and dest.stat().st_size > 0
            if existed:
                size = dest.stat().st_size
            else:
                size = await self._download_segment(segment.url, dest, cancel_event)
                fetched_bytes += size
            segment_names.append((name, segment.duration))
            total_bytes += size
            done_duration += segment.duration
            if total_duration > 0:
                percent = 100.0 * done_duration / total_duration
            else:
                percent = 100.0 * (index + 1) / segment_count
            elapsed = max(time.monotonic() - started, 1e-6)
            await on_progress(
                DownloadProgress(
                    progress=min(percent, 99.0),
                    downloaded_bytes=total_bytes,
                    total_bytes=None,
                    speed_bps=fetched_bytes / elapsed if fetched_bytes else None,
                )
            )

        try:
            playlist_local = hls.build_local_playlist(segment_names, media.key)
        except hls.HlsError as exc:
            raise DownloadError(str(exc)) from exc
        (work_dir / "playlist.m3u8").write_text(playlist_local, encoding="utf-8")

        assembled = work_dir / "assembled.mp4"
        if assembled.exists():
            assembled.unlink()
        ffmpeg = shutil.which(self.ffmpeg_bin) or self.ffmpeg_bin
        cmd = [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-allowed_extensions",
            "ALL",
            "-i",
            "playlist.m3u8",
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            "-f",
            "mp4",
            "assembled.mp4",
        ]
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=str(work_dir),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except OSError as exc:
            raise DownloadError(f"Could not run ffmpeg: {exc}") from exc
        try:
            _, stderr = await proc.communicate()
        except asyncio.CancelledError:
            proc.kill()
            raise
        if cancel_event.is_set():
            raise DownloadCancelled()
        if proc.returncode != 0 or not assembled.exists():
            message = stderr.decode("utf-8", errors="replace").strip()[-400:]
            raise DownloadError(f"ffmpeg failed to assemble MP4: {message}")
        size = assembled.stat().st_size
        _finalize_file(assembled, output_path)
        shutil.rmtree(work_dir, ignore_errors=True)
        await on_progress(
            DownloadProgress(
                progress=100.0,
                downloaded_bytes=size,
                total_bytes=size,
                speed_bps=None,
            )
        )

    async def _download_dash(
        self,
        stream: StreamInfo,
        output_path: Path,
        work_dir: Path,
        cancel_event: asyncio.Event,
        on_progress: ProgressCallback,
    ) -> None:
        """Fallback for DASH manifests: let ffmpeg fetch and mux the stream."""
        assembled = work_dir / "assembled.mp4"
        ffmpeg = shutil.which(self.ffmpeg_bin) or self.ffmpeg_bin
        cookie_header = "; ".join(
            f"{cookie.name}={cookie.value}" for cookie in self.http.cookies.jar
        )
        ffmpeg_headers = (
            f"User-Agent: {self.user_agents.next()}\r\n"
            f"Referer: https://maktabkhooneh.org/\r\n"
            f"Origin: https://maktabkhooneh.org\r\n"
            f"Cookie: {cookie_header}\r\n"
        )
        cmd = [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-headers",
            ffmpeg_headers,
            "-i",
            stream.url,
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            "-f",
            "mp4",
            "assembled.mp4",
        ]
        if cancel_event.is_set():
            raise DownloadCancelled()
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=str(work_dir),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except OSError as exc:
            raise DownloadError(f"Could not run ffmpeg: {exc}") from exc
        try:
            _, stderr = await proc.communicate()
        except asyncio.CancelledError:
            proc.kill()
            raise
        if cancel_event.is_set():
            raise DownloadCancelled()
        if proc.returncode != 0 or not assembled.exists():
            message = stderr.decode("utf-8", errors="replace").strip()[-400:]
            raise DownloadError(f"ffmpeg failed to download DASH stream: {message}")
        size = assembled.stat().st_size
        _finalize_file(assembled, output_path)
        shutil.rmtree(work_dir, ignore_errors=True)
        await on_progress(
            DownloadProgress(
                progress=100.0,
                downloaded_bytes=size,
                total_bytes=size,
                speed_bps=None,
            )
        )

    async def _download_direct(
        self,
        stream: StreamInfo,
        output_path: Path,
        work_dir: Path,
        cancel_event: asyncio.Event,
        on_progress: ProgressCallback,
    ) -> None:
        urls = [stream.url, *stream.fallback_urls]
        last_error: Exception | None = None
        for index, url in enumerate(urls):
            if cancel_event.is_set():
                raise DownloadCancelled()
            if index > 0:
                part = work_dir / "download.part"
                if part.exists():
                    try:
                        part.unlink()
                    except OSError:
                        pass
            try:
                await self._download_direct_url(
                    url, output_path, work_dir, cancel_event, on_progress
                )
                return
            except DownloadError as exc:
                last_error = exc
                if cancel_event.is_set():
                    raise DownloadCancelled() from exc
        raise DownloadError(f"Direct download failed: {last_error}")

    async def _download_direct_url(
        self,
        url: str,
        output_path: Path,
        work_dir: Path,
        cancel_event: asyncio.Event,
        on_progress: ProgressCallback,
    ) -> None:
        part = work_dir / "download.part"
        retries = 3
        last_error = "unknown error"
        for attempt in range(retries + 1):
            if cancel_event.is_set():
                raise DownloadCancelled()
            existing = part.stat().st_size if part.exists() else 0
            headers = self._headers()
            if existing:
                headers["Range"] = f"bytes={existing}-"
            try:
                request = self.http.build_request("GET", url, headers=headers)
                resp = await self.http.send(request, stream=True)
            except httpx.HTTPError as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                if attempt < retries:
                    await self._sleep_or_cancel(_backoff(attempt), cancel_event)
                    continue
                raise DownloadError(f"Direct download failed: {last_error}") from exc
            try:
                if resp.status_code in (401, 403, 404, 410):
                    raise DownloadError(f"Download request returned {resp.status_code}")
                if resp.status_code not in (200, 206):
                    last_error = f"status {resp.status_code}"
                else:
                    if existing and resp.status_code == 200:
                        existing = 0
                    total: int | None = None
                    content_range = resp.headers.get("content-range")
                    if content_range and "/" in content_range:
                        tail = content_range.rsplit("/", 1)[1].strip()
                        if tail.isdigit():
                            total = int(tail)
                    elif resp.headers.get("content-length", "").isdigit():
                        total = existing + int(resp.headers["content-length"])
                    mode = "ab" if existing else "wb"
                    fetched = 0
                    started = time.monotonic()
                    last_emit = 0.0
                    with open(part, mode) as fh:
                        async for chunk in resp.aiter_bytes(64 * 1024):
                            if cancel_event.is_set():
                                raise DownloadCancelled()
                            fh.write(chunk)
                            existing += len(chunk)
                            fetched += len(chunk)
                            now = time.monotonic()
                            if now - last_emit >= 0.4:
                                percent = 100.0 * existing / total if total else 0.0
                                await on_progress(
                                    DownloadProgress(
                                        progress=min(percent, 99.0),
                                        downloaded_bytes=existing,
                                        total_bytes=total,
                                        speed_bps=fetched / max(now - started, 1e-6),
                                    )
                                )
                                last_emit = now
                    size = part.stat().st_size
                    _finalize_file(part, output_path)
                    shutil.rmtree(work_dir, ignore_errors=True)
                    await on_progress(
                        DownloadProgress(
                            progress=100.0,
                            downloaded_bytes=size,
                            total_bytes=size,
                            speed_bps=None,
                        )
                    )
                    return
            except DownloadError:
                raise
            except httpx.HTTPError as exc:
                last_error = f"{type(exc).__name__}: {exc}"
            finally:
                await resp.aclose()
            if attempt < retries:
                await self._sleep_or_cancel(_backoff(attempt), cancel_event)
        raise DownloadError(f"Direct download failed after retries: {last_error}")
