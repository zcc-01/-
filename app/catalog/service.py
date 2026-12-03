"""品类域业务逻辑（分类目录的增删改查、层级校验、筛选解析与计数）。

三条硬规则，全部在 Service 层兜住，不依赖前端传参正确：
- R1 层级受 MAX_LEVEL 约束（默认 3 级），超深挂载、挂到自己子树下都会被拒绝；
- R2 停用父类级联停用子类，避免前台出现「父类已隐藏、子类还能被筛到」的孤岛；
- R3 分类下仍有商品或有子类时禁止删除，先迁移再删除，防止商品变孤儿。

计数的口径要区分清楚：前台只算在售商品（`enabled` + `on_sale`），
后台要算全部（含已下架），否则运营会以为商品丢了。
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.catalog.models import Category
from app.catalog.schemas import CategoryCreate, CategoryUpdate
from app.core.errors import Conflict, NotFound, RuleViolation
from app.trade.models import Product, ProductStatus

# 分类树最大层级。
#
# 为什么默认 3 而不是无限：农产品目录的天然深度是「大类 → 细分 → 品种」，
# 例如 水果 → 柑橘类 → 脐橙。再往下（品种 → 品系 → 批次）已经属于商品字段，
# 该用 `spec` / `grade` 表达，而不是继续拉长分类树——否则前台筛选面板会退化成
# 一棵要看半天的树，而 `category_id` 的检索收益并不会增加。
#
# 需要更深时只改这一个常量即可：descendant_ids / tree / flat / resolve_filter
# 全部是递归实现，不再假设「只有两级」。
MAX_LEVEL = 3


def _out(category: Category, *, count: int = 0, parent_name: str = "", depth: int = 1) -> dict[str, Any]:
    return {
        "category_id": category.category_id,
        "code": category.code,
        "name": category.name,
        "parent_id": category.parent_id,
        "parent_name": parent_name,
        "level": category.level,
        "depth": depth,
        "icon": category.icon,
        "image": category.image,
        "sort_no": category.sort_no,
        "enabled": bool(category.enabled),
        "description": category.description,
        "product_count": count,
        "children": [],
    }


class CategoryService:
    # ---------------------------------------------------------------- 查询
    @staticmethod
    def list_all(db: Session, *, include_disabled: bool = True) -> list[Category]:
        stmt = select(Category).order_by(Category.level, Category.sort_no, Category.name)
        if not include_disabled:
            stmt = stmt.where(Category.enabled == 1)
        return list(db.scalars(stmt).all())

    @staticmethod
    def counts(db: Session, *, on_sale_only: bool = False) -> dict[str, int]:
        """按分类统计商品数。

        没有挂分类的历史商品（category_id 为空）不参与统计，由商品维护页单独提示。
        """
        stmt = select(Product.category_id, func.count()).where(Product.category_id.is_not(None))
        if on_sale_only:
            stmt = stmt.where(Product.status == ProductStatus.ON_SALE)
        rows = db.execute(stmt.group_by(Product.category_id)).all()
        return {cid: int(n) for cid, n in rows if cid}

    @staticmethod
    def _by_parent(db: Session, rows: list[Category]) -> dict[str | None, list[Category]]:
        by_parent: dict[str | None, list[Category]] = {}
        for c in rows:
            by_parent.setdefault(c.parent_id, []).append(c)
        return by_parent

    @staticmethod
    def tree(
        db: Session,
        *,
        include_disabled: bool = False,
        on_sale_only: bool = True,
    ) -> list[dict[str, Any]]:
        """返回分类树（递归到 MAX_LEVEL），父类 product_count 含全部后代商品数。"""
        rows = CategoryService.list_all(db, include_disabled=include_disabled)
        counts = CategoryService.counts(db, on_sale_only=on_sale_only)
        by_parent = CategoryService._by_parent(db, rows)
        seen: set[str] = set()

        def build(parent_id: str | None, depth: int) -> list[dict[str, Any]]:
            nodes: list[dict[str, Any]] = []
            for child in by_parent.get(parent_id, []):
                if child.category_id in seen:  # 脏数据成环时兜底，避免无限递归
                    continue
                seen.add(child.category_id)
                node = _out(child, count=counts.get(child.category_id, 0), depth=depth)
                node["children"] = build(child.category_id, depth + 1)
                node["product_count"] += sum(k["product_count"] for k in node["children"])
                nodes.append(node)
            return nodes

        return build(None, 1)

    @staticmethod
    def flat(db: Session, *, include_disabled: bool = True) -> list[dict[str, Any]]:
        """扁平列表（父类后紧跟其全部后代，按深度缩进），给后台表格与下拉框用。

        父类的商品数按「自身 + 全部后代」汇总，与前台分类页签口径一致；
        否则运营会看到「水果 0 件、柑橘类 1 件」这种自相矛盾的表格。
        """
        rows = CategoryService.list_all(db, include_disabled=include_disabled)
        counts = CategoryService.counts(db, on_sale_only=False)
        names = {c.category_id: c.name for c in rows}
        by_parent = CategoryService._by_parent(db, rows)
        seen: set[str] = set()

        def subtree_total(category_id: str, path: set[str]) -> int:
            if category_id in path:  # 成环保护
                return counts.get(category_id, 0)
            path = path | {category_id}
            return counts.get(category_id, 0) + sum(
                subtree_total(k.category_id, path) for k in by_parent.get(category_id, [])
            )

        ordered: list[dict[str, Any]] = []

        def walk(parent_id: str | None, depth: int) -> None:
            for child in by_parent.get(parent_id, []):
                if child.category_id in seen:
                    continue
                seen.add(child.category_id)
                ordered.append(
                    _out(
                        child,
                        count=subtree_total(child.category_id, set()),
                        parent_name=names.get(parent_id or "", ""),
                        depth=depth,
                    )
                )
                walk(child.category_id, depth + 1)

        walk(None, 1)

        # 兜底：parent_id 指向已不存在父类的脏数据也要能显示出来
        for c in rows:
            if c.category_id not in seen:
                ordered.append(
                    _out(
                        c,
                        count=counts.get(c.category_id, 0),
                        parent_name=names.get(c.parent_id or "", ""),
                        depth=c.level,
                    )
                )
        return ordered

    @staticmethod
    def get(db: Session, category_id: str) -> Category:
        category = db.get(Category, category_id)
        if category is None:
            raise NotFound("商品分类不存在")
        return category

    @staticmethod
    def get_by_code(db: Session, code: str) -> Category | None:
        if not code:
            return None
        return db.scalar(select(Category).where(Category.code == code))

    @staticmethod
    def descendant_ids(db: Session, category: Category) -> list[str]:
        """自身 + 全部后代 id（递归，不再假设只有两层）。"""
        rows = db.execute(select(Category.category_id, Category.parent_id)).all()
        children: dict[str | None, list[str]] = {}
        for cid, pid in rows:
            children.setdefault(pid, []).append(cid)

        ids: list[str] = []
        stack = [category.category_id]
        visited: set[str] = set()
        while stack:
            cid = stack.pop()
            if cid in visited:  # 脏数据成环时兜底
                continue
            visited.add(cid)
            ids.append(cid)
            stack.extend(children.get(cid, []))
        return ids

    @staticmethod
    def resolve_filter(db: Session, value: str) -> tuple[list[str], list[str]]:
        """把「分类 code 或分类名」解析成筛选条件。

        返回 (category_ids, names)：
        - 命中 code：返回自身 + 所有后代的 id 与名称（选「水果」要能看到所有水果）；
        - 未命中 code：退化成按分类名精确匹配，兼容早期只存 category 文本的商品。
        """
        value = (value or "").strip()
        if not value:
            return [], []
        category = CategoryService.get_by_code(db, value)
        if category is not None:
            ids = CategoryService.descendant_ids(db, category)
            names = list(
                db.scalars(select(Category.name).where(Category.category_id.in_(ids))).all()
            )
            return ids, names
        return [], [value]

    # ---------------------------------------------------------------- 写入
    @staticmethod
    def _next_sort_no(db: Session, parent_id: str | None) -> int:
        current = db.scalar(
            select(func.max(Category.sort_no)).where(
                Category.parent_id.is_(None) if parent_id is None else Category.parent_id == parent_id
            )
        )
        return int(current or 0) + 10

    @staticmethod
    def _assert_name_free(
        db: Session, name: str, parent_id: str | None, exclude_id: str | None = None
    ) -> None:
        """同一层级不允许重名。

        只在库上建 UniqueConstraint 是不够的：SQLite/MySQL 都把 NULL 视为互不相等，
        一级分类的 parent_id 是 NULL，唯一约束对它们形同虚设，必须应用层再挡一次。
        """
        stmt = select(Category.category_id).where(Category.name == name)
        stmt = stmt.where(
            Category.parent_id.is_(None) if parent_id is None else Category.parent_id == parent_id
        )
        if exclude_id:
            stmt = stmt.where(Category.category_id != exclude_id)
        if db.scalar(stmt) is not None:
            raise Conflict(f"同一层级下已存在分类「{name}」，请换一个名称")

    @staticmethod
    def _assert_can_parent(parent: Category) -> None:
        if parent.level >= MAX_LEVEL:
            raise RuleViolation(f"分类最多 {MAX_LEVEL} 级，该分类已是末级，不能再挂子类")

    @staticmethod
    def _subtree_height(db: Session, category: Category) -> int:
        """自身到最深后代的层数（只有自己时为 1）。"""
        ids = CategoryService.descendant_ids(db, category)
        deepest = db.scalar(
            select(func.max(Category.level)).where(Category.category_id.in_(ids))
        )
        return int(deepest or category.level) - category.level + 1

    @staticmethod
    def _shift_levels(db: Session, category: Category, delta: int) -> None:
        """把 category 及其全部后代的 level 平移 delta（移动子树时用）。"""
        rows = db.scalars(select(Category)).all()
        children: dict[str | None, list[Category]] = {}
        for row in rows:
            children.setdefault(row.parent_id, []).append(row)

        stack: list[tuple[Category, int]] = [(category, category.level + delta)]
        seen: set[str] = set()
        while stack:
            node, level = stack.pop()
            if node.category_id in seen:  # 成环保护
                continue
            seen.add(node.category_id)
            node.level = level
            for child in children.get(node.category_id, []):
                stack.append((child, level + 1))

    @staticmethod
    def create(db: Session, payload: CategoryCreate) -> dict[str, Any]:
        if CategoryService.get_by_code(db, payload.code) is not None:
            raise Conflict(f"分类编码「{payload.code}」已存在，请换一个")

        parent: Category | None = None
        if payload.parent_id:
            parent = CategoryService.get(db, payload.parent_id)
            CategoryService._assert_can_parent(parent)

        CategoryService._assert_name_free(db, payload.name, parent.category_id if parent else None)

        category = Category(
            code=payload.code,
            name=payload.name,
            parent_id=parent.category_id if parent else None,
            level=(parent.level + 1) if parent else 1,
            icon=payload.icon,
            image=payload.image,
            sort_no=payload.sort_no or CategoryService._next_sort_no(db, payload.parent_id),
            enabled=1,
            description=payload.description,
        )
        db.add(category)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise Conflict("同一父类下不允许重名分类") from exc
        db.refresh(category)
        return _out(category, parent_name=parent.name if parent else "")

    @staticmethod
    def update(db: Session, category_id: str, payload: CategoryUpdate) -> dict[str, Any]:
        category = CategoryService.get(db, category_id)
        data = payload.model_dump(exclude_unset=True)

        if "code" in data and data["code"] and data["code"] != category.code:
            if CategoryService.get_by_code(db, data["code"]) is not None:
                raise Conflict(f"分类编码「{data['code']}」已存在，请换一个")
            category.code = data.pop("code")

        if "parent_id" in data:
            new_parent_id = data.pop("parent_id") or None
            if new_parent_id != category.parent_id:
                if new_parent_id is not None:
                    if new_parent_id == category.category_id:
                        raise RuleViolation("分类不能挂到自己下面")
                    if new_parent_id in set(CategoryService.descendant_ids(db, category)):
                        raise RuleViolation("不能把分类挂到自己的子类下，会形成环")
                    parent = CategoryService.get(db, new_parent_id)
                    CategoryService._assert_can_parent(parent)
                    # 子树整体搬过去后仍不能超过 MAX_LEVEL
                    height = CategoryService._subtree_height(db, category)
                    if parent.level + height > MAX_LEVEL:
                        raise RuleViolation(
                            f"移动后层级会超过 {MAX_LEVEL} 级，请先处理该分类下的子类"
                        )
                    CategoryService._shift_levels(db, category, parent.level + 1 - category.level)
                    category.parent_id = parent.category_id
                else:
                    CategoryService._shift_levels(db, category, 1 - category.level)
                    category.parent_id = None

        for key in ("name", "icon", "image", "sort_no", "description"):
            if key in data and data[key] is not None:
                setattr(category, key, data[key])
        CategoryService._assert_name_free(
            db, category.name, category.parent_id, exclude_id=category.category_id
        )
        if "enabled" in data and data["enabled"] is not None:
            CategoryService._apply_enabled(db, category, bool(data["enabled"]))

        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise Conflict("同一父类下不允许重名分类") from exc
        db.refresh(category)
        return _out(category, parent_name=category.parent.name if category.parent else "")

    @staticmethod
    def _apply_enabled(db: Session, category: Category, enabled: bool) -> None:
        category.enabled = 1 if enabled else 0
        # R2：停用父类时级联停用全部后代，避免「父类隐藏、子类还能被筛到」
        if not enabled:
            for cid in CategoryService.descendant_ids(db, category):
                if cid == category.category_id:
                    continue
                child = db.get(Category, cid)
                if child is not None:
                    child.enabled = 0

    @staticmethod
    def toggle(db: Session, category_id: str, enabled: bool) -> dict[str, Any]:
        category = CategoryService.get(db, category_id)
        CategoryService._apply_enabled(db, category, enabled)
        db.commit()
        db.refresh(category)
        return _out(category, count=CategoryService.counts(db).get(category_id, 0))

    @staticmethod
    def delete(db: Session, category_id: str) -> None:
        category = CategoryService.get(db, category_id)
        children = db.scalar(
            select(func.count()).select_from(Category).where(Category.parent_id == category_id)
        )
        if children:
            raise RuleViolation("该分类下还有子类，请先删除或迁移子类")
        used = db.scalar(
            select(func.count()).select_from(Product).where(Product.category_id == category_id)
        )
        if used:
            raise RuleViolation(f"该分类下还有 {used} 件商品，请先调整商品分类再删除")
        db.delete(category)
        db.commit()

    @staticmethod
    def ensure_visible(db: Session, category_id: str | None) -> Category | None:
        """校验商品要挂的分类可用：不存在或已停用都不允许挂。"""
        if not category_id:
            return None
        category = db.get(Category, category_id)
        if category is None:
            raise NotFound("所选商品分类不存在")
        if not category.enabled:
            raise RuleViolation("所选商品分类已停用，请换一个分类")
        return category
