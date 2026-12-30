"""Output folder layout and filesystem-safe naming."""

from __future__ import annotations

import re
from pathlib import Path

from maktabkhoone_downloader.services.models import ChapterOutline, CourseOutline, LessonOutline

INVALID_CHARS_RE = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
WHITESPACE_RE = re.compile(r"\s+")
MAX_COMPONENT_LENGTH = 110


def sanitize_component(name: str, fallback: str) -> str:
    """Make a single path component safe while preserving Persian text."""
    text = INVALID_CHARS_RE.sub(" ", name or "")
    text = WHITESPACE_RE.sub(" ", text).strip().strip(".").strip()
    if not text:
        text = fallback
    if len(text) > MAX_COMPONENT_LENGTH:
        text = text[:MAX_COMPONENT_LENGTH].rstrip()
    return text or fallback


def course_folder_name(course: CourseOutline) -> str:
    title = sanitize_component(course.title, f"course-{course.course_id}")
    return f"{title} ({course.course_id})"


def chapter_folder_name(chapter: ChapterOutline) -> str:
    title = sanitize_component(chapter.title, f"chapter-{chapter.id}")
    return f"{chapter.order + 1:02d} - {title}"


def lesson_file_name(lesson: LessonOutline) -> str:
    title = sanitize_component(lesson.title, f"lesson-{lesson.id}")
    return f"{lesson.order + 1:02d} - {title}.mp4"


def lesson_output_path(
    out_dir: Path, course: CourseOutline, chapter: ChapterOutline, lesson: LessonOutline
) -> Path:
    return (
        out_dir
        / course_folder_name(course)
        / chapter_folder_name(chapter)
        / lesson_file_name(lesson)
    )
