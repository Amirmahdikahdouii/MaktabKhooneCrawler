"""Entry point for `uv run maktabkhoone-web`."""

from __future__ import annotations

import uvicorn

from maktabkhoone_downloader.config import Settings


def main() -> None:
    settings = Settings()
    url = f"http://{settings.host}:{settings.port}"
    print(f"\n  MaktabKhoone Downloader web UI: {url}\n")
    uvicorn.run(
        "maktabkhoone_downloader.api.app:app",
        host=settings.host,
        port=settings.port,
        reload=False,
        log_level="info",
    )


if __name__ == "__main__":
    main()
