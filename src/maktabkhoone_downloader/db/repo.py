"""Repository methods for jobs, videos, and logs."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, inspect, select, update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from maktabkhoone_downloader.db.models import Base, Job, LogLine, VideoItem


def _now() -> datetime:
    return datetime.now(UTC)


def _as_uuid(value: uuid.UUID | str) -> uuid.UUID | None:
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (ValueError, AttributeError, TypeError):
        return None


class JobRepository:
    def __init__(
        self,
        engine: AsyncEngine,
        session_factory: async_sessionmaker[AsyncSession],
    ) -> None:
        self.engine = engine
        self.session_factory = session_factory

    async def create_schema(self) -> None:
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            columns = await conn.run_sync(
                lambda sync_conn: {
                    column["name"] for column in inspect(sync_conn).get_columns("videos")
                }
            )
            if "error_code" not in columns:
                await conn.exec_driver_sql("ALTER TABLE videos ADD COLUMN error_code VARCHAR(64)")
            job_columns = await conn.run_sync(
                lambda sync_conn: {
                    column["name"] for column in inspect(sync_conn).get_columns("jobs")
                }
            )
            if "download_video_ids" not in job_columns:
                await conn.exec_driver_sql("ALTER TABLE jobs ADD COLUMN download_video_ids JSON")

    async def mark_interrupted(self) -> None:
        """Mark leftover active jobs as interrupted on app startup."""
        async with self.session_factory() as session:
            await session.execute(
                update(Job)
                .where(Job.status.in_(("queued", "running")))
                .values(status="interrupted", updated_at=_now())
            )
            await session.execute(
                update(VideoItem)
                .where(VideoItem.status.in_(("downloading", "assembling")))
                .values(status="pending", speed_bps=None, updated_at=_now())
            )
            await session.commit()

    async def create_job(self, job: Job, videos: list[VideoItem]) -> Job:
        async with self.session_factory() as session:
            session.add(job)
            await session.flush()
            for video in videos:
                video.job_id = job.id
                session.add(video)
            await session.commit()
            job_id = job.id
        loaded = await self.get_job(job_id)
        assert loaded is not None
        return loaded

    async def get_job(self, job_id: uuid.UUID | str) -> Job | None:
        parsed = _as_uuid(job_id)
        if parsed is None:
            return None
        async with self.session_factory() as session:
            result = await session.execute(select(Job).where(Job.id == parsed))
            return result.scalar_one_or_none()

    async def list_jobs(self, limit: int = 100) -> list[Job]:
        async with self.session_factory() as session:
            result = await session.execute(select(Job).order_by(Job.created_at.desc()).limit(limit))
            return list(result.scalars().all())

    async def find_job_for_course(self, course_id: int, *, include_completed: bool) -> Job | None:
        query = select(Job).where(Job.course_id == course_id)
        if not include_completed:
            query = query.where(Job.status != "completed")
        async with self.session_factory() as session:
            result = await session.execute(query.order_by(Job.created_at.desc()).limit(1))
            return result.scalar_one_or_none()

    async def get_logs(self, job_id: uuid.UUID | str, limit: int = 500) -> list[LogLine]:
        parsed = _as_uuid(job_id)
        if parsed is None:
            return []
        async with self.session_factory() as session:
            result = await session.execute(
                select(LogLine)
                .where(LogLine.job_id == parsed)
                .order_by(LogLine.id.desc())
                .limit(limit)
            )
            lines = list(result.scalars().all())
        lines.reverse()
        return lines

    async def delete_job(self, job_id: uuid.UUID) -> None:
        async with self.session_factory() as session:
            await session.execute(delete(LogLine).where(LogLine.job_id == job_id))
            await session.execute(delete(VideoItem).where(VideoItem.job_id == job_id))
            await session.execute(delete(Job).where(Job.id == job_id))
            await session.commit()

    async def add_log(
        self,
        job_id: uuid.UUID | str,
        level: str,
        message: str,
        unit_id: int | None = None,
    ) -> LogLine | None:
        parsed = _as_uuid(job_id)
        if parsed is None:
            return None
        line = LogLine(
            job_id=parsed,
            level=level,
            message=message,
            unit_id=unit_id,
            ts=_now(),
        )
        async with self.session_factory() as session:
            session.add(line)
            await session.commit()
            await session.refresh(line)
        return line

    async def update_job(self, job_id: uuid.UUID | str, **fields: object) -> None:
        parsed = _as_uuid(job_id)
        if parsed is None:
            return
        fields.setdefault("updated_at", _now())
        async with self.session_factory() as session:
            await session.execute(update(Job).where(Job.id == parsed).values(**fields))
            await session.commit()

    async def update_video(self, video_id: int, **fields: object) -> None:
        fields.setdefault("updated_at", _now())
        async with self.session_factory() as session:
            await session.execute(
                update(VideoItem).where(VideoItem.id == video_id).values(**fields)
            )
            await session.commit()

    async def queue_job(self, job: Job, *, video_ids: list[int] | None = None) -> None:
        now = _now()
        resettable = ["downloading", "assembling", "failed", "canceled"]
        if job.force:
            resettable.append("skipped")
        job_fields = dict(status="queued", error=None, finished_at=None, updated_at=now)
        if video_ids is not None:
            job_fields.update(download_video_ids=video_ids, started_at=None)
            if job.force:
                resettable.append("done")
        selected = video_ids if video_ids is not None else job.download_video_ids
        reset = update(VideoItem).where(
            VideoItem.job_id == job.id, VideoItem.status.in_(resettable)
        )
        if selected is not None:
            reset = reset.where(VideoItem.id.in_(selected))
        async with self.session_factory() as session:
            await session.execute(update(Job).where(Job.id == job.id).values(**job_fields))
            await session.execute(
                reset.values(
                    status="pending",
                    speed_bps=None,
                    error=None,
                    error_code=None,
                    progress=0.0,
                    downloaded_bytes=0,
                    total_bytes=None,
                    updated_at=now,
                )
            )
            await session.commit()
