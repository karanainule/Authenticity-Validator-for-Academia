"""Summarize registry and verification counts for administrators."""

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.database import Certificate, Institution, User, VerificationRequest, get_db
from app.services.verification_service import RESULTS, eligible_institutions

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/stats")
def get_stats(user: User = Depends(require_admin), db: Session = Depends(get_db)):
    # Older rows used purpose for reasons such as admission or employment.
    counts = dict(db.query(
        VerificationRequest.verification_status, func.count(VerificationRequest.id)
    ).filter(VerificationRequest.purpose.in_(("MANUAL", "OCR"))).group_by(
        VerificationRequest.verification_status
    ).all())
    results = {status: counts.get(status, 0) for status in RESULTS}
    # Legacy entries count toward the total but stay outside these results.
    total = db.query(VerificationRequest).count()
    return {
        "overview": {
            "total_institutions": db.query(Institution).count(),
            "eligible_institutions": eligible_institutions(db).count(),
            "total_certificates": db.query(Certificate).count(),
            "total_verifications": total,
        },
        "results": results,
        "legacy_count": total - sum(results.values()),
    }
