from nova.core.presentation import small_caps_html, small_caps_text


def test_small_caps_convert_normal_bot_text():
    assert small_caps_text("Nova Wallet") == "ɴᴏᴠᴀ ᴡᴀʟʟᴇᴛ"


def test_small_caps_html_preserves_html_tags_and_wallet_literals():
    source = "<b>Nova wallet</b> <code>nova_AbC123</code>"
    assert small_caps_html(source) == "<b>ɴᴏᴠᴀ ᴡᴀʟʟᴇᴛ</b> <code>nova_AbC123</code>"


def test_small_caps_html_preserves_preformatted_blocks():
    source = "Balance <pre>Exact_ID_123</pre> Details"
    assert small_caps_html(source) == "ʙᴀʟᴀɴᴄᴇ <pre>Exact_ID_123</pre> ᴅᴇᴛᴀɪʟꜱ"


def test_small_caps_html_preserves_entities_and_search_hashtags():
    source = "<b>Transfer</b> #NOVA_TX &lt;safe&gt;"
    assert small_caps_html(source) == "<b>ᴛʀᴀɴꜱꜰᴇʀ</b> #NOVA_TX &lt;safe&gt;"
