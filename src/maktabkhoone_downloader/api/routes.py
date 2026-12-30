"""REST and SSE endpoints."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from maktabkhoone_downloader.db.models import Job
from maktabkhoone_downloader.db.repo import JobRepository
from maktabkhoone_downloader.services.errors import (
    AuthError,
    CourseAccessError,
    CourseNotFoundError,
    ExtractionError,
    JobConflictError,
    JobNotFoundError,
    MaktabKhooneError,
    VideoSelectionError,
)
from maktabkhoone_downloader.services.events import EventBus
from maktabkhoone_downloader.services.jobs import JobManager
from maktabkhoone_downloader.services.serialization import job_detail_dict, job_dict

router = APIRouter()


class CreateJobRequest(BaseModel):
    course_url: str = Field(min_length=1, max_length=2048)
    force: bool = False


class StartJobRequest(BaseModel):
    video_ids: list[int] = Field(min_length=1)


def get_manager(request: Request) -> JobManager:
    return request.app.state.manager


def get_repo(request: Request) -> JobRepository:
    return request.app.state.repo


def get_events(request: Request) -> EventBus:
    return request.app.state.events


def _to_error_response(exc: Exception) -> JSONResponse:
    if isinstance(exc, JobNotFoundError):
        status_code = 404
    elif isinstance(exc, AuthError):
        status_code = 401
    elif isinstance(exc, CourseNotFoundError):
        status_code = 404
    elif isinstance(exc, CourseAccessError):
        status_code = 403
    elif isinstance(exc, JobConflictError):
        status_code = 409
    elif isinstance(exc, VideoSelectionError):
        status_code = 422
    elif isinstance(exc, ExtractionError):
        status_code = 400
    elif isinstance(exc, MaktabKhooneError):
        status_code = 502
    else:
        status_code = 500
    content: dict[str, Any] = {
        "detail": str(exc) if isinstance(exc, MaktabKhooneError) else "Unexpected server error"
    }
    code = getattr(exc, "code", None)
    if isinstance(code, str) and code:
        content["code"] = code
    return JSONResponse(status_code=status_code, content=content)


async def _detail(repo: JobRepository, job: Job) -> dict[str, Any]:
    logs = await repo.get_logs(job.id)
    return job_detail_dict(job, logs)


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/jobs")
async def list_jobs(request: Request) -> dict[str, Any]:
    repo = get_repo(request)
    jobs = await repo.list_jobs()
    return {"jobs": [job_dict(job) for job in jobs]}


@router.post("/jobs", response_model=None)
async def create_job(payload: CreateJobRequest, request: Request) -> dict[str, Any] | JSONResponse:
    return await _create_job(payload, request, extract_only=False)


@router.post("/jobs/extract", response_model=None)
async def extract_job(payload: CreateJobRequest, request: Request) -> dict[str, Any] | JSONResponse:
    return await _create_job(payload, request, extract_only=True)


async def _create_job(
    payload: CreateJobRequest, request: Request, *, extract_only: bool
) -> dict[str, Any] | JSONResponse:
    manager = get_manager(request)
    repo = get_repo(request)
    try:
        job, _resumed = await manager.create_or_resume(
            payload.course_url,
            force=payload.force,
            extract_only=extract_only,
        )
    except MaktabKhooneError as exc:
        return _to_error_response(exc)
    refreshed = await repo.get_job(job.id)
    return await _detail(repo, refreshed or job)


@router.post("/jobs/{job_id}/start", response_model=None)
async def start_job(
    job_id: str, payload: StartJobRequest, request: Request
) -> dict[str, Any] | JSONResponse:
    try:
        job = await get_manager(request).start_download(job_id, payload.video_ids)
    except MaktabKhooneError as exc:
        return _to_error_response(exc)
    repo = get_repo(request)
    return await _detail(repo, await repo.get_job(job.id) or job)


@router.get("/jobs/{job_id}")
async def get_job(job_id: str, request: Request) -> dict[str, Any]:
    repo = get_repo(request)
    job = await repo.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return await _detail(repo, job)


@router.get("/jobs/{job_id}/links")
async def export_links(job_id: str, request: Request, video_id: int | None = None) -> JSONResponse:
    try:
        links = await get_manager(request).export_links(job_id, video_id)
    except MaktabKhooneError as exc:
        return _to_error_response(exc)
    return JSONResponse({"videos": links}, headers={"Cache-Control": "no-store"})


@router.delete("/jobs/{job_id}", status_code=204)
async def delete_job(job_id: str, request: Request) -> Response:
    try:
        await get_manager(request).delete(job_id)
    except MaktabKhooneError as exc:
        return _to_error_response(exc)
    return Response(status_code=204)


@router.get("/jobs/{job_id}/events")
async def job_events(job_id: str, request: Request) -> EventSourceResponse:
    repo = get_repo(request)
    events = get_events(request)
    job = await repo.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    jid = str(job.id)

    async def event_source():
        queue = events.subscribe(jid)
        try:
            fresh = await repo.get_job(jid)
            logs = await repo.get_logs(jid)
            if fresh is None:
                return
            yield {
                "event": "snapshot",
                "data": json.dumps(job_detail_dict(fresh, logs), ensure_ascii=False),
            }
            while True:
                item = await queue.get()
                yield {
                    "event": item["event"],
                    "data": json.dumps(item["data"], ensure_ascii=False),
                }
                if item["event"] == "deleted":
                    return
        finally:
            events.unsubscribe(jid, queue)

    return EventSourceResponse(event_source(), ping=15)


@router.post("/jobs/{job_id}/resume")
async def resume_job(job_id: str, request: Request) -> dict[str, Any]:
    manager = get_manager(request)
    repo = get_repo(request)
    try:
        job = await manager.resume(job_id)
    except MaktabKhooneError as exc:
        return _to_error_response(exc)
    refreshed = await repo.get_job(job.id)
    return await _detail(repo, refreshed or job)


@router.post("/jobs/{job_id}/cancel")
async def cancel_job(job_id: str, request: Request) -> dict[str, Any]:
    manager = get_manager(request)
    repo = get_repo(request)
    try:
        job = await manager.cancel(job_id)
    except MaktabKhooneError as exc:
        return _to_error_response(exc)
    refreshed = await repo.get_job(job.id)
    return await _detail(repo, refreshed or job)
