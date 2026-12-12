import logging
from backend.privacy.pii_detector import PIIDetector
from backend.privacy.secure_logger import SecureLogger


def test_email_detection():
    assert PIIDetector().detect("test@example.com")[0]["type"] == "EMAIL"


def test_phone_detection():
    assert PIIDetector().detect("+36 30 123 4567")[0]["type"] == "PHONE"


def test_ip_detection():
    assert PIIDetector().detect("192.168.1.1")[0]["type"] == "IP_ADDRESS"


def test_api_key_detection():
    assert PIIDetector().detect("sk-test123456789012345678901234567890")[0]["type"] == "API_KEY"


def test_anonymization():
    assert PIIDetector().anonymize("test@example.com") == "[EMAIL_REDACTED]"


def test_safe_text():
    assert PIIDetector().scan("Hello world")["safe"] is True


def test_secure_logging(caplog):
    with caplog.at_level(logging.INFO):
        SecureLogger().info("test@example.com")
    assert "test@example.com" not in caplog.text
    assert "[EMAIL_REDACTED]" in caplog.text
