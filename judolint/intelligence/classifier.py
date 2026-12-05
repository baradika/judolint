"""Candidate classification: deterministic rules first, AI only when justified."""

from __future__ import annotations

import json
import re

from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import select

from ..config import Settings
from ..constants import ClassificationLabel, ClassificationSource
from .deepseek import AIRequestError, DeepSeekClient
from .indicators import RuleResult, analyze_text
from .tokenharbor import AllowanceService, pause_decision, select_deepseek_free_model

SYSTEM_PROMPT = (
    "You classify a single web page for evidence of online gambling operation. "
    "Use only the supplied excerpt. Never assume facts that are not in the text. "
    "Distinguish operators, affiliates or promotions, gambling news or education, "
    "and unrelated pages. Return strict JSON only, no prose, no code fences."
)

PROMPT_TEMPLATE = """URL: {url}
TITLE: {title}
META: {meta}
DESCRIPTION: {description}

TEXT EXCERPT:
{content}

Deterministic keyword hits (context only): {indicators}

Return JSON with exactly these fields:
{{
  "classification": one of HIGH_CONFIDENCE_GAMBLING, PROBABLE_GAMBLING, AFFILIATE_OR_PROMOTION, GAMBLING_RELATED_NON_OPERATOR, NON_GAMBLING, INSUFFICIENT_EVIDENCE, UNREACHABLE,
  "confidence_score": number between 0 and 1,
  "supporting_evidence": array of short verbatim excerpts from the text,
  "matched_indicators": array of matched terms,
  "source_urls": array of source urls,
  "missing_evidence": array of strings,
  "false_positive_reason": string or null,
  "requires_human_review": true
}}
A confirmed gambling label requires explicit monetary wagering or deposit/withdrawal language in the excerpt."""

CLASSIFICATIONS = {label.value for label in ClassificationLabel}


class AIClassification(BaseModel):
    classification: ClassificationLabel
    confidence_score: float = Field(default=0.0, ge=0.0, le=1.0)
    supporting_evidence: list[str] = Field(default_factory=list)
    matched_indicators: list[str] = Field(default_factory=list)
    source_urls: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    false_positive_reason: str | None = None
    requires_human_review: bool = True

    @model_validator(mode="before")
    @classmethod
    def _normalize_keys(cls, data):
        if not isinstance(data, dict):
            return data
        data = dict(data)
        for alias, target in (
            ("label", "classification"),
            ("confidence", "confidence_score"),
            ("evidence", "supporting_evidence"),
            ("indicators", "matched_indicators"),
        ):
            if target not in data and alias in data:
                data[target] = data.pop(alias)
        return data

    @field_validator("classification", mode="before")
    @classmethod
    def _coerce(cls, value):
        text = str(value).strip().upper()
        if text in CLASSIFICATIONS:
            return text
        return ClassificationLabel.INSUFFICIENT_EVIDENCE

    @field_validator(
        "supporting_evidence",
        "matched_indicators",
        "source_urls",
        "missing_evidence",
        mode="before",
    )
    @classmethod
    def _coerce_list(cls, value):
        if value is None:
            return []
        if isinstance(value, str):
            return [value]
        return value


def select_relevant_content(text: str, rule: RuleResult, limit: int) -> str:
    if not text:
        return ""
    matched_terms = {indicator["term"] for indicator in rule.matched_indicators}
    selected: list[str] = []
    if matched_terms:
        for line in text.splitlines():
            lowered = line.lower()
            if any(term in lowered for term in matched_terms):
                selected.append(line)
    if not selected:
        selected = text.splitlines()[:40]
    joined = "\n".join(selected)
    if len(joined) < limit // 2:
        joined = text
    return joined[:limit]


