"""Handle OCR suggestions, confirmed checks and access to history."""

from datetime import timezone
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

from app.auth import account_role, get_current_user, require_user
from app.config import settings
from app.database import Institution, User, VerificationRequest, get_db
from app.services.certificate_service import normalize_number
from app.services.ocr_service import extract_text, parse_certificate_fields
from app.services.verification_service import RESULTS, clean_name, eligible_institutions, verify_certificate

router = APIRouter(prefix="/verify", tags=["Verification"])


class QuickVerifyRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    certificate_number: str = Field(min_length=1, max_length=100)
    student_name: str = Field(min_length=1, max_length=255)
    institution_id: str = Field(min_length=1, max_length=36)
    # The client reports the input method for history only.
    method: Literal["MANUAL", "OCR"] = "MANUAL"

    @field_validator("certificate_number", mode="before")
    @classmethod
    def clean_number(cls, value):
        return normalize_number(value)


@router.get("/institutions")
def institution_options(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # Expose just enough to distinguish issuers with the same name.
    rows = eligible_institutions(db).with_entities(Institution.id, Institution.name, Institution.code)
    rows = rows.order_by(Institution.name, Institution.code).all()
    return {"institutions": [{"id": row.id, "name": row.name, "code": row.code} for row in rows]}


@router.post("/quick")
def quick_verify(req: QuickVerifyRequest, db: Session = Depends(get_db), user: User = Depends(require_user)):
    # Both input methods reach this point after user confirmation.
    return verify_certificate(db, user, **req.model_dump())


@router.post("/upload")
def upload_verify(document: UploadFile = File(...), db: Session = Depends(get_db),
                  user: User = Depends(require_user)):
    """Extract suggestions only. The user confirms them through /quick."""
    formats = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG"}
    expected = formats.get(Path(document.filename or "").suffix.lower())
    try:
        if not expected or document.content_type != "image/" + expected.lower():
            raise HTTPException(415, "Choose a JPG, JPEG or PNG image. PDFs are not supported.")
        # One extra byte detects an oversized file with a bounded read.
        content = document.file.read(settings.MAX_FILE_SIZE + 1)
        if len(content) > settings.MAX_FILE_SIZE:
            raise HTTPException(413, "Image exceeds the upload limit. Choose a smaller file.")
    finally:
        # Release the upload, including any temporary file, before running OCR.
        document.file.close()

    fields = parse_certificate_fields(extract_text(content, expected))
    # A name alone cannot distinguish two issuers, even if only one is approved.
    fields["institution_id"] = ""
    issuer = clean_name(fields["institution_name"]).casefold()
    if issuer:
        matches = [row.id for row in db.query(Institution.id, Institution.name)
                   if clean_name(row.name).casefold() == issuer]
        if len(matches) == 1 and eligible_institutions(db).filter_by(id=matches[0]).first():
            fields["institution_id"] = matches[0]
    return fields


def visible_verifications(db: Session, user: User):
    """Limit both history queries to the owner unless the caller is admin."""
    query = db.query(VerificationRequest)
    if account_role(user) == "ADMIN":
        return query
    # Email addresses can change. Rows without an owner ID remain admin-only.
    return query.filter(VerificationRequest.requester_id == user.id)


def history_entry(record: VerificationRequest) -> dict:
    # Old purposes and outcomes are kept as recorded. Never guess an old method.
    method = None
    if record.verification_status in RESULTS and record.purpose in ("MANUAL", "OCR"):
        method = record.purpose
    return {
        "id": record.id, "requester_name": record.requester_name,
        "certificate_number": record.certificate_number, "student_name": record.student_name,
        "institution_name": record.institution_name, "method": method,
        "verification_status": record.verification_status,
        # Mark the stored UTC time so browsers can convert it to local time.
        "created_at": record.created_at.replace(tzinfo=timezone.utc) if record.created_at else None,
    }


@router.get("/")
def list_verifications(
    status: str = "", search: str = "", page: int = 1, limit: int = 15,
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    if page < 1 or not 1 <= limit <= 100:
        raise HTTPException(400, "Page must be positive and limit must be 1 to 100.")
    query = visible_verifications(db, user)
    if status:
        if status not in RESULTS:
            raise HTTPException(400, "Choose a valid verification result.")
        query = query.filter(VerificationRequest.verification_status == status,
                             VerificationRequest.purpose.in_(("MANUAL", "OCR")))
    if search.strip():
        term = search.strip()
        query = query.filter(
            VerificationRequest.student_name.icontains(term, autoescape=True) |
            VerificationRequest.certificate_number.icontains(term, autoescape=True) |
            VerificationRequest.institution_name.icontains(term, autoescape=True)
        )
    total = query.count()
    rows = query.order_by(VerificationRequest.created_at.desc(), VerificationRequest.id).offset(
        (page - 1) * limit
    ).limit(limit).all()
    return {"verifications": [history_entry(row) for row in rows], "total": total, "page": page, "limit": limit}


@router.get("/{vid}")
def get_verification(vid: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    record = visible_verifications(db, user).filter(VerificationRequest.id == vid).first()
    # Use the same response for unknown IDs and other users' records.
    if not record:
        raise HTTPException(404, "Verification not found.")
    return {"verification": history_entry(record)}
