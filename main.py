import sys
import time
import logging
import threading
from config import load_config
from tasks.ocr import process_ocr_queue
from tasks.email_sender import start_email_worker
from tasks.reports import run_scheduled_reports
from tasks.sync import run_data_sync

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger("medicore-worker")


def main():
    config = load_config()
    logger.info("MediCore Worker starting with config: backend_url=%s", config["backend_url"])

    workers = [
        ("OCR Processor", lambda: process_ocr_queue(config)),
        ("Email Worker", lambda: start_email_worker(config)),
        ("Report Scheduler", lambda: run_scheduled_reports(config)),
        ("Data Sync", lambda: run_data_sync(config)),
    ]

    threads = []
    for name, target in workers:
        t = threading.Thread(target=target, name=name, daemon=True)
        t.start()
        threads.append(t)
        logger.info("Started worker: %s", name)

    try:
        while True:
            alive = sum(1 for t in threads if t.is_alive())
            logger.debug("Active workers: %d/%d", alive, len(threads))
            time.sleep(30)
    except KeyboardInterrupt:
        logger.info("Shutting down workers...")
        sys.exit(0)


if __name__ == "__main__":
    main()
