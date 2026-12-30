import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOTION_ASSET = ROOT / "frontend" / "public" / "guides" / "copy-course-link.mp4"


def test_link_copy_motion_asset_is_playable_16_9_and_silent():
    assert MOTION_ASSET.is_file()
    assert MOTION_ASSET.stat().st_size > 50_000
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,codec_name,width,height",
            "-show_entries",
            "format=duration",
            "-of",
            "json",
            str(MOTION_ASSET),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    info = json.loads(result.stdout)
    streams = info["streams"]
    video_streams = [stream for stream in streams if stream["codec_type"] == "video"]
    audio_streams = [stream for stream in streams if stream["codec_type"] == "audio"]
    assert len(video_streams) == 1
    assert video_streams[0]["codec_name"] == "h264"
    assert video_streams[0]["width"] == 1280
    assert video_streams[0]["height"] == 720
    assert not audio_streams
    duration = float(info["format"]["duration"])
    assert 10.0 <= duration <= 15.0
