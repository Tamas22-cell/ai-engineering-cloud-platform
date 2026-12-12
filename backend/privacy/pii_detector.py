import re


class PIIDetector:
    PATTERNS = {
        "EMAIL": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
        "PHONE": r"(?<!\w)\+?\d(?:[ -]?\d){8,14}(?!\w)",
        "IP_ADDRESS": r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
        "CREDIT_CARD": r"\b(?:\d[ -]?){12,18}\d\b",
        "API_KEY": r"\b(?:sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{36})\b",
    }

    def detect(self, text: str) -> list:
        findings = []

        for category, pattern in self.PATTERNS.items():
            for match in re.finditer(pattern, text):
                findings.append({
                    "type": category,
                    "start": match.start(),
                    "end": match.end(),
                })

        return findings

    def anonymize(self, text: str) -> str:
        for category, pattern in self.PATTERNS.items():
            text = re.sub(pattern, f"[{category}_REDACTED]", text)

        return text

    def scan(self, text: str) -> dict:
        findings = self.detect(text)

        return {
            "safe": len(findings) == 0,
            "findings_count": len(findings),
            "findings": findings,
            "anonymized_text": self.anonymize(text),
        }