def _extract_json(raw: str) -> dict:
    text = raw.strip()
    text = re.sub(r"^```(?:json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError("tidak ada objek JSON pada respons")
    return json.loads(match.group(0))


def rules_confidence(rule: RuleResult) -> float:
    mapping = {
        ClassificationLabel.HIGH_CONFIDENCE_GAMBLING: 0.85,
        ClassificationLabel.PROBABLE_GAMBLING: 0.65,
        ClassificationLabel.AFFILIATE_OR_PROMOTION: 0.5,
        ClassificationLabel.GAMBLING_RELATED_NON_OPERATOR: 0.6,
        ClassificationLabel.NON_GAMBLING: 0.2,
        ClassificationLabel.INSUFFICIENT_EVIDENCE: 0.1,
        ClassificationLabel.UNREACHABLE: 0.0,
    }
    base = mapping.get(ClassificationLabel(rule.label), 0.1)
    bonus = min(rule.score / 40.0, 0.1)
    return round(min(base + bonus, 0.95), 2)


class Classifier:
    def __init__(
        self,
        settings: Settings,
        session,
        allowance: AllowanceService,
        ai_client: DeepSeekClient,
    ) -> None:
        self.settings = settings
        self.session = session
        self.allowance = allowance
        self.ai_client = ai_client
        self._usage_recorded = False

    def current_model(self) -> tuple[str | None, str, str | None]:
        """Return (model, source, pause_reason). Empty reason means AI is allowed."""
        if not self.ai_client.is_configured():
            return None, "none", "Kunci API AI belum diset"
        if not self.settings.ai_allowance_check:
            model = self.settings.tokenharbor_model
            if not model:
                return None, "none", "Model AI belum diset"
            return model, "configured", None
        info = self.allowance.status()
        model, source = select_deepseek_free_model(info.models, self.settings.tokenharbor_model)
        paused, reason = pause_decision(info, model, source)
        return model, source, (reason if paused else None)

    def process(self, candidate, page, rule: RuleResult | None = None, force: bool = False, allow_ai: bool = True):
        from ..models import ClassificationCache

        if page is None:
            rule = rule or analyze_text("")
            return self._persist(
                candidate,
                label=ClassificationLabel.UNREACHABLE,
                confidence=0.0,
                source=ClassificationSource.RULES,
                rule=rule,
                content_hash=None,
                model=None,
                prompt_version=None,
                missing=["halaman tidak dapat diambil"],
            )

        rule = rule or analyze_text(page.text_content, page.title or "", page.meta_description or "")
        content_hash = page.content_hash

        if not page.text_content.strip():
            return self._persist(
                candidate,
                label=ClassificationLabel.INSUFFICIENT_EVIDENCE,
                confidence=rules_confidence(rule),
                source=ClassificationSource.RULES,
                rule=rule,
                content_hash=content_hash,
                model=None,
                prompt_version=None,
                missing=["konten teks kosong"],
            )

        model, source, pause_reason = self.current_model()
        ai_justified = allow_ai and rule.score >= self.settings.ai_min_rule_score

        if ai_justified and model and not pause_reason:
            cached = self._cache_lookup(ClassificationCache, candidate.normalized_url, content_hash, model)
            if cached and not force:
                self._record_usage(model, cache_hit=True, success=True, tokens=(None, None))
                cached_result = AIClassification.model_validate(cached.payload)
                return self._persist(
                    candidate,
                    label=cached_result.classification,
                    confidence=cached_result.confidence_score,
                    source=ClassificationSource.AI,
                    rule=rule,
                    content_hash=content_hash,
                    model=model,
                    prompt_version=cached.prompt_version,
                    support=cached_result.supporting_evidence,
                    indicators=cached_result.matched_indicators,
                    source_urls=cached_result.source_urls or [page.final_url],
                    missing=cached_result.missing_evidence,
                    false_positive=cached_result.false_positive_reason,
                    cache_hit=True,
                )
            try:
                ai_result = self._call_ai(model, candidate, page, rule)
            except AIRequestError as exc:
                return self._persist(
                    candidate,
                    label=ClassificationLabel(rule.label),
                    confidence=rules_confidence(rule),
                    source=ClassificationSource.RULES,
                    rule=rule,
                    content_hash=content_hash,
                    model=model,
                    prompt_version=None,
                    missing=[f"AI gagal: {exc.kind}"],
                )
            self._store_cache(
                ClassificationCache, candidate.normalized_url, content_hash, model, ai_result
            )
            return self._persist(
                candidate,
                label=ai_result.classification,
                confidence=ai_result.confidence_score,
                source=ClassificationSource.AI,
                rule=rule,
                content_hash=content_hash,
                model=model,
                prompt_version=self._prompt_version(),
                support=ai_result.supporting_evidence,
                indicators=ai_result.matched_indicators,
                source_urls=ai_result.source_urls or [page.final_url],
                missing=ai_result.missing_evidence,
                false_positive=ai_result.false_positive_reason,
            )

        reason = pause_reason or (
            "AI dilewati untuk hemat token atau sinyal di bawah ambang"
            if not ai_justified
            else None
        )
        return self._persist(
            candidate,
            label=ClassificationLabel(rule.label),
            confidence=rules_confidence(rule),
            source=ClassificationSource.RULES,
            rule=rule,
            content_hash=content_hash,
            model=None,
            prompt_version=None,
            missing=[reason] if reason else [],
            false_positive=rule.false_positive_reason,
        )

    def _prompt_version(self) -> str:
        from .. import CLASSIFICATION_PROMPT_VERSION

        return CLASSIFICATION_PROMPT_VERSION

    def _call_ai(self, model: str, candidate, page, rule: RuleResult) -> AIClassification:
        content = select_relevant_content(
            page.text_content, rule, self.settings.ai_content_char_limit
        )
        prompt = PROMPT_TEMPLATE.format(
            url=page.final_url,
            title=(page.title or "")[:300],
            meta=(page.meta_description or "")[:300],
            description=(rule.reasons[0] if rule.reasons else ""),
            content=content,
            indicators=", ".join(i["term"] for i in rule.matched_indicators[:30]),
        )
        response = self.ai_client.chat(model, SYSTEM_PROMPT, prompt)
        try:
            parsed = AIClassification.model_validate(_extract_json(response.content))
        except Exception:
            try:
                repair = self.ai_client.chat(
                    model, SYSTEM_PROMPT, "Return the same answer again as strict JSON only."
                )
                parsed = AIClassification.model_validate(_extract_json(repair.content))
                response = repair
            except Exception as exc:  # noqa: BLE001 - malformed AI output must not crash a job
                self._record_usage(
                    model,
                    cache_hit=False,
                    success=False,
                    tokens=(None, None),
                    error=f"respons AI tidak valid: {exc}",
                )
                raise AIRequestError("bad_response", "respons AI tidak sesuai skema") from exc
        self._record_usage(
            response.model,
            cache_hit=False,
            success=True,
            tokens=(response.input_tokens, response.output_tokens),
            latency_ms=response.latency_ms,
        )
        return parsed

    def _cache_lookup(self, cache_model, normalized_url, content_hash, model):
        stmt = select(cache_model).where(
            cache_model.normalized_url == normalized_url,
            cache_model.content_hash == content_hash,
            cache_model.model == model,
            cache_model.prompt_version == self._prompt_version(),
        )
        return self.session.execute(stmt).scalar_one_or_none()

    def _store_cache(self, cache_model, normalized_url, content_hash, model, ai_result) -> None:
        existing = self._cache_lookup(cache_model, normalized_url, content_hash, model)
        payload = ai_result.model_dump(mode="json")
        if existing is not None:
            existing.payload = payload
        else:
            self.session.add(
                cache_model(
                    normalized_url=normalized_url,
                    content_hash=content_hash,
                    model=model,
                    prompt_version=self._prompt_version(),
                    payload=payload,
                )
            )
        self.session.flush()

    def _record_usage(self, model, cache_hit, success, tokens, latency_ms=None, error=None) -> None:
        from ..models import AIUsage

        self.session.add(
            AIUsage(
                model=model,
                cache_hit=cache_hit,
                success=success,
                input_tokens=tokens[0],
                output_tokens=tokens[1],
                latency_ms=latency_ms,
                error=error,
            )
        )

    def _persist(
        self,
        candidate,
        *,
        label,
        confidence,
        source,
        rule,
        content_hash,
        model,
        prompt_version,
        support=None,
        indicators=None,
        source_urls=None,
        missing=None,
        false_positive=None,
        cache_hit=False,
    ):
        from .. import ANALYSIS_VERSION
        from ..models import Classification
        from datetime import datetime, timezone

        for previous in self.session.execute(
            select(Classification).where(
                Classification.candidate_id == candidate.id, Classification.is_current.is_(True)
            )
        ).scalars():
            previous.is_current = False

        classification = Classification(
            candidate_id=candidate.id,
            source=str(source),
            classification=str(label),
            confidence_score=confidence,
            supporting_evidence=support or [excerpt["text"] for excerpt in rule.excerpts][:5],
            matched_indicators=indicators or [i["term"] for i in rule.matched_indicators],
            source_urls=source_urls or [],
            missing_evidence=missing or [],
            false_positive_reason=false_positive,
            requires_human_review=True,
            model=model,
            prompt_version=prompt_version,
            content_hash=content_hash,
            analysis_version=ANALYSIS_VERSION,
            is_current=True,
        )
        self.session.add(classification)
        self.session.flush()
        candidate.latest_classification_id = classification.id
        candidate.content_hash = content_hash
        candidate.updated_at = datetime.now(timezone.utc)
        self.session.flush()
        classification.was_cache_hit = cache_hit
        return classification
