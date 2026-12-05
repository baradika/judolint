"""Discovery, scraping, evidence, and classification pipeline."""

from __future__ import annotations

import hashlib
import logging
import os
from datetime import datetime, timezone
from types import SimpleNamespace

from sqlalchemy import select

from . import ANALYSIS_VERSION
from .constants import POSITIVE_LABELS
from .evidence import store_content_evidence
from .intelligence.classifier import Classifier
from .intelligence.indicators import analyze_text
from .keywords import QueryGenerationOptions, generate_queries
from .models import (
    Candidate,
    CandidateSource,
    Classification,
    DiscoveredURL,
    Evidence,
    ScrapedPage,
    SearchQuery,
)
from .normalization import InvalidURLError, normalize_url
from .scraping.extractor import content_hash
from .services import Services
from .url_safety import is_safe_target

logger = logging.getLogger("judolint.pipeline")


class JobPaused(Exception):
    pass


class JobCancelled(Exception):
    pass


DEFAULT_STATS = {
    "search_queries": 0,
    "discovered_results": 0,
    "unique_candidates": 0,
    "scraped_pages": 0,
    "failed_urls": 0,
    "ai_classifications": 0,
    "cached_classifications": 0,
    "rule_classifications": 0,
    "subdomains_found": 0,
    "subdomains_added": 0,
    "approved_candidates": 0,
}


