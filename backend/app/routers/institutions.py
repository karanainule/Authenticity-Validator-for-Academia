"""Manage institution records and their eligibility for verification."""

from uuid import uuid4
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from app.services.certificate_service import normalized

from app.database import get_db, Institution, AuditLog, User
from app.auth import require_admin

router = APIRouter(prefix="/institutions", tags=["Institutions"])


class InstitutionCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=500)
    code: str = Field(min_length=1, max_length=50)
    type: str = Field(min_length=1, max_length=30)
    address: str | None = None
    city: str | None = None
    established_year: int | None = None
    accreditation: str | None = None
    contact_email: str | None = None
    contact_phone: str | None = None
    website: str | None = None

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, value):
        return value.strip().upper() if isinstance(value, str) else value


class StatusUpdate(BaseModel):
    is_verified: bool | None = None
    is_blacklisted: bool | None = None
    blacklist_reason: str | None = None


@router.get("/")
def list_institutions(
    search: str = "", type: str = "", verified: str = "",
    page: int = 1, limit: int = 20,
    user: User = Depends(require_admin), db: Session = Depends(get_db)
):
    if page < 1 or not 1 <= limit <= 100:
        raise HTTPException(400, "Page must be positive and limit must be 1 to 100.")
    q = db.query(Institution)
    if search:
        pattern = f"%{search}%"
        q = q.filter(
            (Institution.name.ilike(pattern)) | (Institution.code.ilike(pattern)) | (Institution.city.ilike(pattern))
        )
    if type:
        q = q.filter(Institution.type == type)
    if verified:
        q = q.filter(Institution.is_verified == (verified == "true"))

    total = q.count()
    # Order matching names by code so pagination stays consistent.
    institutions = q.order_by(Institution.name, Institution.code).offset((page - 1) * limit).limit(limit).all()

    return {
        "institutions": [_inst_to_dict(i) for i in institutions],
        "total": total, "page": page, "limit": limit
    }


@router.post("/", status_code=201)
def create_institution(data: InstitutionCreate, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    if db.query(Institution).filter(normalized(Institution.code) == data.code).first():
        raise HTTPException(409, "Institution code already exists")
    # Save the pending issuer and its audit entry in one transaction.
    inst = Institution(id=str(uuid4()), **data.model_dump())
    db.add(inst)
    db.add(AuditLog(user_id=user.id, action="CREATE_INSTITUTION", entity_type="institution", entity_id=inst.id, details=f"Created: {data.name}"))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Institution code already exists.") from None
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(500, "Could not save the institution. Please retry.") from None
    return {"institution": _inst_to_dict(inst)}


@router.patch("/{inst_id}/status")
def update_status(inst_id: str, data: StatusUpdate, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    inst = db.query(Institution).filter(Institution.id == inst_id).first()
    if not inst:
        raise HTTPException(404, "Institution not found")
    # Clear a blacklist in a separate step before granting approval.
    if data.is_verified and (inst.is_blacklisted is not False or data.is_blacklisted):
        raise HTTPException(409, "Resolve the blacklist status before approving this institution.")
    # Omit is_verified to keep approval unchanged. False withdraws it.
    if data.is_verified is not None:
        inst.is_verified = data.is_verified
    if data.is_blacklisted is not None:
        inst.is_blacklisted = data.is_blacklisted
        inst.blacklist_reason = data.blacklist_reason
    db.commit()
    db.refresh(inst)
    return {"institution": _inst_to_dict(inst)}


def _inst_to_dict(inst: Institution) -> dict:
    return {
        "_id": inst.id, "id": inst.id, "name": inst.name, "code": inst.code, "type": inst.type,
        "address": inst.address, "city": inst.city, "state": inst.state,
        "established_year": inst.established_year, "accreditation": inst.accreditation,
        "contact_email": inst.contact_email, "contact_phone": inst.contact_phone,
        "website": inst.website, "is_verified": inst.is_verified,
        "is_blacklisted": inst.is_blacklisted, "blacklist_reason": inst.blacklist_reason,
        "created_at": str(inst.created_at) if inst.created_at else None,
    }
