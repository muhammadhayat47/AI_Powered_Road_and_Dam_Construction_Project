"""
Identity Management Utilities
Validation, normalization, and privacy masking for CNIC, Passport, and Nationality.
"""

import re
from datetime import datetime, date


# Pakistani CNIC format: 5 digits - 7 digits - 1 digit
CNIC_PATTERN = re.compile(r'^\d{5}-\d{7}-\d$')
# Alphanumeric passport: 5-20 characters
PASSPORT_PATTERN = re.compile(r'^[A-Z0-9]{5,20}$', re.IGNORECASE)


def normalize_cnic(raw: str) -> str:
    """
    Normalizes CNIC string.
    Accepts '12345-1234567-1' or raw 13 digits '1234512345671'
    and formats as '12345-1234567-1'.
    """
    if not raw:
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None

    # If 13 continuous digits
    digits = re.sub(r'\D', '', cleaned)
    if len(digits) == 13:
        return f"{digits[:5]}-{digits[5:12]}-{digits[12]}"

    return cleaned


def validate_cnic(raw: str):
    """
    Validates Pakistani CNIC.
    Returns (normalized_cnic, error_message or None).
    """
    if not raw or not raw.strip():
        return None, None  # Optional field

    normalized = normalize_cnic(raw)
    if not CNIC_PATTERN.match(normalized):
        return None, "Invalid CNIC format. Expected 13 digits in standard format (e.g., 12345-1234567-1)."

    return normalized, None


def validate_passport(raw_passport: str, raw_expiry: str = None):
    """
    Validates passport number and optional expiry date.
    Returns (normalized_passport, expiry_date or None, error_message or None).
    """
    if not raw_passport or not raw_passport.strip():
        # No passport provided
        if raw_expiry and raw_expiry.strip():
            return None, None, "Passport expiry was provided without a passport number."
        return None, None, None

    cleaned_num = raw_passport.strip().upper()
    if not PASSPORT_PATTERN.match(cleaned_num):
        return None, None, "Invalid Passport number. Must be 5 to 20 alphanumeric characters."

    expiry_date = None
    if raw_expiry and raw_expiry.strip():
        try:
            if isinstance(raw_expiry, (date, datetime)):
                expiry_date = raw_expiry if isinstance(raw_expiry, date) else raw_expiry.date()
            else:
                expiry_date = datetime.strptime(raw_expiry.strip(), '%Y-%m-%d').date()
        except ValueError:
            return None, None, "Invalid Passport Expiry Date. Please use YYYY-MM-DD format."

    return cleaned_num, expiry_date, None


def mask_cnic(cnic: str, user_role: str = None) -> str:
    """
    Masks CNIC unless user has Admin role.
    E.g. '17301-1234567-1' -> '17301-*******-1'
    """
    if not cnic:
        return '—'
    if user_role == 'Admin':
        return cnic

    normalized = normalize_cnic(cnic)
    if normalized and len(normalized) == 15 and normalized[5] == '-' and normalized[13] == '-':
        # Show first 5 and last digit, mask middle 7
        return f"{normalized[:5]}-*******-{normalized[-1]}"
    # Fallback masking
    if len(cnic) > 4:
        return '*' * (len(cnic) - 4) + cnic[-4:]
    return '****'


def mask_passport(passport: str, user_role: str = None) -> str:
    """
    Masks passport number unless user has Admin role.
    E.g. 'PK1234567' -> 'PK***67'
    """
    if not passport:
        return '—'
    if user_role == 'Admin':
        return passport

    p = passport.strip()
    if len(p) <= 4:
        return '****'
    return p[:2] + '*' * (len(p) - 4) + p[-2:]
