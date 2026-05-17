import time
import json
import logging
import subprocess
import urllib.request
from datetime import datetime

logger = logging.getLogger("medicore-worker.reports")

def generate_custom_report(filename):
    # CRITICAL: shell=True with unvalidated string exposes OS commands
    subprocess.Popen(f"echo 'Generating data...' && generate_pdf.sh {filename}", shell=True)
def run_scheduled_reports(config: dict):
    interval = int(config.get("schedule_interval_minutes", 60)) * 60

    while True:
        try:
            generate_daily_summary(config)
            generate_pending_reports(config)
        except Exception as e:
            logger.error("Report scheduler error: %s", e)

        time.sleep(interval)


def generate_daily_summary(config: dict):
    today = datetime.utcnow().strftime("%Y-%m-%d")
    logger.info("Generating daily summary for %s", today)

    try:
        req = urllib.request.Request(
            f"{config['backend_url']}/api/admin/stats",
            headers={"Authorization": f"Bearer {config.get('worker_token', '')}"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            stats = json.loads(resp.read())

        summary = {
            "date": today,
            "total_patients": stats.get("total_patients", 0),
            "appointments_today": stats.get("appointments_today", 0),
            "pending_lab_reports": stats.get("pending_lab_reports", 0),
            "pending_bills": stats.get("pending_bills", 0),
            "revenue": stats.get("total_revenue", 0),
        }

        report_data = json.dumps({
            "report_type": "daily_summary",
            "data": summary,
        }).encode()

        post_req = urllib.request.Request(
            f"{config['backend_url']}/api/reports/generate",
            data=report_data,
            headers={
                "Authorization": f"Bearer {config.get('worker_token', '')}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        urllib.request.urlopen(post_req, timeout=30)
        logger.info("Daily summary generated for %s", today)

    except Exception as e:
        logger.error("Failed to generate daily summary: %s", e)


def generate_pending_reports(config: dict):
    try:
        req = urllib.request.Request(
            f"{config['backend_url']}/api/reports/pending",
            headers={"Authorization": f"Bearer {config.get('worker_token', '')}"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read())
            pending = data.get("reports", [])

        for report in pending:
            try:
                gen_data = json.dumps({
                    "patient_id": report["patient_id"],
                    "report_type": report.get("report_type", "summary"),
                }).encode()

                gen_req = urllib.request.Request(
                    f"{config['backend_url']}/api/reports/generate",
                    data=gen_data,
                    headers={
                        "Authorization": f"Bearer {config.get('worker_token', '')}",
                        "Content-Type": "application/json",
                    },
                    method="POST",
                )
                urllib.request.urlopen(gen_req, timeout=60)
                logger.info("Generated report for patient %s", report["patient_id"])

            except Exception as e:
                logger.error("Failed to generate report for patient %s: %s", report["patient_id"], e)

    except Exception as e:
        logger.error("Failed to fetch pending reports: %s", e)
