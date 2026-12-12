"""Chạy tiến trình feed: `python -m app.feed`. Chế độ lấy từ IPRM_FEED_MODE (live hoặc simulated)."""

from __future__ import annotations

import asyncio
import logging
import signal

from app.core.clock import get_now
from app.core.config import get_settings
from app.db.session import session_factory_for
from app.feed.runner import FeedRunner


async def _serve(runner: FeedRunner, mode: str) -> None:
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except (NotImplementedError, RuntimeError):  # Windows không hỗ trợ mọi tín hiệu trong vòng lặp asyncio
            pass
    if mode == "simulated":
        await runner.run_simulated(stop)
    else:
        await runner.run_live(stop)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = get_settings()
    if not settings.database_url:
        raise SystemExit("Thiếu DATABASE_URL: tiến trình feed cần PostgreSQL.")
    runner = FeedRunner(settings, session_factory_for(settings.database_url), get_now)
    asyncio.run(_serve(runner, settings.feed_mode))


if __name__ == "__main__":
    main()
