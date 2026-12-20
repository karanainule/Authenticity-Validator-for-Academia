"""Seed the database with demo institutions, certificates, and users."""
from getpass import getpass
from uuid import uuid4
from sqlalchemy.orm import Session

from app.database import (
    SessionLocal, User, Institution, Certificate, init_db
)
from app.config import PRODUCTION
from app.auth import hash_password
from app.services.certificate_service import metadata_hash


def seed_database():
    # Check the environment before creating tables or opening a session.
    if PRODUCTION:
        raise SystemExit("Demo data is only available in local development.")
    init_db()
    db: Session = SessionLocal()

    # The demo administrator marks an earlier seed run.
    if db.query(User).filter(User.email == "admin@degreeguard.in").first():
        print("[OK] Database already seeded")
        db.close()
        return

    password = getpass("Choose a local demo password (8-72 bytes): ")
    if not 8 <= len(password.encode("utf-8")) <= 72:
        db.close()
        raise SystemExit("Please enter a password of 8 to 72 bytes.")
    print("[INFO] Seeding database...")

    # Sample certificates reference issuers by position in this list.
    institutions = [
        Institution(
            id=str(uuid4()), name="JSPM's Jayawantrao Sawant College of Engineering Pune",
            code="JSPM001", type="institute", city="Pune", state="Maharashtra",
            established_year=2004, accreditation="NAAC A", is_verified=True,
            address="S.No. 80, Pune-Mumbai Bypass Highway, Tathawade, Pune - 411033",
            contact_email="info@jspmrscoe.edu.in", website="https://www.jspmrscoe.edu.in"
        ),
        Institution(
            id=str(uuid4()), name="D Y Patil College of Engineering",
            code="DYP001", type="institute", city="Pune", state="Maharashtra",
            established_year=1984, accreditation="NAAC A+", is_verified=True,
            address="Sant Tukaram Nagar, Pimpri, Pune - 411018",
            contact_email="principal@dypcoe.edu.in", website="https://www.dypcoeakurdi.ac.in"
        ),
        Institution(
            id=str(uuid4()), name="Pune Institute of Computer Technology",
            code="PICT001", type="institute", city="Pune", state="Maharashtra",
            established_year=1983, accreditation="NAAC A++", is_verified=True,
            address="Survey No. 27, Near Trimurti Chowk, Bharati Vidyapeeth Campus, Dhankawadi, Pune - 411043",
            contact_email="admin@pict.edu", website="https://www.pict.edu"
        ),
        Institution(
            id=str(uuid4()), name="College of Engineering Pune",
            code="COEP001", type="institute", city="Pune", state="Maharashtra",
            established_year=1854, accreditation="NAAC A+", is_verified=True,
            address="Wellesley Road, Shivajinagar, Pune - 411005",
            contact_email="registrar@coep.org.in", website="https://www.coep.org.in"
        ),
    ]
    db.add_all(institutions)
    db.flush()

    # Both demo roles use the password entered for this local run.
    db.add(User(id=str(uuid4()), email="admin@degreeguard.in", password_hash=hash_password(password), full_name="System Administrator", role="ADMIN"))
    db.add(User(id=str(uuid4()), email="verifier@company.com", password_hash=hash_password(password), full_name="HR Verifier", role="USER"))

    # (institution_index, cert_no, student_name, roll_no, course, degree_type, year, cgpa)
    certs_data = [
        (0, "JSPM/2023/B.TECH/001", "Aarav Sharma",    "JSPM20190001", "B.Tech (Computer Engineering)",       "bachelor", 2023, 9.1),
        (0, "JSPM/2022/B.TECH/047", "Sneha Patil",     "JSPM20180047", "B.Tech (Mechanical Engineering)",     "bachelor", 2022, 8.3),
        (1, "DYP/2023/B.TECH/112",  "Rohan Deshmukh",  "DYP20190112",  "B.Tech (Electronics & Telecom)",      "bachelor", 2023, 8.7),
        (1, "DYP/2024/M.TECH/023",  "Priya Kulkarni",  "DYP20220023",  "M.Tech (Computer Engineering)",       "master",   2024, 9.2),
        (2, "PICT/2023/B.TECH/067", "Ankit Joshi",     "PICT20190067", "B.Tech (Information Technology)",     "bachelor", 2023, 9.4),
        (2, "PICT/2024/M.TECH/011", "Riya Bhosale",    "PICT20220011", "M.Tech (Computer Science)",           "master",   2024, 9.0),
        (3, "COEP/2023/B.TECH/089", "Vikram Jadhav",   "COEP20190089", "B.Tech (Civil Engineering)",          "bachelor", 2023, 8.5),
        (3, "COEP/2022/B.TECH/034", "Neha Wagh",       "COEP20180034", "B.Tech (Electrical Engineering)",     "bachelor", 2022, 8.8),
    ]
    for idx, cert_no, name, roll, course, deg, year, cgpa in certs_data:
        certificate = Certificate(
            id=str(uuid4()), institution_id=institutions[idx].id,
            certificate_number=cert_no, student_name=name, student_roll_number=roll,
            course_name=course, degree_type=deg, year_of_passing=year, cgpa=cgpa,
            date_of_issue=f"{year}-07-15", status="active"
        )
        certificate.document_hash = metadata_hash(certificate)
        db.add(certificate)

    db.commit()
    db.close()
    print("[OK] Database seeded successfully")


if __name__ == "__main__":
    seed_database()
