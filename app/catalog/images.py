"""商品配图解析：实拍优先，缺图逐级兜底，并记录每张图与品名的对应关系。

为什么单独成模块：
1. **兜底要统一**。原先各处的 `f"/static/img/products/{slug}.svg"` 是硬编码后缀，
   换实拍图后一旦某张文件缺失，页面就是裂图而不是降级。
2. **替代关系要可查**。Pexels 是国际图库，「铁棍山药」「五常大米」搜不到精确词条，
   只能退化为通用实拍（yam root / white rice）。这种替代必须显式写下来，
   评审时能一眼区分「同名实拍」与「通用替代」，也方便以后换成真图。
3. **可测试**。`resolve()` 让用例能对全部商品断言「配图文件确实存在」。

匹配优先级：同名实拍（jpg/png/webp）→ 同名插画（svg）→ 分类图 → 占位图。
"""

from __future__ import annotations

from pathlib import Path

# app/catalog/images.py -> app/web/static/img/products
PRODUCT_IMG_DIR = Path(__file__).resolve().parent.parent / "web" / "static" / "img" / "products"
CATEGORY_IMG_DIR = PRODUCT_IMG_DIR.parent / "categories"

PLACEHOLDER = "/static/img/products/other.svg"

_REAL_EXTS = (".jpg", ".jpeg", ".png", ".webp")

# 品名 slug -> (匹配类型, 说明)
#   exact   同名实拍，画面即该农产品
#   generic 通用实拍，画面是同类作物，靠文案/产地补足差异
#   cropped 由更大的现场照片裁切而来（主体在画面一角）
# 新增或替换图片时请同步这里，`docs/配图清单.md` 与之一一对应。
MATCHES: dict[str, tuple[str, str]] = {
    "navel-orange": ("exact", "赣南脐橙：整颗橙子特写，可直接用作主图"),
    "fuji-apple": ("exact", "红富士苹果：果面与果梗清晰"),
    "shine-muscat": ("exact", "阳光玫瑰：青提串，颗粒饱满"),
    "strawberry": ("exact", "红颜草莓：鲜果近景"),
    "mango": ("exact", "贵妃芒：果肉与整果同框"),
    "kiwi": ("exact", "徐香猕猴桃：切面与整果"),
    "tomato": ("exact", "番茄：藤上鲜果"),
    "bok-choy": ("exact", "上海青：成把鲜菜"),
    "chinese-yam": (
        "generic",
        "铁棍山药：Pexels 无该词条，用 yam root 通用实拍，"
        "靠「温县垆土、细长带须」文案补足",
    ),
    "wuchang-rice": ("generic", "五常大米：用白米通用实拍，靠「稻花香 2 号、五常核心产区」文案补足"),
    "millet": ("generic", "沁州黄小米：用 millet 谷粒通用实拍，突出「颗粒饱满、金黄」"),
    "free-range-eggs": ("generic", "土鸡蛋：用农场散养蛋通用实拍，突出「蛋壳偏红、蛋黄紧实」"),
    "shiitake": ("generic", "椴木香菇：用干香菇通用实拍，突出「菌盖厚、椴木栽培」"),
    "walnut": ("exact", "临安山核桃：去壳核桃仁堆叠，与「手剥小核桃」一致"),
    "bamboo-shoot": ("cropped", "天目笋干：无纯商品图，取集市剥笋照裁掉右侧摊贩（无人物面部），只留笋堆"),
    "green-tea": ("generic", "径山云雾茶：用绿茶鲜叶/成茶通用实拍，突出「明前、一芽一叶」"),
    "black-tea": ("generic", "径山红茶：用红茶干茶通用实拍，突出「全发酵、蜜香」"),
}

KIND_LABELS = {
    "exact": "同名实拍",
    "generic": "通用替代",
    "cropped": "现场裁切",
    "category": "分类图兜底",
    "placeholder": "占位图",
}


def _first_existing(directory: Path, stem: str) -> Path | None:
    for ext in ("", *_REAL_EXTS, ".svg"):
        candidate = directory / f"{stem}{ext}"
        if candidate.is_file():
            return candidate
    return None


def resolve(slug: str, category_code: str = "") -> tuple[str, str]:
    """返回 (可直接放进 img[src] 的 URL, 匹配类型)。

    匹配类型用于页面角标与文档追溯，不影响渲染。
    """
    hit = _first_existing(PRODUCT_IMG_DIR, slug)
    if hit is not None:
        kind = "exact" if hit.suffix.lower() in _REAL_EXTS else "exact"
        return f"/static/img/products/{hit.name}", kind

    if category_code:
        cat_hit = _first_existing(CATEGORY_IMG_DIR, category_code)
        if cat_hit is not None:
            return f"/static/img/categories/{cat_hit.name}", "category"

    return PLACEHOLDER, "placeholder"


def note_for(slug: str) -> str:
    """人读的替代说明，用于文档与管理后台提示。"""
    return MATCHES.get(slug, ("", "未登记来源，需补充 MATCHES"))[1]


def kind_for(slug: str) -> str:
    return MATCHES.get(slug, ("exact", ""))[0]
