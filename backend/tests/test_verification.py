"""Verification decisions, privacy and upload behavior on isolated data."""
import shutil
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException, UploadFile
from PIL import Image, ImageDraw, ImageFont
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.datastructures import Headers

from app.config import settings
from app.database import Base, Certificate, Institution, User, VerificationRequest
from app.routers.dashboard import get_stats
from app.routers.institutions import StatusUpdate, update_status
from app.routers.verification import (
    QuickVerifyRequest, get_verification, institution_options, list_verifications,
    quick_verify, upload_verify,
)
from app.services.certificate_service import metadata_hash
from app.services.ocr_service import parse_certificate_fields


class VerificationTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite:///:memory:")
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.db = Session(engine)
        self.addCleanup(self.db.close)
        self.user = User(id="u", role="USER", full_name="Tester", email="user@example.com")
        self.admin = User(id="a", role="ADMIN")
        self.north = Institution(id="n", name="North College", code="NC", type="college", is_verified=True)
        self.south = Institution(id="s", name="South College", code="SC", type="college", is_verified=True)
        self.cert = self.certificate("first", "n", "AB/2024/B.TECH/7")
        self.db.add_all([self.north, self.south, self.cert])
        self.db.commit()
        self.fields = dict(certificate_number=" ab/2024/b.tech/7 ", student_name="  Sam   PATIL ", institution_id="n")

    def certificate(self, key, issuer, number):
        cert = Certificate(id=key, institution_id=issuer, certificate_number=number,
                           student_name="Sam Patil", year_of_passing=2024,
                           course_name="Engineering", degree_type="bachelor", status="active")
        cert.document_hash = metadata_hash(cert)
        return cert

    def verify(self, **changes):
        return quick_verify(QuickVerifyRequest(**{**self.fields, **changes}), self.db, self.user)

    def history_count(self):
        return self.db.query(VerificationRequest).count()

    def test_both_methods_and_all_outcomes(self):
        for method in ("MANUAL", "OCR"):
            with self.subTest(method=method):
                self.assertEqual(self.verify(method=method)["status"], "VERIFIED")
                mismatch = self.verify(student_name="Other Person", method=method)
                self.assertEqual(mismatch["status"], "DETAILS_MISMATCH")
                self.assertEqual(set(mismatch), {"verification_id", "status", "message"})
                self.assertNotIn("Sam Patil", str(mismatch))
                self.assertEqual(self.verify(certificate_number="missing", method=method)["status"], "RECORD_NOT_FOUND")
        self.cert.status = "REVOKED"
        self.db.commit()
        for method in ("MANUAL", "OCR"):
            self.assertEqual(self.verify(method=method, student_name="Other")["status"], "REVOKED")
        stats = get_stats(self.admin, self.db)
        self.assertEqual(stats["results"], {"VERIFIED": 2, "REVOKED": 2, "RECORD_NOT_FOUND": 2, "DETAILS_MISMATCH": 2})
        self.assertEqual(self.history_count(), 8)

    def test_same_number_and_wrong_institution(self):
        self.assertEqual(self.verify(institution_id="s")["status"], "RECORD_NOT_FOUND")
        self.db.add(self.certificate("other", "s", self.cert.certificate_number))
        self.cert.status = "revoked"
        self.db.commit()
        self.assertEqual(self.verify(institution_id="s")["status"], "VERIFIED")
        self.assertEqual(self.verify()["status"], "REVOKED")

    def test_input_validation(self):
        for field in self.fields:
            with self.subTest(field=field), self.assertRaises(ValidationError):
                self.verify(**{field: " \t "})
        for extra in [{"method": "other"}, {"requester_id": "someone"}, {"purpose": "other"}]:
            with self.assertRaises(ValidationError):
                self.verify(**extra)
        with self.assertRaises(HTTPException):
            self.verify(institution_id="missing")
        self.assertEqual(self.history_count(), 0)

    def test_dropdown_approval_and_blacklist(self):
        self.north.is_verified = False
        self.db.commit()
        self.assertEqual(institution_options(self.user, self.db)["institutions"],
                         [{"id": "s", "name": "South College", "code": "SC"}])
        with self.assertRaises(HTTPException):
            self.verify()
        update_status("n", StatusUpdate(is_verified=True), self.admin, self.db)
        self.assertEqual(self.verify()["status"], "VERIFIED")
        self.north.is_blacklisted = True
        self.db.commit()
        with self.assertRaises(HTTPException):
            self.verify()
        with self.assertRaises(HTTPException):
            update_status("n", StatusUpdate(is_verified=True), self.admin, self.db)
        self.assertEqual(self.history_count(), 1)

    def test_same_name_issuers_require_explicit_selection(self):
        self.south.name = self.north.name
        self.db.commit()
        options = institution_options(self.user, self.db)["institutions"]
        self.assertEqual(options, [
            {"id": "n", "name": "North College", "code": "NC"},
            {"id": "s", "name": "North College", "code": "SC"},
        ])
        text = "Institution: North College"
        with patch("app.services.ocr_service.pytesseract.image_to_string", return_value=text):
            self.assertEqual(self.upload(self.png())["institution_id"], "")
            # A name remains ambiguous even when only one issuer is eligible.
            self.south.is_verified = False
            self.db.commit()
            self.assertEqual(self.upload(self.png())["institution_id"], "")
        self.assertEqual(self.history_count(), 0)
        self.assertEqual(self.verify(institution_id="n", method="OCR")["status"], "VERIFIED")

    def test_ambiguous_legacy_rows_require_review(self):
        # Distinct stored numbers can become identical after normalization.
        self.db.add(self.certificate("legacy", "n", " ab/2024/b.tech/7 "))
        self.db.commit()
        with self.assertRaises(HTTPException) as error:
            self.verify()
        self.assertEqual(error.exception.status_code, 409)
        self.assertEqual(self.history_count(), 0)

    def test_unknown_status_and_integrity_failure(self):
        self.cert.status = "expired"
        self.db.commit()
        with self.assertRaises(HTTPException):
            self.verify()
        self.cert.status = "ACTIVE"
        self.cert.document_hash = "unknown"
        self.db.commit()
        with self.assertRaises(HTTPException):
            self.verify()
        self.assertEqual(self.cert.document_hash, "unknown")
        self.assertEqual(self.history_count(), 0)

    def test_save_failure_does_not_return_a_decision(self):
        with patch.object(self.db, "commit", side_effect=SQLAlchemyError("private")):
            with self.assertRaises(HTTPException) as error:
                self.verify()
        self.assertEqual(error.exception.status_code, 503)
        self.assertNotIn("private", error.exception.detail)
        self.assertEqual(self.history_count(), 0)

    def test_dotted_numbers_and_unlabelled_issuer(self):
        text = "North College\nCertificate No: AB/2024/B.TECH/7\nName:Sam Patil"
        self.assertEqual(parse_certificate_fields(text), {
            "certificate_number": "AB/2024/B.TECH/7", "student_name": "Sam Patil",
            "institution_name": "North College",
        })

    def upload(self, content, filename="test.png", mime="image/png"):
        stream = BytesIO(content)
        file = UploadFile(stream, filename=filename, headers=Headers({"content-type": mime}))
        try:
            return upload_verify(file, self.db, self.user)
        finally:
            self.assertTrue(stream.closed)

    def png(self):
        data = BytesIO()
        Image.new("RGB", (240, 100), "white").save(data, format="PNG")
        return data.getvalue()

    def test_suggestions_only_then_one_confirmed_record(self):
        # Simulate a surname that needs correction before confirmation.
        text = "Student Name: Sam Patll\nCertificate No: AB/2024/B.TECH/7\nInstitution: North College"
        with patch("app.services.ocr_service.pytesseract.image_to_string", return_value=text):
            fields = self.upload(self.png())
        self.assertEqual(fields["institution_id"], "n")
        self.assertEqual(fields["student_name"], "Sam Patll")
        self.assertEqual(self.history_count(), 0)
        result = self.verify(method="OCR", student_name="Sam Patil",
                             certificate_number=fields["certificate_number"], institution_id=fields["institution_id"])
        self.assertEqual(result["status"], "VERIFIED")
        row = self.db.query(VerificationRequest).one()
        self.assertEqual((row.requester_id, row.matched_certificate_id, row.purpose), ("u", "first", "OCR"))
        self.assertIsNone(row.confidence_score)
        self.assertIsNone(row.uploaded_file_path)
        self.assertIsNone(row.ocr_extracted_data)

    @unittest.skipUnless(shutil.which(settings.TESSERACT_CMD), "Local Tesseract is required")
    def test_real_ocr_and_temporary_file_cleanup(self):
        image = Image.new("RGB", (1300, 500), "white")
        draw = ImageDraw.Draw(image)
        font = ImageFont.load_default(size=48)
        lines = ["Certificate No: TEST-4582", "Student Name: Sam Patil", "Institution: North College"]
        for index, line in enumerate(lines):
            draw.text((60, 65 + index * 120), line, font=font, fill="black")
        data = BytesIO()
        image.save(data, format="JPEG", quality=95)
        # Check Tesseract cleanup on both readable and blank images.
        with tempfile.TemporaryDirectory() as folder, patch("tempfile.tempdir", folder):
            fields = self.upload(data.getvalue(), "test.jpg", "image/jpeg")
            self.assertEqual(fields["certificate_number"], "TEST-4582")
            self.assertEqual(fields["student_name"], "Sam Patil")
            self.assertEqual(fields["institution_id"], "n")
            self.assertEqual(list(Path(folder).iterdir()), [])
            with self.assertRaises(HTTPException) as error:
                self.upload(self.png())
            self.assertEqual(error.exception.status_code, 422)
            self.assertEqual(list(Path(folder).iterdir()), [])
        self.assertEqual(self.history_count(), 0)

    def test_invalid_images_and_ocr_errors(self):
        for payload, name, mime in [(b"invalid", "bad.png", "image/png"),
                                    (self.png(), "fake.jpg", "image/jpeg"),
                                    (b"%PDF", "test.pdf", "application/pdf")]:
            with self.assertRaises(HTTPException) as error:
                self.upload(payload, name, mime)
            self.assertEqual(error.exception.status_code, 415)
        with patch("app.routers.verification.settings.MAX_FILE_SIZE", 5):
            with self.assertRaises(HTTPException) as error:
                self.upload(self.png())
            self.assertEqual(error.exception.status_code, 413)
        with patch("app.services.ocr_service.pytesseract.image_to_string", return_value=" \n"):
            with self.assertRaises(HTTPException) as error:
                self.upload(self.png())
            self.assertEqual(error.exception.status_code, 422)
        with patch("app.services.ocr_service.pytesseract.image_to_string", side_effect=RuntimeError):
            with self.assertRaises(HTTPException) as error:
                self.upload(self.png())
            self.assertEqual(error.exception.status_code, 503)
        self.assertEqual(self.history_count(), 0)

    def test_legacy_and_owner_history(self):
        old = VerificationRequest(id="old", requester_id="u", requester_name="Tester",
                                  requester_email="user@example.com", purpose="admission",
                                  verification_status="suspicious", confidence_score=55.0)
        self.db.add(old)
        self.db.commit()
        self.verify()
        self.assertEqual(get_stats(self.admin, self.db)["legacy_count"], 1)
        self.assertEqual(list_verifications(user=self.admin, db=self.db)["total"], 2)
        other = User(id="another", role="USER")
        self.assertEqual(list_verifications(user=other, db=self.db)["total"], 0)
        with self.assertRaises(HTTPException):
            get_verification("old", other, self.db)
        entry = get_verification("old", self.user, self.db)["verification"]
        self.assertIsNone(entry["method"])
        self.assertNotIn("confidence_score", entry)
        self.assertEqual((old.verification_status, old.confidence_score), ("suspicious", 55.0))
