"""Certificate rules on a new in-memory database for every test."""
import unittest
from datetime import date
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import Base, Certificate, Institution, User, VerificationRequest
from app.routers.certificates import (
    CertificateInput, create_certificate, get_certificate, list_certificates,
    revoke_certificate, save_changes, update_certificate,
)
from app.routers.verification import QuickVerifyRequest, quick_verify
from app.services.certificate_service import metadata_hash


class CertificateTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite:///:memory:")
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.db = Session(engine)
        self.addCleanup(self.db.close)
        for code in ("North", "South"):
            self.db.add(Institution(id=code, name=code + " College", code=code,
                                    type="college", is_verified=True))
        self.db.commit()
        self.fields = dict(certificate_number=" ab-10 ", student_name="Sample Student",
                           institution_id="North", course_name="Engineering", year_of_passing=2023)
        self.user = User(id="u", full_name="Tester", email="tester@example.com", role="USER")

    def form(self, **changes):
        return CertificateInput(**{**self.fields, **changes})

    def create(self, **changes):
        return create_certificate(self.form(**changes), self.db)["certificate"]

    def verify(self, institution="North", student="Sample Student", method="MANUAL"):
        req = QuickVerifyRequest(certificate_number="ab-10", student_name=student,
                                 institution_id=institution, method=method)
        return quick_verify(req, self.db, self.user)

    def test_add_and_view(self):
        saved = self.create(cgpa=0)
        self.assertEqual(saved["certificate_number"], "AB-10")
        self.assertEqual(saved["cgpa"], 0)
        self.assertEqual(saved["status"], "ACTIVE")
        self.assertEqual(get_certificate(saved["id"], self.db)["certificate"], saved)

    def test_validation(self):
        for field in self.fields:
            with self.subTest(field=field), self.assertRaises(ValidationError):
                self.form(**{field: "  "})
        for invalid in ({"year_of_passing": 1899}, {"year_of_passing": date.today().year + 1},
                        {"cgpa": -1}, {"cgpa": 10.1}, {"status": "ACTIVE"}):
            with self.subTest(invalid=invalid), self.assertRaises(ValidationError):
                self.form(**invalid)
        with self.assertRaises(HTTPException) as error:
            self.create(institution_id="missing")
        self.assertEqual(error.exception.status_code, 400)

    def test_duplicates_are_scoped_to_one_institution(self):
        first = self.create()
        with self.assertRaises(HTTPException) as error:
            self.create(certificate_number="AB-10")
        self.assertEqual(error.exception.status_code, 409)
        second = self.create(institution_id="South")
        with self.assertRaises(HTTPException) as error:
            update_certificate(second["id"], self.form(), self.db)
        self.assertEqual(error.exception.status_code, 409)
        revoke_certificate(first["id"], self.db)
        self.assertEqual(self.verify()["status"], "REVOKED")
        self.assertEqual(self.verify("South")["status"], "VERIFIED")
        with self.assertRaises(HTTPException) as error:
            self.verify("missing")
        self.assertEqual(error.exception.status_code, 400)

    def test_search_and_pagination(self):
        self.create()
        self.create(institution_id="South")
        for term, count in [(" aB-10 ", 2), ("sample", 2), ("NORTH", 1), ("%", 0)]:
            results = list_certificates(search=term, db=self.db)
            self.assertEqual(results["total"], count)
        pages = [list_certificates(limit=1, page=p, db=self.db) for p in (1, 2)]
        self.assertNotEqual(pages[0]["certificates"], pages[1]["certificates"])

    def test_revoked_after_ocr_review_and_required_issuer(self):
        first = self.create()
        self.create(institution_id="South")
        revoke_certificate(first["id"], self.db)
        self.assertEqual(self.verify("North", method="OCR")["status"], "REVOKED")
        self.assertEqual(self.verify("South", method="OCR")["status"], "VERIFIED")
        with self.assertRaises(ValidationError):
            self.verify(institution="", method="OCR")

    def test_edit_and_revoke_preserve_history(self):
        saved = self.create()
        result = self.verify()
        original = self.db.get(VerificationRequest, result["verification_id"])
        old_fields = (original.verification_status, original.matched_certificate_id, original.confidence_score)
        update_certificate(saved["id"], self.form(student_name="Corrected Name"), self.db)
        cert = self.db.get(Certificate, saved["id"])
        self.assertEqual(cert.document_hash, metadata_hash(cert))
        self.assertNotEqual(cert.document_hash, saved["document_hash"])
        self.assertEqual(self.verify()["status"], "DETAILS_MISMATCH")
        self.assertEqual(self.verify(student="Corrected Name")["status"], "VERIFIED")
        revoke_certificate(cert.id, self.db)
        self.assertEqual(self.verify()["status"], "REVOKED")
        # Reload from storage to catch changes hidden by the session cache.
        self.db.refresh(original)
        self.assertEqual(old_fields, (original.verification_status, original.matched_certificate_id, original.confidence_score))
        self.assertEqual(list_certificates(status="revoked", db=self.db)["total"], 1)
        self.assertEqual(list_certificates(status="ACTIVE", db=self.db)["total"], 0)
        for method, args in [(revoke_certificate, (cert.id,)), (update_certificate, (cert.id, self.form()))]:
            with self.assertRaises(HTTPException) as error:
                method(*args, self.db)
            self.assertEqual(error.exception.status_code, 409)
        self.assertEqual(self.db.get(Certificate, cert.id).status, "REVOKED")

    def test_unknown_hash_is_preserved(self):
        cert = self.db.get(Certificate, self.create()["id"])
        cert.document_hash = "a" * 64
        self.db.commit()
        # The hash covers the student's name but excludes the course.
        update_certificate(cert.id, self.form(course_name="New course"), self.db)
        with self.assertRaises(HTTPException) as error:
            update_certificate(cert.id, self.form(student_name="New name"), self.db)
        self.assertEqual(error.exception.status_code, 409)
        self.assertEqual(cert.document_hash, "a" * 64)
        self.assertEqual(cert.student_name, "Sample Student")

    def test_legacy_records_and_missing_id(self):
        cert = self.db.get(Certificate, self.create()["id"])
        cert.certificate_number = " ab-10 "
        cert.status = "revoked"
        self.db.commit()
        with self.assertRaises(HTTPException):
            self.create()
        self.assertEqual(self.verify()["status"], "REVOKED")
        self.assertEqual(list_certificates(status="revoked", db=self.db)["total"], 1)
        with self.assertRaises(HTTPException) as error:
            get_certificate("missing", self.db)
        self.assertEqual(error.exception.status_code, 404)

    def test_database_unique_constraint_and_rollback(self):
        self.create()
        # Bypass the API precheck to exercise the unique index directly.
        duplicate = Certificate(id="duplicate", institution_id="North", certificate_number="AB-10",
                                student_name="Other", course_name="Science", degree_type="diploma",
                                year_of_passing=2023)
        self.db.add(duplicate)
        with self.assertRaises(HTTPException) as error:
            save_changes(self.db)
        self.assertEqual(error.exception.status_code, 409)
        self.assertEqual(self.db.query(Certificate).count(), 1)

    def test_failed_commit_rolls_back(self):
        with patch.object(self.db, "commit", side_effect=SQLAlchemyError("private detail")):
            with self.assertRaises(HTTPException) as error:
                self.create()
        self.assertEqual(error.exception.status_code, 500)
        self.assertNotIn("private detail", error.exception.detail)
        self.assertEqual(self.db.query(Certificate).count(), 0)
