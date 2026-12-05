"""
Production / local entrypoint: bind 0.0.0.0 and honor PORT.
  python server.py
  PORT=10000 python server.py
"""
from __future__ import annotations

import uvicorn

from config.settings import settings


def main() -> None:
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=False,
    )


if __name__ == "__main__":
    main()
