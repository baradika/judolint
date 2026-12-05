"""Standalone background worker entrypoint: ``python -m judolint.worker``."""

from __future__ import annotations

import logging
import signal
import threading

from .config import get_settings
from .db import configure_database, init_db
from .jobs.worker import JobWorker
from .services import Services


def main() -> None:
    settings = get_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    configure_database(settings.database_url)
    init_db()

    services = Services(settings)
    worker = JobWorker(services, settings)
    recovered = worker.recover_interrupted()
    if recovered:
        logging.getLogger("judolint.worker").info("memulihkan %s job", recovered)

    stop = threading.Event()

    def handle_signal(signum, frame):  # noqa: ANN001
        stop.set()

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    worker.start()
    logging.getLogger("judolint.worker").info("worker berjalan, tekan Ctrl+C untuk berhenti")
    try:
        while not stop.wait(1.0):
            pass
    finally:
        worker.stop()
        services.close()


if __name__ == "__main__":
    main()
