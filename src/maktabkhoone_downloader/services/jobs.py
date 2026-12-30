"""Job orchestration: persistence, queueing, downloading, and live events."""

from __future__ import annotations

import asyncio
import logging
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from maktabkhoone_downloader.config import Settings
from maktabkhoone_downloader.db.models import Job, VideoItem, utcnow
from maktabkhoone_downloader.db.repo import JobRepository
from maktabkhoone_downloader.services.client import MaktabKhooneClient
from maktabkhoone_downloader.services.courses import extract_course, parse_course_ref
from maktabkhoone_downloader.services.downloader import VideoDownloader
from maktabkhoone_downloader.services.errors import (
    DownloadCancelled,
    ExtractionError,
    JobConflictError,
    JobNotFoundError,
)
from maktabkhoone_downloader.services.events import EventBus
from maktabkhoone_downloader.services.layout import course_folder_name, lesson_output_path
from maktabkhoone_downloader.services.models import CourseOutline, DownloadProgress
from maktabkhoone_downloader.services.serialization import job_dict, log_dict, video_dict

logger = logging.getLogger(__name__)


def human_size(value: int | float | None) -> str:
    size = float(value or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(size)} B"
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


class JobManager:
    def __init__(
        self,
        settings: Settings,
        repo: JobRepository,
        client: MaktabKhooneClient,
        downloader: VideoDownloader,
        events: EventBus,
    ) -> None:
        self.settings = settings
        self.repo = repo
        self.client = client
        self.downloader = downloader
        self.events = events

        self._queue: asyncio.Queue[str] = asyncio.Queue()
        self._queued_ids: set[str] = set()
        self._worker_task: asyncio.Task[None] | None = None
        self._cancel_events: dict[str, asyncio.Event] = {}
        self._active_job_id: str | None = None
        self._create_lock = asyncio.Lock()

    # ------------------------------------------------------------------ lifecycle
    def start(self) -> None:
        if self._worker_task is None or self._worker_task.done():
            self._worker_task = asyncio.create_task(
                self._worker_loop(), name="maktabkhoone-job-worker"
            )

    async def stop(self) -> None:
        for event in self._cancel_events.values():
            event.set()
        if self._worker_task is not None:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass
            self._worker_task = None

    def _enqueue(self, job_id: str) -> None:
        if job_id in self._queued_ids:
            return
        self._queued_ids.add(job_id)
        self._queue.put_nowait(job_id)

    # ------------------------------------------------------------------ public API
    async def create_or_resume(
        self,
        course_input: str,
        *,
        force: bool = False,
    ) -> tuple[Job, bool]:
        ref = parse_course_ref(course_input)
        async with self._create_lock:
            existing = await self.repo.find_unfinished_job(ref.slug_id)
            if existing is not None:
                if force and not existing.force:
                    await self.repo.update_job(existing.id, force=True)
                    existing.force = True
                if existing.status in ("interrupted", "failed", "canceled"):
                    resumed = await self.resume(str(existing.id))
                    return resumed, True
                return existing, False

            outline = await extract_course(self.client, ref)
            job = await self._create_job_from_outline(
                outline,
                course_input=course_input,
                force=force,
            )
            skipped = sum(1 for v in job.videos if v.status == "skipped")
            if outline.enrolled:
                await self._log(
                    job.id,
                    "info",
                    f"Automatically enrolled in «{outline.title}»",
                )
            message = f"Queued course «{outline.title}» — {len(job.videos)} videos"
            if skipped:
                message += f" ({skipped} already on disk)"
            await self._log(job.id, "info", message)
            for skipped in outline.skipped_units:
                await self._log(job.id, "warning", f"Skipped non-video unit: {skipped}")
            if outline.skipped_units:
                await self._log(
                    job.id,
                    "warning",
                    f"Skipped {len(outline.skipped_units)} non-video unit(s)",
                )
            self._enqueue(str(job.id))
            return job, False

    async def _create_job_from_outline(
        self,
        outline: CourseOutline,
        *,
        course_input: str,
        force: bool,
    ) -> Job:
        videos: list[VideoItem] = []
        position = 0
        for chapter in outline.chapters:
            for lesson in chapter.lessons:
                output_path = lesson_output_path(
                    self.settings.out_dir, outline, chapter, lesson
                ).resolve()
                already = output_path.exists() and output_path.stat().st_size > 0
                status = "skipped" if (already and not force) else "pending"
                size = output_path.stat().st_size if already else 0
                videos.append(
                    VideoItem(
                        job_id=None,  # type: ignore[arg-type]
                        position=position,
                        unit_id=lesson.id,
                        chapter_title=chapter.title,
                        chapter_order=chapter.order,
                        lesson_title=lesson.title,
                        lesson_order=lesson.order,
                        duration_seconds=lesson.duration_seconds,
                        output_path=str(output_path),
                        status=status,
                        progress=100.0 if status == "skipped" else 0.0,
                        downloaded_bytes=size if status == "skipped" else 0,
                        total_bytes=size if status == "skipped" else None,
                    )
                )
                position += 1
        if not videos:
            raise ExtractionError(
                "No downloadable videos were found in this course "
                "(its units had no lecture videos, or your account does not "
                "have access to them)"
            )
        folder = (self.settings.out_dir / course_folder_name(outline)).resolve()
        job = Job(
            course_id=outline.course_id,
            course_title=outline.title,
            course_url=(course_input or "").strip(),
            output_dir=str(folder),
            status="queued",
            force=bool(force),
        )
        return await self.repo.create_job(job, videos)

    async def resume(self, job_id: str) -> Job:
        job = await self.repo.get_job(job_id)
        if job is None:
            raise JobNotFoundError("Job not found")
        jid = str(job.id)
        if jid == self._active_job_id or job.status in ("completed", "running"):
            raise JobConflictError(f"Job cannot be resumed in status {job.status}")
        if job.status == "queued" and jid in self._queued_ids:
            raise JobConflictError("Job is already queued")
        await self.repo.reset_job_for_resume(jid, force=bool(job.force))
        updated = await self.repo.get_job(jid)
        if updated is None:
            raise JobNotFoundError("Job not found")
        await self._log(jid, "info", "Job resumed")
        self.events.publish(jid, "job", job_dict(updated))
        self._enqueue(jid)
        return updated

    async def cancel(self, job_id: str) -> Job:
        job = await self.repo.get_job(job_id)
        if job is None:
            raise JobNotFoundError("Job not found")
        jid = str(job.id)
        cancel_event = self._cancel_events.get(jid)
        if cancel_event is not None:
            cancel_event.set()
            await self._log(jid, "warning", "Cancellation requested")
            return await self.repo.get_job(jid) or job
        if job.status in ("queued", "interrupted"):
            await self.repo.update_job(jid, status="canceled", finished_at=utcnow())
            await self._log(jid, "warning", "Job canceled before it started")
            updated = await self.repo.get_job(jid)
            if updated is not None:
                self.events.publish(jid, "job", job_dict(updated))
                return updated
            return job
        raise JobConflictError(f"Cannot cancel job in status {job.status}")

    # ------------------------------------------------------------------ logging/events
    async def _log(
        self,
        job_id: Any,
        level: str,
        message: str,
        *,
        unit_id: int | None = None,
    ) -> None:
        line = await self.repo.add_log(job_id, level, message, unit_id=unit_id)
        if line is not None:
            logger.log(
                logging.WARNING
                if level == "warning"
                else logging.INFO
                if level == "info"
                else logging.ERROR,
                "[job %s] %s",
                str(job_id)[:8],
                message,
            )
            self.events.publish(str(job_id), "log", log_dict(line))

    def _publish_job(self, job: Job) -> None:
        self.events.publish(str(job.id), "job", job_dict(job))

    async def _set_video(self, job: Job, video: VideoItem, **fields: object) -> None:
        now = datetime.now(UTC)
        for key, value in fields.items():
            setattr(video, key, value)
        video.updated_at = now
        await self.repo.update_video(video.id, **fields)
        self.events.publish(str(job.id), "video", video_dict(video))
        self._publish_job(job)

    # ------------------------------------------------------------------ worker
    async def _worker_loop(self) -> None:
        while True:
            job_id = await self._queue.get()
            self._queued_ids.discard(job_id)
            try:
                job = await self.repo.get_job(job_id)
                if job is None or job.status in ("canceled", "completed"):
                    continue
                await self._run_job(job_id)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Job worker crashed for job %s", job_id)
                try:
                    await self.repo.update_job(
                        job_id,
                        status="failed",
                        error="Internal worker error",
                        finished_at=utcnow(),
                    )
                    job = await self.repo.get_job(job_id)
                    if job is not None:
                        self._publish_job(job)
                    await self._log(job_id, "error", "Internal worker error")
                except Exception:
                    logger.exception("Could not record worker failure")
            finally:
                self._queue.task_done()

    async def _run_job(self, job_id: str) -> None:
        job = await self.repo.get_job(job_id)
        if job is None:
            return
        if job.status != "queued":
            return
        cancel_event = asyncio.Event()
        self._cancel_events[job_id] = cancel_event
        self._active_job_id = job_id
        try:
            started_at = job.started_at or utcnow()
            await self.repo.update_job(
                job_id,
                status="running",
                started_at=started_at,
                finished_at=None,
                error=None,
            )
            job.status = "running"
            job.started_at = started_at
            job.finished_at = None
            job.error = None
            self._publish_job(job)
            await self._log(
                job_id,
                "info",
                f"Starting job for «{job.course_title}» — {len(job.videos)} videos",
            )

            try:
                course_ref = parse_course_ref(job.course_url)
            except ExtractionError:
                course_ref = None
            for video in job.videos:
                if cancel_event.is_set():
                    break
                await self._process_video(job, video, cancel_event, course_ref=course_ref)

            finished_at = utcnow()
            if cancel_event.is_set():
                await self.repo.update_job(job_id, status="canceled", finished_at=finished_at)
                job.status = "canceled"
                job.finished_at = finished_at
                await self._log(job_id, "warning", "Job canceled")
            else:
                failed = [v for v in job.videos if v.status == "failed"]
                status = "failed" if failed else "completed"
                error_text = f"{len(failed)} video(s) failed" if failed else None
                await self.repo.update_job(
                    job_id,
                    status=status,
                    finished_at=finished_at,
                    error=error_text,
                )
                job.status = status
                job.finished_at = finished_at
                job.error = error_text
                if failed:
                    await self._log(
                        job_id,
                        "error",
                        f"Job finished with {len(failed)} failed video(s)",
                    )
                else:
                    await self._log(job_id, "info", "Job completed successfully")
            self._publish_job(job)
        finally:
            self._cancel_events.pop(job_id, None)
            if self._active_job_id == job_id:
                self._active_job_id = None

    async def _process_video(
        self,
        job: Job,
        video: VideoItem,
        cancel_event: asyncio.Event,
        *,
        course_ref: Any = None,
    ) -> None:
        jid = str(job.id)
        try:
            if cancel_event.is_set():
                return
            if video.status in ("done", "skipped"):
                return
            output_path = Path(video.output_path)
            work_dir = self.settings.parts_dir / str(video.unit_id)

            if job.force:
                if output_path.exists():
                    try:
                        output_path.unlink()
                    except OSError:
                        pass
                if work_dir.exists():
                    shutil.rmtree(work_dir, ignore_errors=True)
            elif output_path.exists() and output_path.stat().st_size > 0:
                size = output_path.stat().st_size
                await self._set_video(
                    job,
                    video,
                    status="skipped",
                    progress=100.0,
                    downloaded_bytes=size,
                    total_bytes=size,
                    speed_bps=None,
                    error=None,
                    error_code=None,
                )
                return

            await self._set_video(
                job,
                video,
                status="downloading",
                progress=0.0,
                downloaded_bytes=0,
                total_bytes=None,
                speed_bps=None,
                error=None,
                error_code=None,
            )
            await self._log(
                jid,
                "info",
                f"Downloading «{video.lesson_title}»",
                unit_id=video.unit_id,
            )
            try:
                stream = await self.client.fetch_video_url(
                    video.unit_id,
                    course_ref=course_ref,
                )
                if stream.enrolled:
                    await self._log(
                        jid,
                        "info",
                        f"Automatically enrolled in «{job.course_title}»",
                        unit_id=video.unit_id,
                    )

                async def on_progress(update: DownloadProgress) -> None:
                    await self._set_video(
                        job,
                        video,
                        progress=round(update.progress, 2),
                        downloaded_bytes=update.downloaded_bytes,
                        total_bytes=update.total_bytes,
                        speed_bps=update.speed_bps,
                    )

                async def on_log(level: str, message: str) -> None:
                    await self._log(
                        jid,
                        level,
                        f"{video.lesson_title}: {message}",
                        unit_id=video.unit_id,
                    )

                await self.downloader.download(
                    stream=stream,
                    output_path=output_path,
                    work_dir=work_dir,
                    cancel_event=cancel_event,
                    on_progress=on_progress,
                    on_log=on_log,
                )
            except DownloadCancelled:
                await self._set_video(job, video, status="canceled", speed_bps=None)
                await self._log(
                    jid,
                    "warning",
                    f"Canceled «{video.lesson_title}»",
                    unit_id=video.unit_id,
                )
                return
            size = (
                output_path.stat().st_size
                if output_path.exists()
                else int(video.downloaded_bytes or 0)
            )
            await self._set_video(
                job,
                video,
                status="done",
                progress=100.0,
                downloaded_bytes=size,
                total_bytes=size,
                speed_bps=None,
                error=None,
                error_code=None,
            )
            await self._log(
                jid,
                "info",
                f"Finished «{video.lesson_title}» ({human_size(size)})",
                unit_id=video.unit_id,
            )
        except DownloadCancelled:
            await self._set_video(job, video, status="canceled", speed_bps=None)
        except Exception as exc:  # noqa: BLE001 - recorded per video
            message = str(exc) or type(exc).__name__
            code = getattr(exc, "code", None)
            error_code = code if isinstance(code, str) and code else None
            logger.exception("Video failed: %s", video.lesson_title)
            await self._set_video(
                job,
                video,
                status="failed",
                speed_bps=None,
                error=message,
                error_code=error_code,
            )
            await self._log(
                jid,
                "error",
                f"Failed «{video.lesson_title}»: {message}",
                unit_id=video.unit_id,
            )
            if error_code:
                self.events.publish(
                    jid,
                    "alert",
                    {"code": error_code, "message": message},
                )
