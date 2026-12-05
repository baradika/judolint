from pathlib import Path

from judolint.scraping.extractor import content_hash, extract_content

FIXTURES = Path(__file__).parent / "fixtures"


def load(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_title_and_meta():
    content = extract_content(load("operator_page.html"), "https://example.test/")
    assert content.title == "Slot Gacor Maxwin - Situs Demo"
    assert content.meta_description.startswith("Slot online dengan deposit")
    assert content.canonical_url == "https://example.test/"


def test_open_graph_and_jsonld():
    content = extract_content(load("operator_page.html"), "https://example.test/")
    assert content.metadata["og_title"] == "Slot Gacor Maxwin"
    assert content.metadata["og_site_name"] == "Example Test"
    assert content.metadata.get("json_ld")


def test_script_and_style_removed():
    content = extract_content(load("operator_page.html"), "https://example.test/")
    assert "should not appear" not in content.text
    assert "color:red" not in content.text


def test_boilerplate_removed_and_deduped():
    content = extract_content(load("operator_page.html"), "https://example.test/")
    assert "Kontak kami di footer" not in content.text
    assert content.text.count("Situs judi online terpercaya") == 1


def test_headings_and_links():
    content = extract_content(load("operator_page.html"), "https://example.test/")
    assert "Slot Gacor Hari Ini" in content.headings
    internal = {link["url"] for link in content.internal_links}
    outbound = {link["url"] for link in content.outbound_links}
    assert "https://example.test/promo" in internal
    assert "https://external.test/partner" in outbound


def test_content_hash_is_stable():
    assert content_hash("abc") == content_hash("abc")
    assert content_hash("abc") != content_hash("abd")


def test_unrelated_page_has_no_indicators_from_extraction():
    content = extract_content(load("unrelated_page.html"), "https://toko.test/")
    assert "roti" in content.text
