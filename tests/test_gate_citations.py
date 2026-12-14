import pytest

from app.gate import check_answer


@pytest.mark.parametrize(
    ("citation", "expected"),
    [
        ("第2回・PDF p.52", True),
        ("第2回・PDF p.99", False),
        ("第2回・PDF p.51, p.52", True),
        ("第2回・PDF p.51, p.99", False),
        ("第2回・PDF p.51、p.52、第3回・PDF p.8", True),
        ("第2回・PDF p.51、第3回・PDF p.52", False),
        ("出典なし", False),
    ],
)
def test_cited_pages_retrieved(citation, expected):
    retrieved = {(2, 51), (2, 52), (3, 8)}
    checks = check_answer(f"固定します（{citation}）", ["search_materials"], [], 2, retrieved)
    assert checks["cited_pages_retrieved"] is expected
