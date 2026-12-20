"""Local regression tests for account and history rules. No server required."""
import unittest
from datetime import timedelta
from secrets import token_urlsafe

from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.auth import account_role, create_access_token, decode_token, get_current_user, require_admin
from app.database import AuditLog, Base, User, VerificationRequest
from app.routers.auth import LoginRequest, RegisterRequest, login, register
from app.routers.institutions import InstitutionCreate, create_institution
from app.routers.verification import get_verification, list_verifications


class AuthTests(unittest.TestCase):
    def setUp(self):
        # Use a fresh schema so accounts cannot leak between tests.
        engine = create_engine("sqlite:///:memory:")
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.db = Session(engine)
        self.addCleanup(self.db.close)
        password = token_urlsafe(16)
        self.form = dict(full_name="Test User", email="learner@example.com",
                         password=password, confirm_password=password)

    def test_public_role_and_duplicate(self):
        with self.assertRaises(ValidationError):
            RegisterRequest(**self.form, role="ADMIN")
        result = register(RegisterRequest(**self.form), self.db)
        self.assertEqual(result["user"]["role"], "USER")
        self.assertNotIn("password_hash", result["user"])
        self.form["email"] = self.form["email"].upper()
        with self.assertRaises(HTTPException) as error:
            register(RegisterRequest(**self.form), self.db)
        self.assertEqual(error.exception.status_code, 409)

    def test_login_and_institution_creation_keep_audit_records(self):
        result = register(RegisterRequest(**self.form), self.db)
        request = LoginRequest(email=self.form["email"], password=self.form["password"])
        login(request, self.db)
        admin = User(id="admin", role="ADMIN")
        institution = InstitutionCreate(name="Example College", code="EC", type="college")
        created = create_institution(institution, admin, self.db)["institution"]
        self.assertFalse(created["is_verified"])
        events = self.db.query(AuditLog).order_by(AuditLog.id).all()
        self.assertEqual([(e.action, e.user_id) for e in events], [
            ("LOGIN", result["user"]["id"]), ("CREATE_INSTITUTION", admin.id),
        ])
        self.assertEqual(events[1].entity_id, created["id"])

    def test_confirmation_required(self):
        self.form["confirm_password"] = "different"
        with self.assertRaises(HTTPException) as error:
            register(RegisterRequest(**self.form), self.db)
        self.assertEqual(error.exception.status_code, 400)
        self.assertEqual(self.db.query(User).count(), 0)

    def test_legacy_roles(self):
        self.assertEqual(account_role(User(role="admin")), "ADMIN")
        self.assertEqual(account_role(User(role="verifier")), "USER")
        for role in ("USER", "verifier", "institution", "unknown"):
            with self.subTest(role=role), self.assertRaises(HTTPException) as error:
                require_admin(User(role=role))
            self.assertEqual(error.exception.status_code, 403)
        with self.assertRaises(HTTPException):
            account_role(User(role="institution"))

    def test_disabled_account_loses_access(self):
        result = register(RegisterRequest(**self.form), self.db)
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=result["token"])
        user = get_current_user(credentials, self.db)
        # The token is still valid when the account is disabled.
        user.is_active = False
        self.db.commit()
        with self.assertRaises(HTTPException) as error:
            get_current_user(credentials, self.db)
        self.assertEqual(error.exception.status_code, 401)

    def test_expired_token(self):
        token = create_access_token({"sub": "expired"}, timedelta(minutes=-1))
        with self.assertRaises(HTTPException) as error:
            decode_token(token)
        self.assertEqual(error.exception.status_code, 401)

    def test_history_uses_owner_id_even_when_email_matches(self):
        owner = User(id="owner", role="USER")
        # An email match alone must never grant access to a request.
        other = User(id="other", role="USER", email="other@example.com")
        admin = User(id="admin", role="ADMIN")
        self.db.add(VerificationRequest(
            id="record", requester_id=owner.id, requester_name="Test",
            requester_email=other.email, purpose="other",
        ))
        self.db.commit()
        for user in (owner, admin):
            self.assertEqual(list_verifications(user=user, db=self.db)["total"], 1)
            self.assertEqual(get_verification("record", user, self.db)["verification"]["id"], "record")
        self.assertEqual(list_verifications(user=other, db=self.db)["total"], 0)
        with self.assertRaises(HTTPException) as error:
            get_verification("record", other, self.db)
        self.assertEqual(error.exception.status_code, 404)
