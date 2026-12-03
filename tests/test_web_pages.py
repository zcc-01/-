"""页面层回归：入口可达性与缓存版本号。

这些断言防的是「路由漏注册」和「静态资源被浏览器缓存」两类前端问题——
它们不会让 pytest 里的接口用例失败，但用户一打开页面就会撞上。
"""

from __future__ import annotations


def test_trace_entry_page_renders(client):
    """裸访问 /trace 必须是页面，而不是 FastAPI 的 404 JSON。"""
    resp = client.get("/trace")
    assert resp.status_code == 200
    assert "全程溯源" in resp.text


def test_trace_entry_redirects_when_code_given(client):
    """带 ?code= 时 303 跳到结果页，交给 /trace/{code} 渲染时间轴。"""
    resp = client.get("/trace?code=PC-20251101-DEMO-ITM0001", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"].endswith("/trace/PC-20251101-DEMO-ITM0001")


def test_stylesheet_url_carries_cache_buster(client):
    """样式表必须带版本号，否则改了 CSS 浏览器仍用旧缓存。"""
    body = client.get("/").text
    assert "/static/style.css?v=" in body


def test_nav_trace_link_is_not_broken(client):
    """顶栏「溯源查询」指向的地址要能打开。"""
    body = client.get("/shop").text
    assert 'href="/trace"' in body
    assert client.get("/trace").status_code == 200
