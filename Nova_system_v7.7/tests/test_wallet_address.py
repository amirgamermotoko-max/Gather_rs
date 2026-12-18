import re
from nova.core.identity import new_wallet_address


def test_wallet_address_has_fixed_format_and_base58_payload():
    for _ in range(100):
        address = new_wallet_address()
        assert len(address) == 32
        assert re.fullmatch(r"nova_[1-9A-HJ-NP-Za-km-z]{27}", address)
