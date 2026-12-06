"""
Tests for Personnel Identity Fields: Validation, Normalization, Masking, and Security
"""

import pytest
from app.workforce.identity_utils import (
    normalize_cnic,
    validate_cnic,
    validate_passport,
    mask_cnic,
    mask_passport,
)


def test_normalize_cnic():
    # 13 digits continuous
    assert normalize_cnic("1730112345671") == "17301-1234567-1"
    # Already formatted
    assert normalize_cnic("17301-1234567-1") == "17301-1234567-1"
    # With spaces
    assert normalize_cnic(" 17301-1234567-1 ") == "17301-1234567-1"
    # Empty
    assert normalize_cnic("") is None
    assert normalize_cnic(None) is None


def test_validate_cnic():
    # Valid CNIC
    norm, err = validate_cnic("17301-1234567-1")
    assert err is None
    assert norm == "17301-1234567-1"

    # Valid CNIC unformatted
    norm, err = validate_cnic("1730112345671")
    assert err is None
    assert norm == "17301-1234567-1"

    # Optional / empty
    norm, err = validate_cnic("")
    assert err is None
    assert norm is None

    # Invalid CNIC - too short
    norm, err = validate_cnic("12345-12345")
    assert err is not None

    # Invalid CNIC - non-digits
    norm, err = validate_cnic("17301-ABCDEFG-1")
    assert err is not None


def test_validate_passport():
    # Valid passport
    p_num, expiry, err = validate_passport("PK1234567", "2028-12-31")
    assert err is None
    assert p_num == "PK1234567"
    assert str(expiry) == "2028-12-31"

    # Optional / empty
    p_num, expiry, err = validate_passport("", "")
    assert err is None
    assert p_num is None

    # Expiry without passport
    _, _, err = validate_passport("", "2028-12-31")
    assert err is not None

    # Invalid expiry date format
    _, _, err = validate_passport("PK1234567", "invalid-date")
    assert err is not None


def test_mask_cnic():
    cnic = "17301-1234567-1"
    # Non-admin sees masked CNIC
    masked = mask_cnic(cnic, user_role="Site Supervisor")
    assert masked == "17301-*******-1"

    # Admin sees full unmasked CNIC
    full = mask_cnic(cnic, user_role="Admin")
    assert full == "17301-1234567-1"

    # Empty
    assert mask_cnic(None, "Admin") == "—"


def test_mask_passport():
    passport = "PK894215"
    # Non-admin sees masked passport
    masked = mask_passport(passport, user_role="Data Entry Staff")
    assert masked == "PK****15"

    # Admin sees full unmasked passport
    full = mask_passport(passport, user_role="Admin")
    assert full == "PK894215"

    # Empty
    assert mask_passport("", "Admin") == "—"
