"""Deterministic keyword data and search-query generation.

Query generation never calls an AI provider. The keyword groups below feed both
the query generator and the rule-based indicator matcher.
"""

from __future__ import annotations

from dataclasses import dataclass, field

DIRECT_TERMS = [
    "judi online",
    "slot online",
    "togel online",
    "casino online",
    "sportsbook",
    "betting online",
    "live casino",
    "taruhan bola",
    "poker online",
    "bandar togel",
    "agen slot",
    "situs judi",
    "judi slot",
]

SLANG_TERMS = [
    "gacor",
    "slot gacor",
    "maxwin",
    "jackpot",
    "gampang menang",
    "rtp live",
    "rtp tinggi",
    "wd",
    "jp",
    "rungkad",
    "scatter",
    "free spin",
    "bonus new member",
    "link alternatif",
    "pola gacor",
]

NUMERIC_TERMS = ["333", "999", "777", "88", "99"]

TRANSACTION_TERMS = [
    "deposit qris",
    "deposit pulsa",
    "deposit bank",
    "withdraw",
    "bonus deposit",
    "cashback",
    "saldo akun",
    "referral member",
    "jackpot harian",
]

# Curated contextual queries. Numeric tokens are always paired with a stronger
# contextual term; numeric patterns alone are weak signals.
CURATED_QUERIES = [
    ('"333" "slot gacor"', "numeric_slang"),
    ('"999" "maxwin"', "numeric_slang"),
    ('"333" "deposit" "wd"', "numeric_transaction"),
    ('"999" "rtp live"', "numeric_slang"),
    ('"slot gacor" "qris"', "slang_transaction"),
    ('"link alternatif" "casino online"', "direct_slang"),
    ('"bonus new member" "slot"', "slang_transaction"),
    ('"jp" "wd lancar" "rtp"', "slang_transaction"),
    ('"777" "togel online"', "numeric_direct"),
    ('"maxwin" "deposit pulsa"', "numeric_transaction"),
]

# Keyword groups used by the rule engine.
DIRECT_INDICATORS = set(DIRECT_TERMS)
SLANG_INDICATORS = set(SLANG_TERMS)
TRANSACTION_INDICATORS = set(TRANSACTION_TERMS)
NUMERIC_INDICATORS = set(NUMERIC_TERMS)


@dataclass(frozen=True)
class GeneratedQuery:
    text: str
    category: str
    priority: int


@dataclass
class QueryGenerationOptions:
    categories: list[str] = field(
        default_factory=lambda: ["direct", "slang", "numeric", "transaction", "curated"]
    )
    extra_terms: list[str] = field(default_factory=list)
    max_queries: int = 200


def _quote(term: str) -> str:
    return f'"{term}"'


def generate_queries(options: QueryGenerationOptions | None = None) -> list[GeneratedQuery]:
    options = options or QueryGenerationOptions()
    enabled = set(options.categories)
    results: dict[str, GeneratedQuery] = {}

    def add(text: str, category: str, priority: int) -> None:
        if text not in results:
            results[text] = GeneratedQuery(text=text, category=category, priority=priority)

    if "direct" in enabled:
        for term in DIRECT_TERMS:
            add(_quote(term), "direct", 10)

    if "slang" in enabled:
        for term in SLANG_TERMS:
            add(_quote(term), "slang", 40)

    if "transaction" in enabled:
        for term in TRANSACTION_TERMS:
            add(_quote(term), "transaction", 45)

    if "numeric" in enabled:
        for number in NUMERIC_TERMS:
            add(_quote(number), "numeric", 90)

    if "direct" in enabled and "transaction" in enabled:
        for term in DIRECT_TERMS[:6]:
            for tx in TRANSACTION_TERMS[:5]:
                add(f"{_quote(term)} {_quote(tx)}", "direct_transaction", 15)

    if "direct" in enabled and "slang" in enabled:
        for term in DIRECT_TERMS[:6]:
            for slang in SLANG_TERMS[:6]:
                add(f"{_quote(term)} {_quote(slang)}", "direct_slang", 18)

    if "numeric" in enabled and "slang" in enabled:
        for number in NUMERIC_TERMS:
            for slang in ("slot gacor", "maxwin", "rtp live", "gacor", "scatter"):
                add(f"{_quote(number)} {_quote(slang)}", "numeric_slang", 20)

    if "numeric" in enabled and "transaction" in enabled:
        for number in NUMERIC_TERMS:
            for tx in ("deposit qris", "deposit pulsa", "deposit bank", "withdraw"):
                add(f"{_quote(number)} {_quote(tx)}", "numeric_transaction", 25)

    if "slang" in enabled and "transaction" in enabled:
        for slang in SLANG_TERMS[:8]:
            for tx in TRANSACTION_TERMS[:5]:
                add(f"{_quote(slang)} {_quote(tx)}", "slang_transaction", 30)

    if "curated" in enabled:
        for text, category in CURATED_QUERIES:
            add(text, category, 8)

    for term in options.extra_terms:
        cleaned = term.strip()
        if cleaned:
            add(cleaned, "manual", 5)

    ordered = sorted(results.values(), key=lambda q: (q.priority, q.text))
    return ordered[: options.max_queries]
