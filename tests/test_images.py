"""配图解析的回归用例。

这几条防的是「换图后页面裂图」和「替代关系失传」：
每张实拍图都要在 MATCHES 里登记来源，缺图时必须走兜底而不是返回 404 路径。
"""

from __future__ import annotations

from app.catalog.images import (
    MATCHES,
    PLACEHOLDER,
    PRODUCT_IMG_DIR,
    resolve,
)


def _photo_stems() -> set[str]:
    real = (".jpg", ".jpeg", ".png", ".webp")
    return {p.stem for p in PRODUCT_IMG_DIR.iterdir() if p.suffix.lower() in real}


def test_every_real_photo_is_registered():
    """static/img/products 下的实拍图必须都在 MATCHES 登记，否则等于没有来源说明。"""
    missing = sorted(_photo_stems() - set(MATCHES))
    assert missing == [], f"这些实拍图没有登记匹配说明：{missing}"


def test_resolve_prefers_real_photo():
    url, kind = resolve("navel-orange")
    assert url == "/static/img/products/navel-orange.jpg"
    assert kind == "exact"


def test_resolve_falls_back_to_category_image():
    url, kind = resolve("a-slug-that-does-not-exist", category_code="fruit")
    assert kind == "category"
    assert url.startswith("/static/img/categories/")


def test_resolve_falls_back_to_placeholder():
    url, kind = resolve("a-slug-that-does-not-exist", category_code="no-such-category")
    assert (url, kind) == (PLACEHOLDER, "placeholder")
    assert (PRODUCT_IMG_DIR / "other.svg").is_file()


def test_generic_matches_explain_the_substitution():
    """通用替代必须有说明文字，评审时能看出「这张不是同名实拍」。"""
    generic = {k: v for k, v in MATCHES.items() if v[0] == "generic"}
    assert generic, "至少应有若干条通用替代"
    for slug, (_kind, note) in generic.items():
        assert note.strip(), f"{slug} 缺少替代说明"
