"""模板环境与页面公共上下文（三域共用）。

单独放一个模块的原因：main.py 要挂载路由，web/router.py 又要用模板环境，
若把 Jinja2Templates 定义在 main.py 里，两边就形成循环导入。
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

from fastapi import Request
from fastapi.templating import Jinja2Templates
from starlette.responses import HTMLResponse

from app.core.config import settings
from app.core.errors import Unauthenticated
from app.core.security import decode_access_token

if TYPE_CHECKING:  # 仅为类型标注，避免运行期循环导入
    from sqlalchemy.orm import Session

    from app.common.models import User

WEB_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(WEB_DIR / "templates"))

COOKIE_NAME = "access_token"


def user_from_cookie(request: Request, db: Session) -> User | None:
    """从 HttpOnly Cookie 里的 JWT 解析当前登录用户。

    放在 context 而不是 router：入口 `main.index` 与页面路由都要用它判断
    登录态，两处各写一遍迟早会漂移（token 校验规则改一处漏一处）。
    """
    from app.common.models import User

    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    try:
        payload = decode_access_token(token)
    except Unauthenticated:
        return None
    user = db.get(User, payload.get("sub", ""))
    return user if user is not None and user.status == "active" else None



def asset_version() -> str:
    """静态资源版本号：取 style.css 的 mtime，用于击穿浏览器缓存。

    为什么需要：改了 CSS 但模板里的 href 没变，浏览器会继续用本地缓存，
    于是页面呈现的是「旧样式」——典型症状就是顶栏竖排堆叠、内容被挤成窄条。
    把 mtime 拼进查询串后，文件一改 URL 就变，缓存自然失效，
    不需要让用户手动 Ctrl+F5。
    """
    try:
        return str(int((WEB_DIR / "static" / "style.css").stat().st_mtime))
    except OSError:  # 文件缺失时退化为不带版本号，页面仍可渲染
        return "0"


# 顶栏导航：三个业务域的统一入口，顺序即用户动线
NAV_ITEMS: list[dict[str, str]] = [
    {"href": "/shop", "label": "产地直供"},
    {"href": "/cart", "label": "购物车"},
    {"href": "/orders", "label": "订单"},
    {"href": "/console", "label": "运营控制台"},
]


def ns(obj: Any) -> Any:
    """把 dict 递归转成 SimpleNamespace，供模板用点号访问。

    为什么需要：Jinja2 的 `foo.bar` 会先试属性再试下标，而 dict 自带 `items` 方法，
    所以 `cart.items` 拿到的是内建方法而不是「items 这个键」，模板会直接报
    TypeError: 'builtin_function_or_method' object is not iterable。
    把 service 层返回的 dict 转一层即可绕开，且不用改动 API 契约。
    """
    if isinstance(obj, dict):
        return SimpleNamespace(**{k: ns(v) for k, v in obj.items()})
    if isinstance(obj, list):
        return [ns(x) for x in obj]
    return obj


def render(
    request: Request,
    name: str,
    context: dict[str, Any] | None = None,
    *,
    status_code: int = 200,
) -> HTMLResponse:
    """统一注入全局变量，避免每个页面各自拼 app_name / nav。"""
    ctx: dict[str, Any] = {
        "app_name": settings.app_name,
        "nav_items": NAV_ITEMS,
        "nav_user": getattr(request.state, "web_user", None),
        "asset_v": asset_version(),
    }
    if context:
        ctx.update(context)
    return templates.TemplateResponse(request, name, ctx, status_code=status_code)
