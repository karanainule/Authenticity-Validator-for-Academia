"""Manage the certificate registry through administrator-only routes."""

from datetime import date
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, contains_eager

from app.auth import require_admin
from app.database import Certificate, Institution, get_db
from app.services.certificate_service import certificate_status, metadata_hash, normalize_number, normalized

router = APIRouter(prefix="/certificates", tags=["Certificates"], dependencies=[Depends(require_admin)])


# Creation and editing share a schema. Revocation has its own route.
class CertificateInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    institution_id: str = Field(min_length=1, max_length=36)
    certificate_number: str = Field(min_length=1, max_length=100)
    student_name: str = Field(min_length=1, max_length=255)
    course_name: str = Field(min_length=1, max_length=255)
    year_of_passing: int = Field(strict=True, ge=1900, le=date.today().year)
    student_roll_number: str | None = Field(default=None, max_length=50)
    cgpa: float | None = Field(default=None, strict=True, ge=0, le=10, allow_inf_nan=False)

    @field_validator("certificate_number", mode="before")
    @classmethod
    def clean_number(cls, value):
        return normalize_number(value)

    @field_validator("student_roll_number")
    @classmethod
    def empty_roll_number(cls, value):
        return value or None


def certificate_dict(cert):
    return {
        "id": cert.id, "_id": cert.id, "institution_id": cert.institution_id,
        "institution_name": cert.institution.name if cert.institution else "Unknown",
        "institution_code": cert.institution.code if cert.institution else None,
        "certificate_number": cert.certificate_number, "student_name": cert.student_name,
        "student_roll_number": cert.student_roll_number, "father_name": cert.father_name,
        "course_name": cert.course_name, "branch": cert.branch, "degree_type": cert.degree_type,
        "year_of_passing": cert.year_of_passing, "cgpa": cert.cgpa,
        "total_marks": cert.total_marks, "obtained_marks": cert.obtained_marks,
        "grade": cert.grade, "date_of_issue": cert.date_of_issue,
        "document_hash": cert.document_hash, "status": certificate_status(cert),
        "created_at": cert.created_at,
    }


def get_record(db, cert_id):
    cert = db.get(Certificate, cert_id)
    if not cert:
        raise HTTPException(404, "Certificate not found.")
    return cert


def check_institution(db, institution_id):
    # An issuer can have records before approval for verification.
    if not db.get(Institution, institution_id):
        raise HTTPException(400, "Select an existing institution.")


def number_taken(db, institution_id, number, exclude_id=None):
    """Check for a duplicate at this issuer, excluding the record on edit."""
    query = db.query(Certificate.id).filter(
        Certificate.institution_id == institution_id,
        normalized(Certificate.certificate_number) == number,
    )
    if exclude_id:
        query = query.filter(Certificate.id != exclude_id)
    return query.first() is not None


def save_changes(db):
    """Commit the write or roll back before reporting a conflict or failure."""
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Certificate number already exists at this institution.") from None
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(500, "Could not save certificate changes. Please retry.") from None


@router.get("/")
def list_certificates(
    search: str = "", status: str = "", institution_id: str = "", year: int | None = None,
    degree_type: str = "", page: int = 1, limit: int = 20, db: Session = Depends(get_db),
):
    if page < 1 or not 1 <= limit <= 100:
        raise HTTPException(400, "Page must be positive and limit must be 1 to 100.")
    # Keep older records visible even if their issuer cannot be resolved.
    query = db.query(Certificate).outerjoin(Institution)
    if institution_id:
        query = query.filter(Certificate.institution_id == institution_id)
    if year is not None:
        query = query.filter(Certificate.year_of_passing == year)
    if degree_type:
        query = query.filter(Certificate.degree_type == degree_type)
    status = status.strip().upper()
    if status:
        if status not in ("ACTIVE", "REVOKED"):
            raise HTTPException(400, "Choose ACTIVE or REVOKED.")
        query = query.filter(normalized(Certificate.status) == status)
    term = search.strip().upper()
    if term:
        fields = [Certificate.certificate_number, Certificate.student_name,
                  Institution.name, Institution.code, Certificate.student_roll_number]
        query = query.filter(or_(*(normalized(field).contains(term, autoescape=True) for field in fields)))

    total = query.count()
    # Reuse the join for display. IDs break timestamp ties across pages.
    rows = query.options(contains_eager(Certificate.institution)).order_by(
        Certificate.created_at.desc(), Certificate.id
    ).offset((page - 1) * limit).limit(limit).all()
    return {"certificates": [certificate_dict(c) for c in rows], "total": total, "page": page, "limit": limit}


@router.post("/", status_code=201)
def create_certificate(data: CertificateInput, db: Session = Depends(get_db)):
    check_institution(db, data.institution_id)
    if number_taken(db, data.institution_id, data.certificate_number):
        raise HTTPException(409, "Certificate number already exists at this institution.")
    # The unique index handles concurrent requests that pass this check.
    cert = Certificate(id=str(uuid4()), degree_type="certificate", status="ACTIVE", **data.model_dump())
    cert.document_hash = metadata_hash(cert)
    db.add(cert)
    save_changes(db)
    return {"certificate": certificate_dict(cert)}


@router.get("/{cert_id}")
def get_certificate(cert_id: str, db: Session = Depends(get_db)):
    return {"certificate": certificate_dict(get_record(db, cert_id))}


@router.put("/{cert_id}")
def update_certificate(cert_id: str, data: CertificateInput, db: Session = Depends(get_db)):
    cert = get_record(db, cert_id)
    if certificate_status(cert) != "ACTIVE":
        raise HTTPException(409, "Only active certificates can be edited.")
    check_institution(db, data.institution_id)
    if number_taken(db, data.institution_id, data.certificate_number, cert_id):
        raise HTTPException(409, "Certificate number already exists at this institution.")

    old_hash = metadata_hash(cert)
    # Omitting an optional field preserves it. An explicit null clears it.
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(cert, field, value)
    # Only replace a known metadata digest. Never replace a file or unknown legacy hash.
    new_hash = metadata_hash(cert)
    if cert.document_hash == old_hash:
        cert.document_hash = new_hash
    elif cert.document_hash and old_hash != new_hash:
        db.rollback()
        raise HTTPException(409, "The stored hash requires review before changing these details.")
    save_changes(db)
    return {"certificate": certificate_dict(cert)}


@router.patch("/{cert_id}/revoke")
def revoke_certificate(cert_id: str, db: Session = Depends(get_db)):
    cert = get_record(db, cert_id)
    if certificate_status(cert) == "REVOKED":
        raise HTTPException(409, "Certificate is already revoked.")
    # Keep the certificate ID and earlier decisions intact for history lookups.
    cert.status = "REVOKED"
    save_changes(db)
    return {"certificate": certificate_dict(cert)}
