"""Plain data models passed between services."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


@dataclass(frozen=True)
class CourseRef:
    slug_id: int
    course_slug: str | None = None


@dataclass(frozen=True)
class LessonOutline:
    id: int
    title: str
    order: int
    duration_seconds: int


@dataclass(frozen=True)
class ChapterOutline:
    id: int
    title: str
    order: int
    lessons: list[LessonOutline] = field(default_factory=list)


@dataclass(frozen=True)
class CourseOutline:
    course_id: int
    title: str
    chapters: list[ChapterOutline] = field(default_factory=list)
    skipped_units: list[str] = field(default_factory=list)
    enrolled: bool = False

    @property
    def videos(self) -> list[tuple[int, LessonOutline]]:
        """Every lecture video, paired with its chapter order."""
        result: list[tuple[int, LessonOutline]] = []
        for chapter in self.chapters:
            for lesson in chapter.lessons:
                result.append((chapter.order, lesson))
        return result


@dataclass(frozen=True)
class StreamInfo:
    kind: Literal["file", "hls", "dash"]
    url: str
    fallback_urls: tuple[str, ...] = ()
    enrolled: bool = False


@dataclass(frozen=True)
class DownloadProgress:
    progress: float
    downloaded_bytes: int
    total_bytes: int | None
    speed_bps: float | None
