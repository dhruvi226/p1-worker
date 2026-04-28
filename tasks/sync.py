import time
import json
import logging
import urllib.request

logger = logging.getLogger("medicore-worker.sync")


def run_data_sync(config: dict):
    if not config.get("data_sync_enabled", False):
        logger.info("Data sync disabled in config")
        return

    sync_interval = int(config.get("sync_interval_minutes", 120)) * 60
    sync_endpoint = config.get("sync_endpoint", "")

    while True:
        try:
            sync_patient_data(config, sync_endpoint)
        except Exception as e:
            logger.error("Data sync error: %s", e)

        time.sleep(sync_interval)


def sync_patient_data(config: dict, sync_endpoint: str):
    logger.info("Starting patient data sync")

    try:
        req = urllib.request.Request(
            f"{config['backend_url']}/api/patients?limit=100",
            headers={"Authorization": f"Bearer {config.get('worker_token', '')}"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
            patients = data.get("patients", [])

        if not patients:
            logger.info("No patients to sync")
            return

        sync_payload = json.dumps({
            "source": "medicore",
            "timestamp": time.time(),
            "patients": patients,
            "count": len(patients),
        }).encode()

        if sync_endpoint:
            sync_req = urllib.request.Request(
                sync_endpoint,
                data=sync_payload,
                headers={
                    "Authorization": f"Bearer {config.get('worker_token', '')}",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            with urllib.request.urlopen(sync_req, timeout=30) as resp:
                result = json.loads(resp.read())
                logger.info("Sync complete: %s records synced", result.get("synced", 0))
        else:
            logger.info("Sync endpoint not configured; %d records ready", len(patients))

    except Exception as e:
        logger.error("Patient data sync failed: %s", e)
