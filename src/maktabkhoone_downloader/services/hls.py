"""Parsing helpers for the site's HLS (m3u8) playlists."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from urllib.parse import urljoin

ATTR_RE = re.compile(r'([A-Z0-9-]+)=("[^"]*"|[^,]*)')
RESOLUTION_RE = re.compile(r"^(\d+)x(\d+)$")


class HlsError(Exception):
    """Raised when a playlist cannot be understood."""


@dataclass(frozen=True)
class HlsVariant:
    url: str
    bandwidth: int
    width: int | None = None
    height: int | None = None


@dataclass(frozen=True)
class HlsKey:
    method: str
    uri: str | None = None
    iv: str | None = None


@dataclass(frozen=True)
class HlsSegment:
    url: str
    duration: float


@dataclass(frozen=True)
class MediaPlaylist:
    segments: list[HlsSegment] = field(default_factory=list)
    key: HlsKey | None = None
    total_duration: float = 0.0


def _parse_attrs(payload: str) -> dict[str, str]:
    attrs: dict[str, str] = {}
    for match in ATTR_RE.finditer(payload):
        key = match.group(1).upper()
        value = match.group(2).strip()
        if len(value) >= 2 and value[0] == '"' and value[-1] == '"':
            value = value[1:-1]
        attrs[key] = value
    return attrs


def is_master_playlist(text: str) -> bool:
    return "#EXT-X-STREAM-INF" in text


def parse_master_playlist(text: str, base_url: str) -> list[HlsVariant]:
    lines = [line.strip() for line in text.splitlines()]
    variants: list[HlsVariant] = []
    for index, line in enumerate(lines):
        if not line.startswith("#EXT-X-STREAM-INF:"):
            continue
        attrs = _parse_attrs(line.split(":", 1)[1])
        uri = ""
        for next_line in lines[index + 1 :]:
            if not next_line:
                continue
            if next_line.startswith("#"):
                continue
            uri = next_line
            break
        if not uri:
            continue
        try:
            bandwidth = int(attrs.get("BANDWIDTH", "0"))
        except ValueError:
            bandwidth = 0
        width = height = None
        resolution = attrs.get("RESOLUTION")
        if resolution:
            match = RESOLUTION_RE.match(resolution)
            if match:
                width, height = int(match.group(1)), int(match.group(2))
        variants.append(
            HlsVariant(
                url=urljoin(base_url, uri),
                bandwidth=bandwidth,
                width=width,
                height=height,
            )
        )
    return variants


def pick_best_variant(variants: list[HlsVariant]) -> HlsVariant:
    if not variants:
        raise HlsError("Master playlist contains no variants")
    return max(
        variants,
        key=lambda item: (item.height or 0, item.width or 0, item.bandwidth),
    )


def parse_media_playlist(text: str, base_url: str) -> MediaPlaylist:
    if "#EXT-X-MAP" in text:
        raise HlsError("fMP4 HLS playlists with EXT-X-MAP are not supported")
    key: HlsKey | None = None
    segments: list[HlsSegment] = []
    current_duration: float | None = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("#EXT-X-KEY:"):
            attrs = _parse_attrs(line.split(":", 1)[1])
            method = attrs.get("METHOD", "").upper()
            uri = attrs.get("URI")
            iv = attrs.get("IV")
            key = HlsKey(
                method=method,
                uri=urljoin(base_url, uri) if uri else None,
                iv=iv,
            )
        elif line.startswith("#EXTINF:"):
            value = line.split(":", 1)[1].split(",", 1)[0].strip()
            try:
                current_duration = float(value)
            except ValueError:
                current_duration = 0.0
        elif line.startswith("#"):
            continue
        else:
            segments.append(
                HlsSegment(
                    url=urljoin(base_url, line),
                    duration=current_duration or 0.0,
                )
            )
            current_duration = None
    if not segments:
        raise HlsError("Media playlist contains no segments")
    return MediaPlaylist(
        segments=segments,
        key=key,
        total_duration=sum(segment.duration for segment in segments),
    )


def build_local_playlist(
    segments: list[tuple[str, float]],
    key: HlsKey | None,
) -> str:
    """Build a playlist that points ffmpeg at locally downloaded segments."""
    longest = max((duration for _, duration in segments), default=10.0)
    lines = [
        "#EXTM3U",
        "#EXT-X-VERSION:3",
        f"#EXT-X-TARGETDURATION:{max(1, math.ceil(longest))}",
        "#EXT-X-MEDIA-SEQUENCE:0",
        "#EXT-X-PLAYLIST-TYPE:VOD",
    ]
    if key and key.method and key.method != "NONE":
        if key.method != "AES-128":
            raise HlsError(f"Unsupported HLS encryption method: {key.method}")
        key_line = '#EXT-X-KEY:METHOD=AES-128,URI="enc.key"'
        if key.iv:
            key_line += f",IV={key.iv}"
        lines.append(key_line)
    for name, duration in segments:
        lines.append(f"#EXTINF:{duration:.6f},")
        lines.append(name)
    lines.append("#EXT-X-ENDLIST")
    return "\n".join(lines) + "\n"
