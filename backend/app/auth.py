"""Handle password checks, bearer tokens and role-based access."""

from datetime import datetime, timedelta
from typing import Optional
import bcrypt

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db, User

security = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    # bcrypt embeds a fresh salt in the stored hash for each password.
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    # Treat a malformed stored hash as a failed password check.
    except ValueError:
        return False


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Sign a copy of the claims with a UTC expiry for this session."""
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_token(token: str) -> dict:
    try:
        # Reject tokens without an expiry, even if the signature is valid.
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM], options={"require_exp": True})
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired or invalid. Please sign in again.")


def account_role(user: User) -> str:
    # Map existing rows without rewriting stored roles. Other accounts need review.
    if user.role in ("ADMIN", "admin"):
        return "ADMIN"
    if user.role in ("USER", "verifier"):
        return "USER"
    raise HTTPException(403, "Account requires administrator review.")


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_db),
) -> User:
    """Look up the account identified by the signed token subject."""
    if not credentials:
        raise HTTPException(401, "Please sign in.")
    user_id = decode_token(credentials.credentials).get("sub")
    # Role changes and account deactivation apply on the next request.
    user = db.get(User, user_id) if user_id else None
    if not user or not user.is_active:
        raise HTTPException(401, "Account unavailable. Please sign in again.")
    account_role(user)
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if account_role(user) != "ADMIN":
        raise HTTPException(403, "Administrator access required.")
    return user


# The ADMIN role grants registry access but cannot submit checks.
def require_user(user: User = Depends(get_current_user)) -> User:
    if account_role(user) != "USER":
        raise HTTPException(403, "A user account is required for verification.")
    return user
