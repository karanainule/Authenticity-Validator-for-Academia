"""Share certificate lookup rules and the historical metadata hash format."""

import hashlib

from sqlalchemy import func

from app.database import Certificate


def normalize_number(value):
    # Preserve punctuation and internal spaces in certificate numbers.
    return value.strip().upper() if isinstance(value, str) else value


def normalized(column):
    """Use the same trimmed, case-insensitive key for legacy records and searches."""
    return func.upper(func.trim(column))


def certificate_status(cert: Certificate) -> str:
    return (cert.status or "UNKNOWN").strip().upper()


def metadata_hash(cert: Certificate) -> str:
    """Hash registry fields for integrity checks, independent of any image."""
    # Existing certificate records use these four fields in this exact order.
    text = f"{cert.certificate_number}|{cert.student_name}|{cert.student_roll_number or ''}|{cert.year_of_passing}"
    return hashlib.sha256(text.encode()).hexdigest()
