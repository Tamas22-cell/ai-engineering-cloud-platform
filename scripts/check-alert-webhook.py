"""Validate an operator-provided webhook URL file without network requests or printing it."""
import os
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]


def validate(path):
    if not path or not Path(path).is_absolute():
        raise ValueError("An absolute secret file path is required")
    source = Path(path).resolve(strict=True)
    if source.is_relative_to(ROOT) or not source.is_file():
        raise ValueError("Use a regular file outside the repository")
    with source.open("rb") as stream:
        raw = stream.read(4097)
    if len(raw) > 4096:
        raise ValueError("Webhook file exceeds size limit")
    value = raw.decode("utf-8").strip()
    if not value or any(c.isspace() or ord(c) < 33 or ord(c) == 127 for c in value) or "\\" in value:
        raise ValueError("Invalid webhook URL characters")
    url = urlsplit(value)
    if url.scheme != "https" or not url.hostname or url.username is not None or url.password is not None or url.fragment:
        raise ValueError("An HTTPS URL without userinfo or fragment is required")
    _ = url.port
    return True


if __name__ == "__main__":
    try:
        validate(os.getenv("ALERTMANAGER_WEBHOOK_URL_FILE"))
    except (OSError, ValueError):
        raise SystemExit("Webhook preflight refused: use a readable external file containing one HTTPS URL without userinfo or fragment.") from None
    print("Webhook URL file preflight passed. No request was sent; destination approval and delivery are not verified.")
