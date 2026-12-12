import logging
from .pii_detector import PIIDetector

class SecureLogger:
    def __init__(self, name="secure_logger"):
        self.logger = logging.getLogger(name)
        self.detector = PIIDetector()

    def info(self, message):
        self.logger.info(self.detector.anonymize(message))

    def warning(self, message):
        self.logger.warning(self.detector.anonymize(message))

    def error(self, message):
        self.logger.error(self.detector.anonymize(message))

    def debug(self, message):
        self.logger.debug(self.detector.anonymize(message))
