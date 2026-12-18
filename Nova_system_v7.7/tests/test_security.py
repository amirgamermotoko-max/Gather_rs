import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

import pytest
from nova.core.security import validate_init_data

TOKEN = "123456:TEST_TOKEN_FOR_UNIT_TESTS"


def signed_init_data(user=None, auth_date=None):
    pairs = {
        "auth_date": str(auth_date or int(time.time())),
        "user": json.dumps(user or {"id": 987654321, "first_name": "Nova Tester"}, separators=(",", ":")),
        "query_id": "AAEAAAE",
    }
    data_check = "\n".join(f"{key}={value}" for key, value in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
    pairs["hash"] = hmac.new(secret, data_check.encode(), hashlib.sha256).hexdigest()
    return urlencode(pairs)


def test_valid_telegram_init_data():
    result = validate_init_data(signed_init_data(), TOKEN)
    assert result["user"]["id"] == 987654321


def test_expired_init_data_is_rejected():
    stale = int(time.time()) - 200_000
    with pytest.raises(ValueError, match="expired"):
        validate_init_data(signed_init_data(auth_date=stale), TOKEN)


def test_tampered_init_data_is_rejected():
    payload = signed_init_data().replace("Nova+Tester", "Attacker")
    with pytest.raises(ValueError, match="signature"):
        validate_init_data(payload, TOKEN)


def test_duplicate_query_parameters_are_rejected():
    payload = signed_init_data() + "&auth_date=1"
    with pytest.raises(ValueError, match="duplicate"):
        validate_init_data(payload, TOKEN)
