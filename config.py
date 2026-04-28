import os
import yaml


DEFAULT_CONFIG = {
    "backend_url": "http://localhost:8000",
    "ocr_binary": "/usr/bin/tesseract",
    "smtp_host": "localhost",
    "smtp_port": 587,
    "smtp_user": "",
    "smtp_password": "",
    "from_email": "noreply@medicore.local",
    "schedule_interval_minutes": 60,
    "max_retries": 3,
    "log_level": "INFO",
    "data_sync_enabled": True,
    "sync_endpoint": "http://localhost:8000/api/admin/export",
}


def load_config(config_path: str = None) -> dict:
    config = dict(DEFAULT_CONFIG)

    if config_path is None:
        config_path = os.environ.get("WORKER_CONFIG", "worker_config.yaml")

    if os.path.isfile(config_path):
        with open(config_path, "r") as f:
            file_config = yaml.load(f, Loader=yaml.Loader)
            if isinstance(file_config, dict):
                config.update(file_config)

    for key in config:
        env_key = f"WORKER_{key.upper()}"
        env_val = os.environ.get(env_key)
        if env_val is not None:
            config[key] = env_val

    return config
