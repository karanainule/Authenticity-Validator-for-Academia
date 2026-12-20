"""One registry decision for both typed and reviewed OCR details."""
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import Certificate, Institution, User, VerificationRequest
from app.services.certificate_service import certificate_status, metadata_hash, normalize_number, normalized

RESULTS = {
    "VERIFIED": "Certificate details match the registered record.",
    "DETAILS_MISMATCH": "The submitted name does not match the registered record.",
    "RECORD_NOT_FOUND": "No record was found for this number at the selected institution.",
    "REVOKED": "This certificate has been revoked.",
}


def eligible_institutions(db: Session):
    """Require explicit approval and a known, clear blacklist status."""
    return db.query(Institution).filter(
        Institution.is_verified.is_(True), Institution.is_blacklisted.is_(False)
    )


def clean_name(name: str) -> str:
    # Collapse whitespace while preserving the submitted spelling for history.
    return " ".join(name.split())


def check_record(cert: Certificate | None, student_name: str) -> str:
    """Decide the result or stop if the record needs administrator review."""
    if cert is None:
        # A missing entry may reflect a typo or a gap in the registry.
        return "RECORD_NOT_FOUND"
    status = certificate_status(cert)
    # Revocation takes precedence over the submitted name.
    if status == "REVOKED":
        return "REVOKED"
    if status != "ACTIVE":
        raise HTTPException(409, "This certificate's status requires administrator review.")
    # A missing legacy hash is allowed. A conflicting hash blocks the check.
    if cert.document_hash and cert.document_hash != metadata_hash(cert):
        raise HTTPException(409, "The record failed its integrity check. Contact an administrator.")
    # Ignore case but require exact spelling and keep the stored name private.
    if clean_name(cert.student_name).casefold() != student_name.casefold():
        return "DETAILS_MISMATCH"
    return "VERIFIED"


def verify_certificate(db: Session, user: User, certificate_number: str, student_name: str,
                       institution_id: str, method: str) -> dict:
    """Check confirmed details and save one entry per completed request."""
    number = normalize_number(certificate_number)
    name = clean_name(student_name)
    try:
        # Approval may have changed since the user opened the form.
        institution = eligible_institutions(db).filter(Institution.id == institution_id).first()
        if not institution:
            raise HTTPException(400, "Select an approved, available institution.")

        # Two matches are enough to detect ambiguous legacy numbers.
        matches = db.query(Certificate).filter(
            Certificate.institution_id == institution.id,
            normalized(Certificate.certificate_number) == number,
        ).limit(2).all()
        if len(matches) > 1:
            raise HTTPException(409, "Multiple records match. Contact an administrator.")

        cert = matches[0] if matches else None
        status = check_record(cert, name)
        verification_id = str(uuid4())
        # Keep a snapshot so edits cannot change earlier results.
        db.add(VerificationRequest(
            id=verification_id, requester_id=user.id, requester_name=user.full_name,
            requester_email=user.email, certificate_number=number, student_name=name,
            institution_name=institution.name, matched_certificate_id=cert.id if cert else None,
            purpose=method, verification_status=status,
        ))
        db.commit()
    except SQLAlchemyError:
        # Roll back and let the client retry without returning a decision.
        db.rollback()
        raise HTTPException(503, "Could not complete verification. Please try again.") from None

    return {"verification_id": verification_id, "status": status, "message": RESULTS[status]}
