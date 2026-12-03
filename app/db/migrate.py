"""轻量结构迁移（课程作业版 Alembic）。

为什么不用 Alembic：项目用 `create_all` 建表，评审者拿到的是「clone 就能跑」的仓库，
引入迁移框架会多出 `alembic upgrade head` 这一步。但 `create_all` 只建缺失的表，
**不会给已有表补字段**——所以升级到「品类 + 商品属性」版本时，老库会缺列。

这里做最小可用版本：按声明式清单检查缺列并 `ALTER TABLE ADD COLUMN`，
只增不删、幂等、可重复执行。生产环境请换成真正的迁移工具（报错可回滚、有版本号）。
"""

from __future__ import annotations

import logging

from sqlalchemy import Engine, inspect, text

logger = logging.getLogger(__name__)

# 表名 → [(列名, 列定义)]，列定义必须带默认值，SQLite/MySQL 都接受这种写法
_ADDED_COLUMNS: dict[str, list[tuple[str, str]]] = {
    "product": [
        ("category_id", "VARCHAR(32)"),
        ("spec", "VARCHAR(32) NOT NULL DEFAULT ''"),
        ("grade", "VARCHAR(16) NOT NULL DEFAULT ''"),
        ("origin", "VARCHAR(64) NOT NULL DEFAULT ''"),
        ("shelf_life", "VARCHAR(32) NOT NULL DEFAULT ''"),
        ("storage", "VARCHAR(64) NOT NULL DEFAULT ''"),
        ("image_url", "VARCHAR(200) NOT NULL DEFAULT ''"),
        ("tags", "VARCHAR(128) NOT NULL DEFAULT ''"),
        ("is_recommended", "INTEGER NOT NULL DEFAULT 0"),
    ],
}


def ensure_columns(engine: Engine) -> list[str]:
    """补齐缺失列，返回本次实际新增的「表.列」列表（便于启动日志与测试断言）。"""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    applied: list[str] = []

    for table, columns in _ADDED_COLUMNS.items():
        if table not in tables:
            continue
        existing = {col["name"] for col in inspector.get_columns(table)}
        for name, ddl in columns:
            if name in existing:
                continue
            with engine.begin() as conn:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
            applied.append(f"{table}.{name}")
            logger.info("结构迁移：%s 新增列 %s", table, name)

    if applied and engine.dialect.name == "sqlite":
        # SQLite 建表时索引跟着表走，补列后要手工补索引；MySQL 由 sql/schema_mysql.sql 声明
        with engine.begin() as conn:
            conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_product_category_id "
                    "ON product (category_id)"
                )
            )
    return applied


# 四角色 → 三角色：原农户改商家，原平台运营与监管人员统一为管理员
_LEGACY_ROLE_MAP: dict[str, str] = {
    "farmer": "merchant",
    "operator": "admin",
    "regulator": "admin",
}


def migrate_role_values(engine: Engine) -> int:
    """把老库 sys_user 里的四角色值就地改写为三角色值，返回受影响行数。

    只改 role 字段的取值，不动账号、口令与业务数据，因此可以在启动时反复执行：
    改写完成后旧值不再匹配，第二次执行影响行数为 0。
    """
    inspector = inspect(engine)
    if "sys_user" not in set(inspector.get_table_names()):
        return 0

    total = 0
    with engine.begin() as conn:
        for old, new in _LEGACY_ROLE_MAP.items():
            result = conn.execute(
                text("UPDATE sys_user SET role = :new WHERE role = :old"),
                {"new": new, "old": old},
            )
            total += result.rowcount or 0

    if total:
        logger.info("数据迁移：sys_user 角色值改写 %s 行（四角色 → 三角色）", total)
    return total


# 种子账号改名：与三角色命名保持一致，避免老库升级后文档里的账号登不进去
_LEGACY_USERNAME_MAP: dict[str, str] = {
    "farmer01": "merchant01",
    "operator01": "admin01",
    "regulator01": "admin02",
}


def migrate_account_names(engine: Engine) -> int:
    """把老库里的种子账号名同步为新命名，返回受影响行数。

    只针对内置演示账号，用户自建账号不受影响；同名账号已存在时跳过，
    避免 UNIQUE 冲突导致启动失败。
    """
    inspector = inspect(engine)
    if "sys_user" not in set(inspector.get_table_names()):
        return 0

    total = 0
    with engine.begin() as conn:
        for old, new in _LEGACY_USERNAME_MAP.items():
            exists = conn.execute(
                text("SELECT 1 FROM sys_user WHERE username = :u"), {"u": old}
            ).first()
            taken = conn.execute(
                text("SELECT 1 FROM sys_user WHERE username = :u"), {"u": new}
            ).first()
            if not exists or taken:
                continue
            result = conn.execute(
                text("UPDATE sys_user SET username = :new WHERE username = :old"),
                {"new": new, "old": old},
            )
            total += result.rowcount or 0

    if total:
        logger.info("数据迁移：演示账号改名 %s 行（farmer01 → merchant01 等）", total)
    return total
