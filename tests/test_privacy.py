import logging
from privacy.pii_detector import PIIDetector
from privacy.secure_logger import SecureLogger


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


def test_overlapping_phone_and_card_are_completely_redacted():
    detector = PIIDetector()
    fixture = "4111 1111 1111 1111"
    result = detector.scan("Card: " + fixture + ".")
    assert result["safe"] is False
    assert {item["type"] for item in result["findings"]} >= {"PHONE", "CREDIT_CARD"}
    assert result["anonymized_text"] == "Card: [CREDIT_CARD_REDACTED]."


def test_overlapping_email_and_key_are_completely_redacted():
    detector = PIIDetector()
    fixture = "sk-fixtureabcdefghijklmnop12345@example.test"
    assert detector.anonymize(fixture) == "[API_KEY_REDACTED]"


def test_nonoverlapping_redactions_preserve_surrounding_text():
    detector = PIIDetector()
    text = "Email: test@example.com; phone: +36 30 123 4567."
    assert detector.anonymize(text) == "Email: [EMAIL_REDACTED]; phone: [PHONE_REDACTED]."


def test_secure_logging_masks_entire_overlapping_card(caplog):
    with caplog.at_level(logging.INFO):
        SecureLogger().info("Card: 4111 1111 1111 1111.")
    assert "Card: [CREDIT_CARD_REDACTED]." in caplog.text
    assert "1111" not in caplog.text


def test_scan_offsets_still_refer_to_original_input():
    text = "Contact test@example.com or 192.168.1.1."
    result = PIIDetector().scan(text)
    observed = {item["type"]: text[item["start"]:item["end"]] for item in result["findings"]}
    assert observed == {"EMAIL": "test@example.com", "IP_ADDRESS": "192.168.1.1"}


def test_additional_github_credential_families_are_redacted():
    detector = PIIDetector()
    for prefix in ("ghp_", "gho_", "ghu_", "ghs_", "ghr_", "github_pat_"):
        fixture = prefix + "x" * 36
        result = detector.scan("Credential: " + fixture + ".")
        assert result["safe"] is False
        assert result["anonymized_text"] == "Credential: [API_KEY_REDACTED]."
        assert fixture not in repr(result)


def test_github_credential_redacted_in_secure_logging(caplog):
    fixture = "github_pat_" + "x" * 36
    with caplog.at_level(logging.INFO):
        SecureLogger().info("Credential: " + fixture)
    assert fixture not in caplog.text
    assert "[API_KEY_REDACTED]" in caplog.text
