"""Enrollment codes (QR_ENROLLMENT_SPEC §4.2, as order-checker's): 8 characters of Crockford
base32, shown as `ABCD-1234` and carried in the QR as `rt-enroll:1:<address>:<code>`. Pure."""

import hashlib
import secrets

ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"  # Crockford: no I, L, O, U
LENGTH = 8
QR_PREFIX = "rt-enroll:1:"
_LOOKALIKES = str.maketrans({"I": "1", "L": "1", "O": "0"})


def new_code(choice=secrets.choice) -> str:
    return "".join(choice(ALPHABET) for _ in range(LENGTH))


def normalise(text: str) -> str | None:
    """The code as stored, from what a person typed: case, spaces and dashes ignored, I/L read
    as 1 and O as 0. None when it can't be a code."""
    code = "".join(text.split()).replace("-", "").upper().translate(_LOOKALIKES)
    if len(code) != LENGTH or any(c not in ALPHABET for c in code):
        return None
    return code


def grouped(code: str) -> str:
    return f"{code[:4]}-{code[4:]}"


def qr_text(address: str, code: str) -> str:
    return f"{QR_PREFIX}{address.rstrip('/')}:{code}"


def code_hash(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()
