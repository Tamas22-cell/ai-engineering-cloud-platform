from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from core.rbac import require_role
from privacy.pii_detector import PIIDetector

router = APIRouter(
    prefix="/privacy",
    tags=["privacy"],
    dependencies=[Depends(require_role("admin"))],
)

detector = PIIDetector()


class ScanRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10000)


@router.post("/scan")
def scan_text(request: ScanRequest):
    return detector.scan(request.text)


@router.get("/status")
def privacy_status():
    return {
        "status": "active",
        "pii_detection": True,
        "anonymization": True,
        "secret_detection": True,
    }
