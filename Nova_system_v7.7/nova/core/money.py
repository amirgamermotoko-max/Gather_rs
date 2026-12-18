from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
import re
import unicodedata
from bson.decimal128 import Decimal128

CENT = Decimal("0.01")
ZERO = Decimal("0.00")

# Accept either an ungrouped integer or correctly grouped thousands. Extra
# fractional zeroes are tolerated (for example, a legacy price bracket stored
# as "1,250.0000"), but non-zero precision beyond cents is never rounded away.
_PLAIN_AMOUNT = re.compile(r"^-?\d+(?:\.\d+)?$")
_GROUPED_AMOUNT = re.compile(r"^-?\d{1,3}(?:,\d{3})+(?:\.\d+)?$")
_DOT_GROUPED_AMOUNT = re.compile(r"^-?\d{1,3}(?:\.\d{3})+$")
_SPACE_GROUPED_AMOUNT = re.compile(r"^-?\d{1,3}(?:\s\d{3})+(?:[,.]\d+)?$")


def _normalize_amount_text(value: str) -> str:
    """Normalize common numeric display formats without guessing malformed values."""
    text = value.strip()
    digits = []
    for char in text:
        try:
            digits.append(str(unicodedata.decimal(char)))
        except (TypeError, ValueError):
            digits.append(char)
    text = "".join(digits)
    text = text.replace("٫", ".").replace("٬", ",").replace("，", ",").replace("．", ".")
    text = re.sub(r"\s*NOVA\s*$", "", text, flags=re.IGNORECASE).strip()
    if not text:
        raise ValueError("Invalid Nova amount")
    if any(char.isspace() for char in text):
        if not _SPACE_GROUPED_AMOUNT.fullmatch(text):
            raise ValueError("Invalid Nova amount")
        text = re.sub(r"\s", "", text)

    # If both separators are present, the final separator is decimal and the
    # other one is a thousands separator (e.g. 1,234.56 or 1.234,56).
    if "." in text and "," in text:
        decimal_sep = "." if text.rfind(".") > text.rfind(",") else ","
        group_sep = "," if decimal_sep == "." else "."
        integer, fraction = text.rsplit(decimal_sep, 1)
        if not fraction.isdigit() or group_sep in fraction:
            raise ValueError("Invalid Nova amount")
        groups = integer.lstrip("-").split(group_sep)
        if len(groups) < 2 or not (1 <= len(groups[0]) <= 3) or any(len(x) != 3 or not x.isdigit() for x in groups[1:]):
            raise ValueError("Invalid Nova amount")
        sign = "-" if integer.startswith("-") else ""
        text = sign + "".join(groups) + "." + fraction
    elif "," in text:
        # A 1- or 2-digit suffix is a decimal comma; groups of 3 are thousands.
        # This disambiguates common Persian/European entries such as 12,50.
        left, right = text.rsplit(",", 1)
        if right.isdigit() and len(right) in (1, 2) and left.lstrip("-").isdigit():
            text = left + "." + right
        elif _GROUPED_AMOUNT.fullmatch(text):
            text = text.replace(",", "")
        else:
            raise ValueError("Invalid Nova amount")
    elif "." in text and not _PLAIN_AMOUNT.fullmatch(text):
        if _DOT_GROUPED_AMOUNT.fullmatch(text):
            text = text.replace(".", "")
        else:
            raise ValueError("Invalid Nova amount")
    if not _PLAIN_AMOUNT.fullmatch(text):
        raise ValueError("Invalid Nova amount")
    return text


def _decimal_value(value) -> Decimal:
    if isinstance(value, Decimal128):
        return value.to_decimal()
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool) or value is None:
        raise ValueError("Invalid Nova amount")
    if isinstance(value, str):
        return Decimal(_normalize_amount_text(value))
    # Numeric values from MongoDB/config may be int or float. Decimal(str(...))
    # avoids importing the binary float representation into currency math.
    return Decimal(str(value))


def amount(value) -> Decimal:
    try:
        raw = _decimal_value(value)
        if not raw.is_finite():
            raise ValueError("Invalid Nova amount")

        parts = raw.as_tuple()
        significant_exponent = parts.exponent
        significant_digits = parts.digits
        while significant_exponent < -2 and significant_digits and significant_digits[-1] == 0:
            significant_digits = significant_digits[:-1]
            significant_exponent += 1
        if significant_exponent < -2:
            raise ValueError("Nova amounts support at most two decimal places")

        # MAX_LISTING_PRICE intentionally exceeds Decimal's default 28-digit
        # context; set enough precision before quantizing to cents.
        digits = len(parts.digits)
        exponent = abs(parts.exponent)
        with localcontext() as ctx:
            ctx.prec = max(28, digits + exponent + 4)
            result = raw.quantize(CENT, rounding=ROUND_HALF_UP)
    except ValueError:
        raise
    except (InvalidOperation, TypeError, AttributeError, OverflowError) as exc:
        raise ValueError("Invalid Nova amount") from exc
    if not result.is_finite():
        raise ValueError("Invalid Nova amount")
    return result


def rounded_amount(value) -> Decimal:
    """Round a derived/statistical NOVA value for display, not user input.

    MongoDB aggregations such as $avg can legitimately produce more than two
    fractional digits. This helper must not be used to validate transactions;
    amount() intentionally continues to reject non-cent input precision.
    """
    if value is None:
        return ZERO
    try:
        raw = _decimal_value(value)
        if not raw.is_finite():
            raise ValueError("Invalid Nova amount")
        parts = raw.as_tuple()
        with localcontext() as ctx:
            ctx.prec = max(28, len(parts.digits) + abs(parts.exponent) + 4)
            result = raw.quantize(CENT, rounding=ROUND_HALF_UP)
    except ValueError:
        raise
    except (InvalidOperation, TypeError, AttributeError, OverflowError) as exc:
        raise ValueError("Invalid Nova amount") from exc
    if not result.is_finite():
        raise ValueError("Invalid Nova amount")
    return result


def dec(value) -> Decimal:
    if isinstance(value, Decimal128):
        return amount(value.to_decimal())
    if value is None:
        return ZERO
    return amount(value)


def mongo(value) -> Decimal128:
    return Decimal128(str(amount(value)))


def fmt(value) -> str:
    return f"{dec(value):,.2f}"


def subtract_amount(minuend, subtrahend) -> Decimal:
    """Subtract two NOVA values without the default Decimal precision loss."""
    left, right = amount(minuend), amount(subtrahend)
    with localcontext() as ctx:
        ctx.prec = max(28, len(left.as_tuple().digits) + len(right.as_tuple().digits) + 4)
        result = left - right
    return amount(result)


def fee_for(base, percent, cap) -> Decimal:
    base_amount, rate, ceiling = amount(base), amount(percent), amount(cap)
    # Marketplace/auction caps can be very large Decimal128 values. Keep
    # intermediate fee arithmetic outside the default Decimal context too.
    with localcontext() as ctx:
        ctx.prec = max(28, len(base_amount.as_tuple().digits) + len(rate.as_tuple().digits) + 8)
        raw = (base_amount * rate / Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)
    return min(raw, ceiling)


def parse_positive(value, *, maximum=None) -> Decimal:
    result = amount(value)
    if result <= ZERO:
        raise ValueError("Amount must be greater than zero")
    if maximum is not None and result > amount(maximum):
        raise ValueError("Amount exceeds the permitted maximum")
    return result
