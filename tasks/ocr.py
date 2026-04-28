import os
import subprocess
import time
import json
import logging
import urllib.request

logger = logging.getLogger("medicore-worker.ocr")


def process_ocr_queue(config: dict):
    backend_url = config["backend_url"]
    ocr_binary = config.get("ocr_binary", "/usr/bin/tesseract")
    poll_interval = int(config.get("ocr_poll_interval", 15))

    while True:
        try:
            req = urllib.request.Request(
                f"{backend_url}/api/documents?pending_ocr=true",
                headers={"Authorization": f"Bearer {config.get('worker_token', '')}"},
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read())
                documents = data.get("documents", [])

            for doc in documents:
                process_document(doc, config, ocr_binary, backend_url)

        except Exception as e:
            logger.error("OCR queue poll failed: %s", e)

        time.sleep(poll_interval)


def process_document(doc: dict, config: dict, ocr_binary: str, backend_url: str):
    file_path = doc.get("file_path", "")
    doc_id = doc.get("id")

    if not file_path or not os.path.isfile(file_path):
        logger.warning("OCR: file not found for document %s: %s", doc_id, file_path)
        return

    try:
        output_path = file_path.rsplit(".", 1)[0] + "_ocr.txt"

        result = subprocess.run(
            [ocr_binary, file_path, output_path, "-l", "eng", "--psm", "3"],
            capture_output=True,
            text=True,
            timeout=120,
        )

        if result.returncode != 0:
            logger.error("OCR failed for %s: %s", doc_id, result.stderr)
            return

        if os.path.isfile(output_path + ".txt"):
            actual_path = output_path + ".txt"
        elif os.path.isfile(output_path):
            actual_path = output_path
        else:
            logger.error("OCR output not found for %s", doc_id)
            return

        with open(actual_path, "r") as f:
            ocr_text = f.read()

        update_data = json.dumps({"ocr_text": ocr_text, "status": "ocr_complete"}).encode()
        update_req = urllib.request.Request(
            f"{backend_url}/api/documents/{doc_id}/ocr",
            data=update_data,
            headers={
                "Authorization": f"Bearer {config.get('worker_token', '')}",
                "Content-Type": "application/json",
            },
            method="PUT",
        )
        urllib.request.urlopen(update_req, timeout=10)
        logger.info("OCR complete for document %s", doc_id)

    except subprocess.TimeoutExpired:
        logger.error("OCR timed out for document %s", doc_id)
    except Exception as e:
        logger.error("OCR processing error for %s: %s", doc_id, e)
