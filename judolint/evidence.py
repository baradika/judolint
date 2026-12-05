"""Persist evidence records derived from extracted page content."""

from __future__ import annotations

from .intelligence.indicators import RuleResult
from .models import Candidate, Evidence, ScrapedPage


def store_content_evidence(
    session,
    candidate: Candidate,
    page: ScrapedPage,
    rule: RuleResult,
    analysis_version: str,
) -> list[Evidence]:
    records: list[Evidence] = []

    if page.title or page.meta_description:
        records.append(
            Evidence(
                candidate_id=candidate.id,
                page_id=page.id,
                kind="metadata",
                excerpt=(page.title or "")[:500],
                source_url=page.final_url,
                matched_keywords=[],
                indicator_categories=[],
                content_hash=page.content_hash,
                analysis_version=analysis_version,
            )
        )

    if rule.matched_indicators:
        for excerpt in rule.excerpts:
            records.append(
                Evidence(
                    candidate_id=candidate.id,
                    page_id=page.id,
                    kind="keyword",
                    excerpt=excerpt.get("text", "")[:1000],
                    source_url=page.final_url,
                    matched_keywords=excerpt.get("matched", []),
                    indicator_categories=rule.categories,
                    content_hash=page.content_hash,
                    analysis_version=analysis_version,
                )
            )
        if not rule.excerpts:
            records.append(
                Evidence(
                    candidate_id=candidate.id,
                    page_id=page.id,
                    kind="keyword",
                    excerpt=f"Indikator terdeteksi: {', '.join(i['term'] for i in rule.matched_indicators[:20])}",
                    source_url=page.final_url,
                    matched_keywords=[i["term"] for i in rule.matched_indicators],
                    indicator_categories=rule.categories,
                    content_hash=page.content_hash,
                    analysis_version=analysis_version,
                )
            )

    for record in records:
        session.add(record)
    return records
