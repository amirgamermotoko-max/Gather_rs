from datetime import datetime, timezone

from nova.core.logging import _audit_message, _search_tags


def test_transaction_logs_have_searchable_broad_and_specific_keywords():
    tags = _search_tags("TX", "Mines round · Lost", {"Player": 123456, "Game": "game_123"})
    assert "#NOVA_TX" in tags
    assert "#MINES" in tags
    assert "#MINES_ROUND_LOST" in tags
    assert "#U123456" in tags
    admin_tags = _search_tags("ADMIN", "ngive", {"Admin": 123456, "target_user_id": 654321})
    assert "#U123456" in admin_tags
    assert "#U654321" in admin_tags


def test_audit_message_has_small_caps_hierarchy_and_escaped_details():
    message = _audit_message(
        "TRANSACTION · TRANSFER", "TX", "Transfer",
        {"From": 123, "Comment": "<unsafe>"}, datetime.now(timezone.utc), "op_123",
    )
    assert "#NOVA_TX" in message
    assert "#TRANSFER" in message
    assert "ɴᴏᴠᴀ" in message
    assert "&lt;unsafe&gt;" in message
    assert "<unsafe>" not in message


def test_long_audit_log_truncates_between_complete_html_lines():
    message = _audit_message(
        "TRANSACTION · VERBOSE", "TX", "Transfer",
        {f"Field {index}": "<value>" * 200 for index in range(20)},
        datetime.now(timezone.utc), "op_123",
    )
    assert len(message) <= 3900
    assert message.count("<b>") == message.count("</b>")
    assert message.count("<code>") == message.count("</code>")
    assert message.endswith("…")