class DiscoveryPipeline:
    def __init__(self, services: Services, session) -> None:
        self.services = services
        self.settings = services.settings
        self.session = session

    def run(self, job, control, progress) -> None:
        stats = dict(DEFAULT_STATS)
        stats.update(job.stats or {})
        job.stats = stats
        job.progress_message = "menyiapkan query"
        self.session.flush()

        options = job.options or {}
        query_options = QueryGenerationOptions(
            categories=options.get("categories", ["direct", "slang", "numeric", "transaction", "curated"]),
            extra_terms=options.get("extra_terms", []),
            max_queries=options.get("query_limit", 10),
        )
        generated = generate_queries(query_options)
        query_rows = self._persist_queries(generated)
        stats["search_queries"] = len(query_rows)
        self.session.flush()

        provider_names = job.providers or ["tavily"]
        max_results = options.get("max_results", self.settings.discovery_default_max_results)
        scrape = options.get("scrape", True)
        analyze = options.get("analyze", True)
        render = options.get("render", True)
        max_pages = options.get("max_pages_per_domain")
        max_depth = options.get("max_crawl_depth")

        control()
        job.progress_message = "menjalankan discovery"
        self.session.flush()

        candidate_ids: set[int] = set()

        def on_result(result) -> None:
            control()
            stats["discovered_results"] += 1
            candidate, is_new = self._ingest_result(result, job)
            if candidate is None:
                return
            if is_new:
                stats["unique_candidates"] += 1
            candidate_ids.add(candidate.id)
            job.stats = stats

        outcome = self.services.discovery.run(
            queries=[row.query_text for row in query_rows],
            provider_names=provider_names,
            max_results=max_results,
            on_result=on_result,
            should_stop=lambda: self._stop_requested(control),
        )
        if outcome.provider_errors:
            stats["provider_errors"] = [
                {"provider": provider, "error": error}
                for provider, error in outcome.provider_errors
            ]
        job.stats = stats
        self.session.flush()

        if options.get("expand_subdomains"):
            job.progress_message = "memperluas subdomain"
            job.stats = stats
            self.session.commit()
            candidate_ids.update(self._expand_subdomains(job, candidate_ids, stats))
            job.stats = stats
            self.session.commit()

        if not scrape:
            job.stats = stats
            return

        classifier = Classifier(
            self.settings, self.session, self.services.allowance, self.services.ai_client
        )
        pending = [cid for cid in candidate_ids if self._needs_processing(cid, analyze)]
        if options.get("process_pending"):
            extra = [
                cid
                for (cid,) in self.session.execute(select(Candidate.id)).all()
                if cid not in candidate_ids and self._needs_processing(cid, analyze)
            ]
            pending.extend(extra)
        total = len(pending)
        for index, candidate_id in enumerate(pending, start=1):
            control()
            job.progress_message = f"scraping kandidat {index}/{total}"
            job.stats = stats
            self.session.flush()
            try:
                self._process_candidate(candidate_id, classifier, stats, analyze, max_pages, max_depth, render)
            except (JobPaused, JobCancelled):
                raise
            except Exception:  # noqa: BLE001 - one bad candidate must not abort the job
                logger.exception("kandidat %s gagal diproses", candidate_id)
                self.session.rollback()
                stats["failed_urls"] += 1
                job.stats = stats
                self.session.commit()

    def _process_candidate(self, candidate_id, classifier, stats, analyze, max_pages, max_depth, render):
        candidate = self.session.get(Candidate, candidate_id)
        if candidate is None:
            return
        pages = self._scrape_candidate(candidate, max_pages, max_depth, render)
        if not pages:
            self._process_metadata(candidate, classifier, stats, analyze)
            return
        stats["scraped_pages"] += len(pages)
        primary = pages[0]
        rule = analyze_text(primary.text_content, primary.title or "", primary.meta_description or "")
        store_content_evidence(self.session, candidate, primary, rule, ANALYSIS_VERSION)
        if analyze:
            classification = classifier.process(candidate, primary, rule=rule)
            if classification.source == "ai":
                if getattr(classification, "was_cache_hit", False):
                    stats["cached_classifications"] += 1
                else:
                    stats["ai_classifications"] += 1
            else:
                stats["rule_classifications"] += 1
            self.session.commit()
            self._capture_screenshot(candidate, primary, classification)
        self.session.commit()

    def _process_metadata(self, candidate, classifier, stats, analyze) -> None:
        text = "\n".join(
            f"{source.title or ''} {source.snippet or ''}".strip()
            for source in candidate.sources
        ).strip()
        rule = analyze_text(text)
        if not (analyze and rule.score > 0):
            stats["failed_urls"] += 1
            return
        page_hash = hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()
        self.session.add(
            Evidence(
                candidate_id=candidate.id,
                page_id=None,
                kind="search_result",
                excerpt=text[:1000],
                source_url=candidate.fetch_url,
                matched_keywords=[item["term"] for item in rule.matched_indicators],
                indicator_categories=rule.categories,
                content_hash=page_hash,
                analysis_version=ANALYSIS_VERSION,
            )
        )
        page = SimpleNamespace(
            text_content=text,
            title="",
            meta_description="",
            content_hash=page_hash,
            final_url=candidate.fetch_url,
        )
        classification = classifier.process(candidate, page, rule=rule, allow_ai=False)
        if classification.source == "ai":
            stats["ai_classifications"] += 1
        else:
            stats["rule_classifications"] += 1

    def _expand_subdomains(self, job, candidate_ids: set[int], stats) -> set[int]:
        if not candidate_ids:
            return set()
        hosts = sorted(
            {
                host
                for (host,) in self.session.execute(
                    select(Candidate.host).where(Candidate.id.in_(candidate_ids))
                ).all()
            }
        )[: self.settings.subdomain_expand_domains]

        added: set[int] = set()
        for host in hosts:
            subdomains = self.services.subdomains.enumerate(host)
            if not subdomains:
                continue
            stats["subdomains_found"] += len(subdomains)
            for subdomain in subdomains:
                url = f"https://{subdomain}"
                try:
                    normalized = normalize_url(url)
                except InvalidURLError:
                    continue
                existing = self.session.execute(
                    select(Candidate.id).where(Candidate.normalized_url == normalized.normalized)
                ).first()
                if existing is not None:
                    continue
                discovered = DiscoveredURL(
                    job_id=job.id,
                    search_query_id=None,
                    provider="crt.sh",
                    query_text=f"subdomain:{host}",
                    result_url=url,
                    normalized_url=normalized.normalized,
                )
                self.session.add(discovered)
                self.session.flush()
                candidate = Candidate(
                    original_url=url,
                    normalized_url=normalized.normalized,
                    fetch_url=normalized.fetch_url,
                    host=normalized.host,
                    path=normalized.path,
                    source_count=1,
                )
                self.session.add(candidate)
                self.session.flush()
                self.session.add(
                    CandidateSource(
                        candidate_id=candidate.id,
                        discovered_url_id=discovered.id,
                        provider="crt.sh",
                        query_text=f"subdomain:{host}",
                    )
                )
                added.add(candidate.id)
                stats["subdomains_added"] += 1
            self.session.commit()
        return added

    def _needs_processing(self, candidate_id: int, analyze: bool) -> bool:
        current = self.session.execute(
            select(Classification.id).where(
                Classification.candidate_id == candidate_id,
                Classification.is_current.is_(True),
            ).limit(1)
        ).first()
        if current is not None:
            return False
        has_page = self.session.execute(
            select(ScrapedPage.id).where(ScrapedPage.candidate_id == candidate_id).limit(1)
        ).first()
        if has_page is None:
            return True
        return analyze

    def _persist_queries(self, generated) -> list[SearchQuery]:
        rows: list[SearchQuery] = []
        for query in generated:
            existing = self.session.execute(
                select(SearchQuery).where(SearchQuery.query_text == query.text)
            ).scalar_one_or_none()
            if existing is None:
                existing = SearchQuery(
                    query_text=query.text, category=query.category, priority=query.priority
                )
                self.session.add(existing)
                self.session.flush()
            existing.run_count = (existing.run_count or 0) + 1
            existing.last_run_at = datetime.now(timezone.utc)
            rows.append(existing)
        return rows

    def _ingest_result(self, result, job) -> tuple[Candidate | None, bool]:
        try:
            normalized = normalize_url(result.url)
        except InvalidURLError:
            return None, False

        already = self.session.execute(
            select(DiscoveredURL).where(
                DiscoveredURL.job_id == job.id,
                DiscoveredURL.provider == result.provider,
                DiscoveredURL.query_text == result.query,
                DiscoveredURL.result_url == result.url,
            )
        ).scalar_one_or_none()
        if already is not None:
            return None, False

        discovered = DiscoveredURL(
            job_id=job.id,
            search_query_id=None,
            provider=result.provider,
            query_text=result.query,
            result_url=result.url,
            normalized_url=normalized.normalized,
            title=result.title,
            snippet=result.snippet,
            score=result.score,
            rank=result.rank,
        )
        self.session.add(discovered)
        self.session.flush()

        candidate = self.session.execute(
            select(Candidate).where(Candidate.normalized_url == normalized.normalized)
        ).scalar_one_or_none()
        is_new = candidate is None
        if candidate is None:
            candidate = Candidate(
                original_url=result.url,
                normalized_url=normalized.normalized,
                fetch_url=normalized.fetch_url,
                host=normalized.host,
                path=normalized.path,
                source_count=0,
            )
            self.session.add(candidate)
            self.session.flush()

        candidate.source_count = (candidate.source_count or 0) + 1
        self.session.add(
            CandidateSource(
                candidate_id=candidate.id,
                discovered_url_id=discovered.id,
                provider=result.provider,
                query_text=result.query,
                title=result.title,
                snippet=result.snippet,
            )
        )
        self.session.flush()
        return candidate, is_new

    def _scrape_candidate(self, candidate, max_pages, max_depth, render) -> list[ScrapedPage]:
        allowed, _reason = is_safe_target(
            candidate.fetch_url, allow_private=self.settings.allow_private_network
        )
        if not allowed:
            return []

        crawl_pages = self.services.crawler.crawl(
            candidate.fetch_url,
            max_pages=max_pages,
            max_depth=max_depth,
            render=render,
            should_stop=None,
        )
        stored: list[ScrapedPage] = []
        for crawl_page in crawl_pages:
            if crawl_page.error or crawl_page.skipped_reason:
                continue
            text = crawl_page.extracted.text
            page_hash = content_hash(text)
            existing = self.session.execute(
                select(ScrapedPage).where(
                    ScrapedPage.candidate_id == candidate.id,
                    ScrapedPage.final_url == crawl_page.final_url,
                    ScrapedPage.content_hash == page_hash,
                )
            ).scalar_one_or_none()
            if existing is not None:
                stored.append(existing)
                continue
            page = ScrapedPage(
                candidate_id=candidate.id,
                url=crawl_page.url,
                final_url=crawl_page.final_url,
                http_status=crawl_page.status,
                content_type=crawl_page.content_type,
                title=crawl_page.extracted.title,
                meta_description=crawl_page.extracted.meta_description,
                canonical_url=crawl_page.extracted.canonical_url,
                headings=crawl_page.extracted.headings,
                text_content=text,
                links=[link["url"] for link in crawl_page.extracted.internal_links][:100],
                outbound_references=[link["url"] for link in crawl_page.extracted.outbound_links][:50],
                metadata_json=crawl_page.extracted.metadata,
                redirect_chain=crawl_page.redirect_chain,
                content_hash=page_hash,
                rendered=crawl_page.rendered,
                depth=crawl_page.depth,
            )
            self.session.add(page)
            self.session.flush()
            stored.append(page)
        return stored

    def _capture_screenshot(self, candidate, page, classification) -> None:
        if classification.classification not in {str(label) for label in POSITIVE_LABELS}:
            return
        if not self.services.renderer.is_available():
            return
        screenshot_dir = os.path.join(self.settings.evidence_dir, "screenshots")
        os.makedirs(screenshot_dir, exist_ok=True)
        path = os.path.join(screenshot_dir, f"candidate_{candidate.id}.png")
        try:
            rendered = self.services.renderer.render(page.final_url, screenshot_path=path)
        except Exception:
            return
        from .models import Evidence

        self.session.add(
            Evidence(
                candidate_id=candidate.id,
                page_id=page.id,
                kind="screenshot",
                excerpt=f"tangkapan layar {page.final_url}",
                source_url=page.final_url,
                matched_keywords=[],
                indicator_categories=[],
                screenshot_path=rendered.screenshot_path,
                content_hash=page.content_hash,
                analysis_version=ANALYSIS_VERSION,
            )
        )

    @staticmethod
    def _stop_requested(control) -> bool:
        try:
            control()
        except (JobPaused, JobCancelled):
            return True
        return False


def analyze_candidate_now(services: Services, session, candidate, force: bool = False):
    """Scrape and classify a single candidate on demand."""
    pipeline = DiscoveryPipeline(services, session)
    pages = pipeline._scrape_candidate(candidate, None, None, render=True)
    classifier = Classifier(
        services.settings, session, services.allowance, services.ai_client
    )
    if not pages:
        rule = analyze_text("")
        return classifier.process(candidate, None, rule=rule, force=force)
    primary = pages[0]
    rule = analyze_text(primary.text_content, primary.title or "", primary.meta_description or "")
    store_content_evidence(session, candidate, primary, rule, ANALYSIS_VERSION)
    classification = classifier.process(candidate, primary, rule=rule, force=force)
    pipeline._capture_screenshot(candidate, primary, classification)
    session.flush()
    return classification
