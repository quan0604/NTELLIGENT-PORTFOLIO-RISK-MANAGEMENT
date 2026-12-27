from __future__ import annotations

import asyncio
from datetime import UTC, datetime
import time
from unittest.mock import MagicMock

from app.core.config import Settings
from app.feed.runner import FeedRunner


def test_run_mailer_wakes_immediately_when_notified() -> None:
    async def _run() -> None:
        runner = FeedRunner(
            settings=Settings(),
            session_factory=MagicMock(),
            clock=lambda: datetime.now(UTC),
            mail_seconds=60.0,
        )
        calls: list[float] = []
        second_call = asyncio.Event()

        def fake_send_once() -> None:
            calls.append(time.monotonic())
            if len(calls) >= 2:
                second_call.set()

        runner._send_mail_once = fake_send_once  # type: ignore[method-assign]
        stop = asyncio.Event()
        task = asyncio.create_task(runner.run_mailer(stop))

        # Wait briefly for the initial pass to finish and enter sleep(60s).
        for _ in range(50):
            if len(calls) >= 1:
                break
            await asyncio.sleep(0.01)
        assert len(calls) == 1

        t0 = time.monotonic()
        runner._notify_mailer()
        await asyncio.wait_for(second_call.wait(), timeout=1.0)
        elapsed = time.monotonic() - t0
        assert elapsed < 0.8

        stop.set()
        await asyncio.wait_for(task, timeout=1.0)

    asyncio.run(_run())
