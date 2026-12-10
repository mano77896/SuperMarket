import re


def normalize_barcode(value):
    """Remove scanner whitespace while preserving the barcode format."""
    return re.sub(r"\s+", "", str(value or "")).strip()


def is_valid_barcode(value):
    barcode = normalize_barcode(value)
    return bool(re.fullmatch(r"[A-Za-z0-9_-]+", barcode))


def barcode_matches(value, barcode):
    return normalize_barcode(value) == normalize_barcode(barcode)
