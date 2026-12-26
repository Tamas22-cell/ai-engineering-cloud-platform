import re


class PIIDetector:
    PATTERNS = {
        "EMAIL": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
        "PHONE": r"(?<!\w)\+?\d(?:[ -]?\d){8,14}(?!\w)",
        "IP_ADDRESS": r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
        "CREDIT_CARD": r"\b(?:\d[ -]?){12,18}\d\b",
        "API_KEY": r"\b(?:sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{20,})\b",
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

    @staticmethod
    def _redact_findings(text: str, findings: list) -> str:
        # Merge overlapping matches on the original text, before replacing
        # anything. Otherwise an early phone match can hide a longer card
        # match and leave the trailing digits exposed.
        priority = {
            "API_KEY": 0, "EMAIL": 1, "CREDIT_CARD": 2,
            "PHONE": 3, "IP_ADDRESS": 4,
        }
        ranges = []
        for finding in sorted(findings, key=lambda item: (item["start"], -item["end"])):
            start, end, category = finding["start"], finding["end"], finding["type"]
            if ranges and start < ranges[-1][1]:
                previous = ranges[-1]
                previous[1] = max(previous[1], end)
                if priority[category] < priority[previous[2]]:
                    previous[2] = category
            else:
                ranges.append([start, end, category])

        parts = []
        cursor = 0
        for start, end, category in ranges:
            parts.extend((text[cursor:start], f"[{category}_REDACTED]"))
            cursor = end
        parts.append(text[cursor:])
        return "".join(parts)

    def anonymize(self, text: str) -> str:
        return self._redact_findings(text, self.detect(text))

    def scan(self, text: str) -> dict:
        findings = self.detect(text)

        return {
            "safe": len(findings) == 0,
            "findings_count": len(findings),
            "findings": findings,
            "anonymized_text": self._redact_findings(text, findings),
        }