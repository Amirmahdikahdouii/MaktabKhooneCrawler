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
    StreamError,
    VideoSelectionError,
)
from maktabkhoone_downloader.services.events import EventBus
from maktabkhoone_downloader.services.layout import course_folder_name, lesson_output_path
from maktabkhoone_downloader.services.models import CourseOutline, CourseRef, DownloadProgress
from maktabkhoone_downloader.services.serialization import (
    job_detail_dict,
    job_dict,
    log_dict,
    video_dict,
)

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
        self._transition_lock = asyncio.Lock()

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
        extract_only: bool = False,
    ) -> tuple[Job, bool]:
        ref = parse_course_ref(course_input)
        async with self._create_lock:
            async with self._transition_lock:
                existing = await self.repo.find_job_for_course(
                    ref.slug_id, include_completed=extract_only
                )
                if existing is not None:
                    if existing.status == "ready" and not extract_only:
                        raise JobConflictError("Select videos before starting this course")
                    if force and not existing.force and not self._is_active(existing):
                        await self.repo.update_job(existing.id, force=True)
                        existing.force = True
                    if not extract_only and existing.status in (
                        "interrupted",
                        "failed",
                        "canceled",
                    ):
                        return await self._queue_job(existing), True
                    return existing, False
            outline = await extract_course(self.client, ref)
            async with self._transition_lock:
                job = await self._save_course(outline, course_input, force, extract_only)
            return job, False

    async def _save_course(
        self, outline: CourseOutline, course_input: str, force: bool, extract_only: bool
    ) -> Job:
        job = await self._create_job_from_outline(
            outline,
            course_input=course_input,
            force=force,
            status="ready" if extract_only else "queued",
        )
        skipped = sum(1 for v in job.videos if v.status == "skipped")
        if outline.enrolled:
            await self._log_auto_enrollment(job)
        action = "Extracted" if extract_only else "Queued"
        message = f"{action} course «{outline.title}» — {len(job.videos)} videos"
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
        if not extract_only:
            self._enqueue(str(job.id))
        return job

    async def _create_job_from_outline(
        self,
        outline: CourseOutline,
        *,
        course_input: str,
        force: bool,
        status: str,
    ) -> Job:
        videos: list[VideoItem] = []
        position = 0
        for chapter in outline.chapters:
            for lesson in chapter.lessons:
                output_path = lesson_output_path(
                    self.settings.out_dir, outline, chapter, lesson
                ).resolve()
                already = output_path.exists() and output_path.stat().st_size > 0
                video_status = "skipped" if (already and not force) else "pending"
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
                        status=video_status,
                        progress=100.0 if video_status == "skipped" else 0.0,
                        downloaded_bytes=size if video_status == "skipped" else 0,
                        total_bytes=size if video_status == "skipped" else None,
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
            status=status,
            force=bool(force),
        )
        return await self.repo.create_job(job, videos)

    async def _require_job(self, job_id: str) -> Job:
        job = await self.repo.get_job(job_id)
        if job is None:
            raise JobNotFoundError("Job not found")
        return job

    def _is_active(self, job: Job) -> bool:
        return str(job.id) == self._active_job_id or job.status in ("queued", "running")

    async def start_download(self, job_id: str, video_ids: list[int]) -> Job:
        async with self._transition_lock:
            job = await self._require_job(job_id)
            if self._is_active(job):
                raise JobConflictError("Job is already queued or running")
            selected = set(video_ids)
            if (
                not selected
                or len(selected) != len(video_ids)
                or not selected.issubset({v.id for v in job.videos})
            ):
                raise VideoSelectionError("Select one or more distinct videos from this course")
            return await self._queue_job(job, video_ids)

    async def export_links(self, job_id: str, video_id: int | None) -> dict[str, Any]:
        job = await self._require_job(job_id)
        videos = [video for video in job.videos if video_id is None or video.id == video_id]
        if not videos:
            raise JobNotFoundError("Video not found in this course")
        links = []
        unavailable = []
        for video in videos:
            try:
                stream = await self.client.fetch_video_url(video.unit_id)
            except StreamError as exc:
                if video_id is not None:
                    raise
                unavailable.append({"id": video.id, "title": video.lesson_title, "error": str(exc)})
                continue
            links.append(
                {
                    "id": video.id,
                    "title": video.lesson_title,
                    "chapter": video.chapter_title,
                    "kind": stream.kind,
                    "url": stream.url,
                }
            )
        result = {"videos": links}
        if unavailable:
            result["unavailable"] = unavailable
        return result

    async def resume(self, job_id: str) -> Job:
        async with self._transition_lock:
            job = await self._require_job(job_id)
            if self._is_active(job) or job.status not in (
                "interrupted",
                "failed",
                "canceled",
            ):
                raise JobConflictError(f"Job cannot be resumed in status {job.status}")
            return await self._queue_job(job)

    async def delete(self, job_id: str) -> None:
        async with self._transition_lock:
            job = await self._require_job(job_id)
            if self._is_active(job):
                raise JobConflictError("Cancel the download before removing the course")
            await self.repo.delete_job(job.id)
            self.events.publish(str(job.id), "deleted", {"id": str(job.id)})

    async def _queue_job(self, job: Job, video_ids: list[int] | None = None) -> Job:
        jid = str(job.id)
        await self.repo.queue_job(job, video_ids=video_ids)
        updated = await self._require_job(jid)
        message = "Job resumed" if video_ids is None else f"Queued {len(video_ids)} selected videos"
        await self._log(jid, "info", message)
        logs = await self.repo.get_logs(jid)
        self.events.publish(jid, "snapshot", job_detail_dict(updated, logs))
        self._enqueue(jid)
        return updated

    async def cancel(self, job_id: str) -> Job:
        async with self._transition_lock:
            return await self._cancel(await self._require_job(job_id))

    async def _cancel(self, job: Job) -> Job:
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

    async def _log_auto_enrollment(self, job: Job, *, unit_id: int | None = None) -> None:
        await self._log(
            job.id,
            "info",
            f"Automatically enrolled in «{job.course_title}»",
            unit_id=unit_id,
        )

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
            try:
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
        cancel_event = asyncio.Event()
        try:
            async with self._transition_lock:
                self._queued_ids.discard(job_id)
                job = await self.repo.get_job(job_id)
                if job is None or job.status != "queued":
                    return
                self._cancel_events[job_id] = cancel_event
                self._active_job_id = job_id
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
            planned_videos = job.planned_videos
            await self._log(
                job_id,
                "info",
                f"Starting job for «{job.course_title}» — {len(planned_videos)} videos",
            )

            try:
                course_ref = parse_course_ref(job.course_url)
            except ExtractionError:
                course_ref = None
            for video in planned_videos:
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
                failed = [v for v in planned_videos if v.status == "failed"]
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
        course_ref: CourseRef | None = None,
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
                    await self._log_auto_enrollment(job, unit_id=video.unit_id)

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
