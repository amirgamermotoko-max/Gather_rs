from pathlib import Path

from nova.api.media_paths import resolve_thumbnail_path


def test_resolves_documented_relative_thumbnail_path(tmp_path):
    media = tmp_path / "shared_media"
    thumbs = media / "thumbnails"
    thumbs.mkdir(parents=True)
    file = thumbs / "card_123.webp"
    file.write_bytes(b"webp")

    assert resolve_thumbnail_path("thumbnails/card_123.webp", media, thumbs) == file.resolve()


def test_resolves_filename_only_legacy_path(tmp_path):
    media = tmp_path / "shared_media"
    thumbs = media / "thumbnails"
    thumbs.mkdir(parents=True)
    file = thumbs / "card_123.jpg"
    file.write_bytes(b"jpg")

    assert resolve_thumbnail_path("card_123.jpg", media, thumbs) == file.resolve()


def test_resolves_absolute_path_only_inside_thumbnail_root(tmp_path):
    media = tmp_path / "shared_media"
    thumbs = media / "thumbnails"
    thumbs.mkdir(parents=True)
    file = thumbs / "card_123.png"
    file.write_bytes(b"png")

    assert resolve_thumbnail_path(str(file), media, thumbs) == file.resolve()


def test_accepts_prefixed_paths_and_encoded_spaces(tmp_path):
    media = tmp_path / "shared_media"
    thumbs = media / "thumbnails"
    thumbs.mkdir(parents=True)
    file = thumbs / "special card.gif"
    file.write_bytes(b"gif")

    assert resolve_thumbnail_path("shared_media/thumbnails/special%20card.gif", media, thumbs) == file.resolve()


def test_rejects_path_traversal_unsupported_types_and_remote_urls(tmp_path):
    media = tmp_path / "shared_media"
    thumbs = media / "thumbnails"
    thumbs.mkdir(parents=True)
    outside = tmp_path / "outside.webp"
    outside.write_bytes(b"outside")

    assert resolve_thumbnail_path("../outside.webp", media, thumbs) is None
    assert resolve_thumbnail_path(str(outside), media, thumbs) is None
    assert resolve_thumbnail_path("thumbnails/file.svg", media, thumbs) is None
    assert resolve_thumbnail_path("https://example.com/card.webp", media, thumbs) is None


def test_resolves_absolute_path_inside_media_root(tmp_path):
    media = tmp_path / "shared_media"
    media.mkdir(parents=True)
    thumbs = media / "thumbnails"
    thumbs.mkdir()
    file = media / "legacy_card.webp"
    file.write_bytes(b"webp")

    assert resolve_thumbnail_path(str(file), media, thumbs) == file.resolve()


def test_resolves_url_style_leading_slash_thumbnail_path(tmp_path):
    media = tmp_path / "shared_media"
    thumbs = media / "thumbnails"
    thumbs.mkdir(parents=True)
    file = thumbs / "card_123.webp"
    file.write_bytes(b"webp")

    assert resolve_thumbnail_path("/thumbnails/card_123.webp", media, thumbs) == file.resolve()


def test_resolves_path_from_legacy_thumbnail_object(tmp_path):
    media = tmp_path / "shared_media"
    thumbs = media / "thumbnails"
    thumbs.mkdir(parents=True)
    file = thumbs / "card_456.avif"
    file.write_bytes(b"avif")

    assert resolve_thumbnail_path({"file_path": "thumbnails/card_456.avif"}, media, thumbs) == file.resolve()


def test_rejects_symlink_that_escapes_media_root(tmp_path):
    media = tmp_path / "shared_media"
    thumbs = media / "thumbnails"
    thumbs.mkdir(parents=True)
    outside = tmp_path / "private.webp"
    outside.write_bytes(b"private")
    link = thumbs / "card_link.webp"
    link.symlink_to(outside)

    assert resolve_thumbnail_path("thumbnails/card_link.webp", media, thumbs) is None
