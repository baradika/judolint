import json

from judolint.constants import ClassificationLabel, ClassificationSource
from judolint.intelligence.classifier import Classifier
from judolint.intelligence.deepseek import AIRequestError, AIResponse
from judolint.intelligence.tokenharbor import AllowanceInfo
from judolint.models import AIUsage, Candidate, ClassificationCache, ScrapedPage
from judolint.scraping.extractor import content_hash

OPERATOR_TEXT = (
    "Situs judi online terpercaya. Slot online gacor. "
    "Deposit QRIS cepat dan withdraw mudah. Jackpot harian."
)
UNRELATED_TEXT = "Toko roti menjual kue ulang tahun dan pastry segar."
AI_PAYLOAD = {
    "classification": "HIGH_CONFIDENCE_GAMBLING",
    "confidence_score": 0.9,
    "supporting_evidence": ["Deposit QRIS cepat dan withdraw mudah"],
    "matched_indicators": ["judi online", "deposit qris"],
    "source_urls": [],
    "missing_evidence": [],
    "false_positive_reason": None,
    "requires_human_review": True,
}


class FakeAllowance:
    def __init__(self, available=True, exhausted=False, enabled=True, error=None):
        self.info = AllowanceInfo(
            available=available,
            exhausted=exhausted,
            models_enabled=enabled,
            models=["deepseek-v4.1-flash:free"] if available else [],
            used_pct=10,
            error=error,
            error_kind="x" if error else None,
        )

    def status(self, force=False):
        return self.info


class FakeAI:
    def __init__(self, payload=None, error=None, configured=True):
        self.payload = payload or AI_PAYLOAD
        self.error = error
        self.configured = configured
        self.calls = []

    def is_configured(self):
        return self.configured

    def chat(self, model, system, user, max_tokens=None):
        self.calls.append(model)
        if self.error:
            raise self.error
        return AIResponse(
            content=json.dumps(self.payload),
            model=model,
            input_tokens=120,
            output_tokens=40,
            latency_ms=5,
        )


def make_candidate(session, url="https://situs.test/", normalized="situs.test"):
    candidate = Candidate(
        original_url=url,
        normalized_url=normalized,
        fetch_url=url,
        host="situs.test",
        path="/",
        source_count=1,
    )
    session.add(candidate)
    session.flush()
    return candidate


def make_page(text, title="", meta=""):
    return ScrapedPage(
        candidate_id=0,
        url="https://situs.test/",
        final_url="https://situs.test/",
        http_status=200,
        content_type="text/html",
        title=title,
        meta_description=meta,
        text_content=text,
        content_hash=content_hash(text),
    )


def make_classifier(session, allowance=None, ai=None, settings=None):
    from judolint.config import Settings

    settings = settings or Settings(database_url="sqlite:///:memory:", tokenharbor_api_key="k")
    return Classifier(settings, session, allowance or FakeAllowance(), ai or FakeAI())


def test_ai_paused_uses_rules(session):
    candidate = make_candidate(session)
    page = make_page(OPERATOR_TEXT)
    classifier = make_classifier(session, allowance=FakeAllowance(exhausted=True))
    result = classifier.process(candidate, page)
    session.flush()
    assert result.source == ClassificationSource.RULES
    assert result.classification == ClassificationLabel.HIGH_CONFIDENCE_GAMBLING


def test_ai_used_when_available(session):
    candidate = make_candidate(session)
    page = make_page(OPERATOR_TEXT)
    ai = FakeAI()
    classifier = make_classifier(session, ai=ai)
    result = classifier.process(candidate, page)
    session.flush()
    assert result.source == ClassificationSource.AI
    assert result.classification == ClassificationLabel.HIGH_CONFIDENCE_GAMBLING
    assert len(ai.calls) == 1
    assert session.query(ClassificationCache).count() == 1
    assert session.query(AIUsage).count() == 1


def test_cache_prevents_second_ai_call(session):
    candidate = make_candidate(session)
    page = make_page(OPERATOR_TEXT)
    ai = FakeAI()
    classifier = make_classifier(session, ai=ai)
    classifier.process(candidate, page)
    session.flush()
    classifier.process(candidate, page)
    session.flush()
    assert len(ai.calls) == 1
    assert session.query(AIUsage).filter(AIUsage.cache_hit.is_(True)).count() == 1


def test_force_bypasses_cache(session):
    candidate = make_candidate(session)
    page = make_page(OPERATOR_TEXT)
    ai = FakeAI()
    classifier = make_classifier(session, ai=ai)
    classifier.process(candidate, page)
    session.flush()
    classifier.process(candidate, page, force=True)
    session.flush()
    assert len(ai.calls) == 2


def test_ai_failure_falls_back_to_rules(session):
    candidate = make_candidate(session)
    page = make_page(OPERATOR_TEXT)
    ai = FakeAI(error=AIRequestError("timeout", "slow"))
    classifier = make_classifier(session, ai=ai)
    result = classifier.process(candidate, page)
    session.flush()
    assert result.source == ClassificationSource.RULES
    assert any("AI gagal" in item for item in result.missing_evidence)


def test_no_ai_when_no_signal(session):
    candidate = make_candidate(session)
    page = make_page(UNRELATED_TEXT)
    ai = FakeAI()
    classifier = make_classifier(session, ai=ai)
    result = classifier.process(candidate, page)
    session.flush()
    assert ai.calls == []
    assert result.classification == ClassificationLabel.NON_GAMBLING


def test_weak_signal_skips_ai(session):
    candidate = make_candidate(session)
    page = make_page("promo gacor untuk semua pembeli")
    ai = FakeAI()
    classifier = make_classifier(session, ai=ai)
    classifier.process(candidate, page)
    session.flush()
    assert ai.calls == []


def test_unreachable_page(session):
    candidate = make_candidate(session)
    classifier = make_classifier(session)
    result = classifier.process(candidate, None)
    session.flush()
    assert result.classification == ClassificationLabel.UNREACHABLE


def test_previous_classification_marked_not_current(session):
    candidate = make_candidate(session)
    page = make_page(OPERATOR_TEXT)
    classifier = make_classifier(session)
    first = classifier.process(candidate, page)
    session.flush()
    second = classifier.process(candidate, make_page(OPERATOR_TEXT + " tambahan"), force=True)
    session.flush()
    session.refresh(first)
    assert first.is_current is False
    assert second.is_current is True


def test_ai_alternate_keys_coerced(session):
    candidate = make_candidate(session)
    page = make_page(OPERATOR_TEXT)
    ai = FakeAI(payload={"label": "probable_gambling", "confidence": 0.6, "evidence": ["x"]})
    classifier = make_classifier(session, ai=ai)
    result = classifier.process(candidate, page)
    session.flush()
    assert result.source == "ai"
    assert result.classification == ClassificationLabel.PROBABLE_GAMBLING


def test_ai_invalid_schema_falls_back(session):
    candidate = make_candidate(session)
    page = make_page(OPERATOR_TEXT)
    ai = FakeAI(payload={"nope": True})
    classifier = make_classifier(session, ai=ai)
    result = classifier.process(candidate, page)
    session.flush()
    assert result.source == "rules"
    assert any("AI gagal" in item for item in result.missing_evidence)
