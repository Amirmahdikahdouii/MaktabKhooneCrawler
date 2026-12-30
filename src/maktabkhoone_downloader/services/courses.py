"""Course URL parsing and outline extraction."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import unquote, urlparse

from maktabkhoone_downloader.services.client import MaktabKhooneClient
from maktabkhoone_downloader.services.errors import ExtractionError
from maktabkhoone_downloader.services.models import (
    ChapterOutline,
    CourseOutline,
    CourseRef,
    LessonOutline,
)

MK_SLUG_RE = re.compile(r"-mk(\d+)$", re.IGNORECASE)
BARE_MK_RE = re.compile(r"^mk(\d+)$", re.IGNORECASE)
VIDEO_UNIT_TYPES = {"lecture", "video"}


def parse_course_ref(value: str) -> CourseRef:
    """Accept a full course URL, a slug ending in -mkNNN, or a bare id."""
    text = (value or "").strip()
    if not text:
        raise ExtractionError("Course URL is required")
    if text.isdigit():
        course_id = int(text)
        if course_id <= 0:
            raise ExtractionError("Course id must be positive")
        return CourseRef(slug_id=course_id)
    bare = BARE_MK_RE.match(text)
    if bare:
        return CourseRef(slug_id=int(bare.group(1)))

    parsed = urlparse(text if "://" in text else f"https://{text}")
    path = unquote(parsed.path or "")
    match = re.search(r"/course/([^/]+)/?", path)
    slug = match.group(1) if match else None
    if slug:
        mk = MK_SLUG_RE.search(slug)
        if mk and int(mk.group(1)) > 0:
            return CourseRef(slug_id=int(mk.group(1)), course_slug=slug)
    raise ExtractionError(
        "Could not find a course id in that URL. Expected something like "
        "https://maktabkhooneh.org/course/<slug>-mk<id>/"
    )


def _as_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _as_text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _sort_order(value: Any, fallback: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return fallback


def _is_video_unit(raw_unit: dict[str, Any]) -> bool:
    display = _as_text(raw_unit.get("type_display")).lower()
    if "video" in display or "lecture" in display:
        return True
    unit_type = raw_unit.get("type")
    if isinstance(unit_type, bool):
        return False
    if isinstance(unit_type, (int, float)):
        return int(unit_type) == 1
    if isinstance(unit_type, str):
        normalized = unit_type.strip().lower()
        return normalized in VIDEO_UNIT_TYPES or normalized == "1" or "video" in normalized
    return False


def _unit_duration_seconds(raw_unit: dict[str, Any]) -> int:
    effort = raw_unit.get("student_effort_seconds")
    if isinstance(effort, (int, float)) and not isinstance(effort, bool):
        return max(0, int(effort))
    if raw_unit.get("duration") is not None:
        return parse_duration_seconds(raw_unit.get("duration"))
    minutes = raw_unit.get("effort_time_in_minutes")
    if minutes is not None:
        if isinstance(minutes, (int, float)) and not isinstance(minutes, bool):
            return max(0, int(minutes * 60))
        return parse_duration_seconds(minutes)
    return 0


def parse_duration_seconds(value: Any) -> int:
    if isinstance(value, bool):
        return 0
    if isinstance(value, (int, float)):
        return max(0, int(value))
    if not isinstance(value, str):
        return 0
    text = value.strip().strip("\"'").strip()
    if not text:
        return 0
    parts = text.split(":")
    try:
        numbers = [int(part) for part in parts]
    except ValueError:
        return 0
    if any(number < 0 for number in numbers):
        return 0
    if len(numbers) == 1:
        return numbers[0] * 60
    if len(numbers) == 2:
        return numbers[0] * 60 + numbers[1]
    if len(numbers) == 3:
        return numbers[0] * 3600 + numbers[1] * 60 + numbers[2]
    return 0


def course_to_outline(data: dict[str, Any], *, enrolled: bool = False) -> CourseOutline:
    """Turn a course outline payload into a sorted CourseOutline."""
    course_id = _as_int(data.get("id"), 0)
    if course_id <= 0:
        raise ExtractionError("Course response did not include a valid id")
    title = _as_text(data.get("title")) or f"course-{course_id}"

    chapters: list[ChapterOutline] = []
    skipped_units: list[str] = []
    raw_chapters = data.get("chapters")
    if not isinstance(raw_chapters, list):
        raw_chapters = []
    chapter_entries = [
        (_sort_order(item.get("order"), index), index, item)
        for index, item in enumerate(raw_chapters)
        if isinstance(item, dict)
    ]
    chapter_entries.sort(key=lambda entry: (entry[0], entry[1]))
    for chapter_index, (_raw_order, _index, raw_chapter) in enumerate(chapter_entries):
        chapter_order = chapter_index
        chapter_title = _as_text(raw_chapter.get("title")) or f"Chapter {chapter_index + 1}"
        lessons: list[LessonOutline] = []
        raw_units = raw_chapter.get("units")
        if not isinstance(raw_units, list):
            raw_units = raw_chapter.get("lessons")
        if not isinstance(raw_units, list):
            raw_units = []
        unit_entries = [
            (_sort_order(item.get("order"), index), index, item)
            for index, item in enumerate(raw_units)
            if isinstance(item, dict)
        ]
        unit_entries.sort(key=lambda entry: (entry[0], entry[1]))
        for _unit_order, _unit_index, raw_unit in unit_entries:
            unit_id = _as_int(raw_unit.get("id"), 0)
            if unit_id <= 0:
                continue
            if not _is_video_unit(raw_unit):
                unit_title = _as_text(raw_unit.get("title")) or f"Unit {unit_id}"
                kind = _as_text(raw_unit.get("type_display")) or str(
                    raw_unit.get("type") or "non-video"
                )
                skipped_units.append(f"{unit_title} ({kind})")
                continue
            lessons.append(
                LessonOutline(
                    id=unit_id,
                    title=_as_text(raw_unit.get("title")) or f"Lesson {len(lessons) + 1}",
                    order=len(lessons),
                    duration_seconds=_unit_duration_seconds(raw_unit),
                )
            )
        chapters.append(
            ChapterOutline(
                id=_as_int(raw_chapter.get("id"), 0),
                title=chapter_title,
                order=chapter_order,
                lessons=lessons,
            )
        )
    return CourseOutline(
        course_id=course_id,
        title=title,
        chapters=chapters,
        skipped_units=skipped_units,
        enrolled=enrolled,
    )


async def extract_course(client: MaktabKhooneClient, ref: CourseRef) -> CourseOutline:
    data, enrolled = await client.fetch_course(ref)
    return course_to_outline(data, enrolled=enrolled)
