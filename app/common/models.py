"""公共基础实体（三人共用的最小契约）。

按报告 4.5 的 13 张表划分，sys_user / farm 属于「用户与运营域」，
但其主键与外键被溯源、交易两个域引用，因此由组长先在公共基础里定下最小字段，
王×× 在自己的分支上扩展（认证材料、审核状态机等），不修改这里的既有字段。
"""

from __future__ import annotations

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.ids import new_id
from app.db.base import Base, TimestampMixin


class Role:
    """角色常量：与报告 2.1 的三类用户对应（商家 / 管理员 / 消费者）。

    演进说明：原「农户 / 平台运营 / 监管人员 / 消费者」四角色收敛为三角色，
    原平台的运营与监管职能统一由 ADMIN 承担（权限取并集），
    商家角色沿用原农户的全部能力，账号体系与既有业务代码保持不变。
    """

    MERCHANT = "merchant"  # 商家：建档、录环节、赋码、上架、发货、申请认证
    ADMIN = "admin"  # 管理员：平台运营 + 监管回溯（审核、看板、预警、链校验）
    CONSUMER = "consumer"  # 消费者：商城浏览、下单、评价、扫码溯源

    ALL = (MERCHANT, ADMIN, CONSUMER)

    # 兼容别名：历史代码与迁移脚本可用旧名取到对应新角色
    LEGACY_MAP = {
        "farmer": MERCHANT,
        "operator": ADMIN,
        "regulator": ADMIN,
    }


class User(Base, TimestampMixin):
    __tablename__ = "sys_user"

    user_id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("USR"))
    username: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(20))
    display_name: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    role: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")


class Farm(Base, TimestampMixin):
    __tablename__ = "farm"

    farm_id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("FRM"))
    farm_name: Mapped[str] = mapped_column(String(64), nullable=False)
    owner_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    province: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    city: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    address: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    area_mu: Mapped[float | None] = mapped_column(default=None)
    # pending / approved / rejected，审核流程由用户与运营域实现（UC-12）
    cert_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
