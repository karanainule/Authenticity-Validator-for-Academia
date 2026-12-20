"""Handle registration, login and session restoration."""

from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import account_role, create_access_token, get_current_user, hash_password, verify_password
from app.database import AuditLog, User, get_db

router = APIRouter(prefix="/auth", tags=["Authentication"])


class LoginRequest(BaseModel):
    email: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1)


class RegisterRequest(BaseModel):
    # Reject attempts to supply a role during public registration.
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=1, max_length=255)
    email: EmailStr
    password: str = Field(min_length=8)
    confirm_password: str


def profile(user: User) -> dict:
    return {
        "id": user.id, "email": user.email,
        "full_name": user.full_name, "role": account_role(user),
    }


def session_response(user: User) -> dict:
    return {"token": create_access_token({"sub": user.id}), "user": profile(user)}


def create_account(db: Session, req: RegisterRequest, role: str) -> User:
    """Validate account details and assign the server-selected role."""
    if not req.full_name.strip():
        raise HTTPException(422, "Enter your full name.")
    if req.password != req.confirm_password:
        raise HTTPException(400, "Passwords do not match.")
    # Count UTF-8 bytes because multibyte passwords can exceed bcrypt's limit.
    if len(req.password.encode("utf-8")) > 72:
        raise HTTPException(422, "Password must fit within 72 UTF-8 bytes.")

    # Compare against mixed-case addresses that may predate lowercase storage.
    email = req.email.lower()
    if db.query(User).filter(func.lower(User.email) == email).first():
        raise HTTPException(409, "Email already registered.")
    user = User(id=str(uuid4()), email=email, full_name=req.full_name.strip(),
                password_hash=hash_password(req.password), role=role)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        # The unique constraint also protects simultaneous registrations.
        db.rollback()
        raise HTTPException(409, "Email already registered.") from None
    return user


@router.post("/register", status_code=201)
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    return session_response(create_account(db, req, "USER"))


@router.post("/login")
def login(req: LoginRequest, db: Session = Depends(get_db)):
    email = req.email.strip()
    # Prefer an exact match for older accounts saved with mixed-case email.
    user = db.query(User).filter(User.email == email).first()
    if not user:
        user = db.query(User).filter(User.email == email.lower()).first()
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(401, "Incorrect email or password.")
    if not user.is_active:
        raise HTTPException(403, "Account is disabled.")

    # Audit successful logins only after the role check in session_response.
    response = session_response(user)
    db.add(AuditLog(user_id=user.id, action="LOGIN", details="User signed in"))
    db.commit()
    return response


@router.get("/me")
def get_me(user: User = Depends(get_current_user)):
    # Return the current role even if it has changed since login.
    return {"user": profile(user)}
