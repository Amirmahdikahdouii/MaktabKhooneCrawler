"""Dict serializers shared by the API and the job manager event stream."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from maktabkhoone_downloader.db.models import Job, LogLine, VideoItem


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def video_dict(video: VideoItem) -> dict[str, Any]:
    return {
        "id": video.id,
        "job_id": str(video.job_id),
        "position": video.position,
        "unit_id": video.unit_id,
        "chapter_title": video.chapter_title,
        "chapter_order": video.chapter_order,
        "lesson_title": video.lesson_title,
        "lesson_order": video.lesson_order,
        "duration_seconds": video.duration_seconds,
        "output_path": video.output_path,
        "status": video.status,
        "progress": round(float(video.progress or 0.0), 2),
        "downloaded_bytes": int(video.downloaded_bytes or 0),
        "total_bytes": video.total_bytes,
        "speed_bps": video.speed_bps,
        "error": video.error,
        "error_code": video.error_code,
        "created_at": _iso(video.created_at),
        "updated_at": _iso(video.updated_at),
    }


def job_dict(job: Job, *, include_videos: bool = False) -> dict[str, Any]:
    videos = job.planned_videos
    total = len(videos)
    done = sum(1 for v in videos if v.status == "done")
    skipped = sum(1 for v in videos if v.status == "skipped")
    failed = sum(1 for v in videos if v.status == "failed")
    canceled = sum(1 for v in videos if v.status == "canceled")
    downloading = sum(1 for v in videos if v.status == "downloading")
    pending = sum(1 for v in videos if v.status == "pending")
    progress = round(sum(float(v.progress or 0.0) for v in videos) / total, 2) if total else 0.0
    downloaded_bytes = sum(int(v.downloaded_bytes or 0) for v in videos)
    total_bytes = sum(int(v.total_bytes or 0) for v in videos)
    known_speeds = [float(v.speed_bps) for v in videos if v.status == "downloading" and v.speed_bps]
    payload: dict[str, Any] = {
        "id": str(job.id),
        "course_id": job.course_id,
        "course_title": job.course_title,
        "course_url": job.course_url,
        "output_dir": job.output_dir,
        "status": job.status,
        "force": bool(job.force),
        "download_video_ids": job.download_video_ids,
        "error": job.error,
        "total_videos": total,
        "downloaded_videos": done,
        "skipped_videos": skipped,
        "failed_videos": failed,
        "canceled_videos": canceled,
        "downloading_videos": downloading,
        "pending_videos": pending,
        "completed_videos": done + skipped,
        "progress": progress,
        "downloaded_bytes": downloaded_bytes,
        "total_bytes": total_bytes or None,
        "speed_bps": sum(known_speeds) if known_speeds else None,
        "created_at": _iso(job.created_at),
        "started_at": _iso(job.started_at),
        "finished_at": _iso(job.finished_at),
        "updated_at": _iso(job.updated_at),
    }
    if include_videos:
        payload["videos"] = [video_dict(video) for video in job.videos]
    return payload


def log_dict(line: LogLine) -> dict[str, Any]:
    return {
        "id": line.id,
        "job_id": str(line.job_id),
        "ts": _iso(line.ts),
        "level": line.level,
        "message": line.message,
        "unit_id": line.unit_id,
    }


def job_detail_dict(job: Job, logs: list[LogLine]) -> dict[str, Any]:
    payload = job_dict(job, include_videos=True)
    payload["logs"] = [log_dict(line) for line in logs]
    return payload
