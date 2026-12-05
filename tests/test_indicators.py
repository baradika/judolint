from judolint.constants import ClassificationLabel
from judolint.intelligence.indicators import analyze_text

OPERATOR_TEXT = (
    "Situs judi online terpercaya. Slot online gacor dengan maxwin besar. "
    "Deposit QRIS cepat, withdraw mudah, bonus new member menanti. "
    "Daftar sekarang dan klaim jackpot harian."
)

NAMED_OPERATOR = "slot online resmi dengan taruhan bola dan deposit via pulsa"

AFFILIATE_TEXT = (
    "Kumpulan link alternatif slot gacor dan pola gacor hari ini. "
    "Referral member dapat bonus deposit dan cashback."
)

NUMERIC_TEXT = "Promo 333 999 untuk semua pembelian produk elektronik rumah tangga"

NEWS_TEXT = (
    "Berita hari ini: polisi menangkap pelaku judi online di Jakarta. "
    "Kasus judi slot online ini sedang diselidiki. Dampak negatif kecanduan judi."
)

UNRELATED_TEXT = "Toko roti menyediakan kue ulang tahun dan pastry segar setiap hari."


def test_operator_requires_monetary_signal():
    result = analyze_text(OPERATOR_TEXT, title="Slot Gacor")
    assert result.label == ClassificationLabel.HIGH_CONFIDENCE_GAMBLING
    assert result.score > 0
    assert result.excerpts


def test_named_operator_high_confidence():
    result = analyze_text(NAMED_OPERATOR)
    assert result.label == ClassificationLabel.HIGH_CONFIDENCE_GAMBLING


def test_affiliate_or_promotion():
    result = analyze_text(AFFILIATE_TEXT)
    assert result.label == ClassificationLabel.AFFILIATE_OR_PROMOTION


def test_numeric_only_is_insufficient():
    result = analyze_text(NUMERIC_TEXT)
    assert result.label == ClassificationLabel.INSUFFICIENT_EVIDENCE
    assert result.false_positive_reason


def test_gambling_news_is_non_operator():
    result = analyze_text(NEWS_TEXT)
    assert result.label == ClassificationLabel.GAMBLING_RELATED_NON_OPERATOR


def test_unrelated_is_non_gambling():
    result = analyze_text(UNRELATED_TEXT)
    assert result.label == ClassificationLabel.NON_GAMBLING


def test_empty_is_insufficient():
    result = analyze_text("")
    assert result.label == ClassificationLabel.INSUFFICIENT_EVIDENCE


def test_keyword_only_direct_is_not_confirmed():
    # A direct term without money movement must not be HIGH_CONFIDENCE.
    result = analyze_text("artikel tentang slot online dan casino online")
    assert result.label != ClassificationLabel.HIGH_CONFIDENCE_GAMBLING


def test_matched_indicators_and_categories():
    result = analyze_text(OPERATOR_TEXT)
    terms = {indicator["term"] for indicator in result.matched_indicators}
    assert "judi online" in terms
    assert "monetary" in result.categories
