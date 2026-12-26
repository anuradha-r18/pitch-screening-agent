"""Worker loop + periodic scheduler. Run embedded in the API (EMBEDDED_WORKER=true) or standalone:

    python -m app.worker
"""
from __future__ import annotations

import logging
import threading
import time

from app.core.config import settings

log = logging.getLogger(__name__)
_stop = threading.Event()


def _worker_loop(n: int) -> None:
    from app.worker.queue import run_one

    log.info("job worker %d started", n)
    while not _stop.is_set():
        try:
            if not run_one():
                _stop.wait(settings.WORKER_POLL_SECONDS)
        except Exception:  # noqa: BLE001 - keep the loop alive (DB blips etc.)
            log.exception("worker loop error")
            _stop.wait(5)


def _scheduler_loop() -> None:
    from app.services.pipeline import check_response_timeouts

    log.info("scheduler started (every %.0fs)", settings.SCHEDULER_INTERVAL_SECONDS)
    while not _stop.is_set():
        try:
            check_response_timeouts()
        except Exception:  # noqa: BLE001
            log.exception("scheduler error")
        _stop.wait(settings.SCHEDULER_INTERVAL_SECONDS)


def start_background(threads: int | None = None) -> list[threading.Thread]:
    import app.services.pipeline  # noqa: F401  (registers job handlers)

    _stop.clear()
    ts = [threading.Thread(target=_worker_loop, args=(i,), daemon=True, name=f"worker-{i}") for i in range(threads or settings.WORKER_THREADS)]
    ts.append(threading.Thread(target=_scheduler_loop, daemon=True, name="scheduler"))
    for t in ts:
        t.start()
    return ts


def stop_background() -> None:
    _stop.set()


def main() -> None:
    from app.core.logging import setup_logging

    setup_logging()
    start_background()
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        stop_background()
