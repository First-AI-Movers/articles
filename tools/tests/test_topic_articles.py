"""Topic lists keep their newest-first order across year folds."""

import rebuild_local


def test_sixty_articles_stay_visible():
    articles = [{"published_date": "2025-01-01"} for _ in range(60)]
    visible, years = rebuild_local._split_topic_articles(articles)
    assert visible == articles
    assert not years


def test_sixty_one_articles_count_only_the_remainder_of_each_year():
    articles = [
        {"slug": str(i), "published_date": f"{year}-01-01"}
        for i, year in enumerate([2026] * 31 + [2025] * 28 + [2024] * 2)
    ]
    visible, years = rebuild_local._split_topic_articles(articles)
    assert visible == articles[:30]
    assert [(year, len(cards)) for year, cards in years.items()] == [
        ("2026", 1), ("2025", 28), ("2024", 2),
    ]
    assert visible + [card for cards in years.values() for card in cards] == articles
