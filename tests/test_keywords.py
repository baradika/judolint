from judolint.keywords import QueryGenerationOptions, generate_queries


def test_generation_is_deterministic():
    first = generate_queries(QueryGenerationOptions(max_queries=100))
    second = generate_queries(QueryGenerationOptions(max_queries=100))
    assert [q.text for q in first] == [q.text for q in second]


def test_no_duplicate_queries():
    queries = generate_queries(QueryGenerationOptions(max_queries=500))
    texts = [q.text for q in queries]
    assert len(texts) == len(set(texts))


def test_queries_are_prioritized():
    queries = generate_queries(QueryGenerationOptions(max_queries=200))
    priorities = [q.priority for q in queries]
    assert priorities == sorted(priorities)


def test_numeric_paired_with_stronger_term():
    queries = generate_queries(QueryGenerationOptions(max_queries=500))
    texts = [q.text for q in queries]
    assert any('"333" "slot gacor"' in text for text in texts)
    assert any('"999" "deposit pulsa"' in text for text in texts)


def test_category_filtering():
    only_direct = generate_queries(
        QueryGenerationOptions(categories=["direct"], max_queries=500)
    )
    assert only_direct
    assert all(q.category == "direct" for q in only_direct)


def test_disabled_all_categories():
    none = generate_queries(QueryGenerationOptions(categories=[], max_queries=500))
    assert none == []


def test_extra_terms_included():
    queries = generate_queries(
        QueryGenerationOptions(extra_terms=["bandar darat khusus"], max_queries=500)
    )
    assert any(q.text == "bandar darat khusus" for q in queries)


def test_max_queries_limit():
    queries = generate_queries(QueryGenerationOptions(max_queries=5))
    assert len(queries) == 5


def test_no_ai_dependency():
    # Generation must not require any provider or network access.
    queries = generate_queries(QueryGenerationOptions(max_queries=20))
    assert all(q.text.strip() for q in queries)
