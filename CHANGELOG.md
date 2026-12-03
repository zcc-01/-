# 变更日志

本项目采用语义化版本号，格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)。

---

## v0.3.1 · 2026-12-03

修复「改了样式但页面没变」与「顶栏溯源查询点进去 404」两个可见问题，并补齐 Codespaces 打不开的配置。

### 修复

- **静态资源缓存击穿**：`base.html` 的样式表引用改为 `/static/style.css?v={{ asset_v }}`，
  `asset_v` 取文件 mtime。此前改完 CSS 但 URL 不变，浏览器继续用旧缓存，
  表现就是顶栏竖排堆叠、内容被挤成窄条——必须手动 Ctrl+F5 才正常。
- **`/trace` 路由缺失**：顶栏「溯源查询」指向 `/trace`，但项目只注册了
  `/trace/{code}`，裸访问会落到 FastAPI 的 404 JSON。新增溯源查询入口页
  `trace_query.html`（金褐主题 hero + 溯源码搜索 + 示例码 + 三步说明），
  带 `?code=` 时 303 跳转到结果页。
- **后台配图选择器失效**：`console_product_edit.html` 里手写 slug 列表且写死 `.svg`，
  18 件商品换实拍图后选中的是未被使用的旧文件。改为服务端扫目录
  （`_image_picker()`，同名优先 jpg），新增图片无需再改模板。
- `.devcontainer/devcontainer.json`：为转发端口 `8000` 补上 `"visibility": "public"`。
  Codespaces 默认按 Private 处理转发端口，直接用浏览器访问
  `https://<codespace>-8000.app.github.dev` 会因缺少鉴权 Cookie 返回 401。
- 端口属性由 `onAutoForward: "notify"` 改为 `"openBrowser"`，服务就绪后自动拉起浏览器。
- `postAttachCommand` 挂 `scripts/dev.sh --prepare`，每次连接容器自动把数据库建好。

### 新增

- `scripts/dev.sh`：Codespaces 专用启动脚本，只做「建库 → 起服务」，
  固定 `--host 0.0.0.0`（监听 127.0.0.1 时端口转发同样不可用），
  端口已占用时给出提示而非抛栈。
- `docs/提交说明.md`：按课程任务汇报口径整理的交付说明（改动范围、数据与接口一致性、验证结果）。
- README 增加「Codespaces 常见问题」表：401 / 502 / 端口列表为空 / 账号不匹配四种现象与处理方式；
  接口权限列统一改为 `商家 / 管理员 / 消费者` 三角色。

### 文案一致性

- `docs/接口文档.md` 新增「角色」对照表，权限标注改为 `商家 / 管理员`；
  `docs/农产品品类与商品模块.md`、`docs/测试说明.md`、`docs/issues-清单.md`、
  `docs/分支整合说明.md`、`docs/数据库设计.md`、`docs/设计说明.md` 同步收敛，
  不再出现与代码不符的四角色表述。

> 注意：`devcontainer.json` 的 `portsAttributes` 只在**容器创建或 Rebuild** 时生效。
> 已经开着的 codespace 需在端口面板里手动把 8000 设为 Public，或 Rebuild Container。

### 验证

- `pytest` **106 passed**（新增 `tests/test_web_pages.py` 4 条：入口页可达、带码 303 跳转、
  样式表带版本号、顶栏溯源链接不悬空）
- `ruff check app tests scripts` → **All checks passed**
- 6 个页面抽出的 58 条站内链接全部 200 / 303，模板引用的静态资源逐个核对存在

---

## v0.3.0 · 2026-12-03

本轮参考演示视频对系统做「视觉与身份入口」改造：**业务链路与溯源能力一行未动**，
只重做导航骨架、页面版式、登录入口与配图。

### 变更（破坏性）

- **角色体系由四类收敛为三类**：`farmer / operator / regulator / consumer` →
  `merchant / admin / consumer`。
  - `Role` 枚举、`app/core/rbac.py` 权限矩阵同步重写；运营与监管的权限在 `ADMIN` 下取并集。
  - 全量替换 34 处 `require_roles()` 与 98 处 `Role.` 引用，横跨 13 个代码文件。
  - 演示账号改名：`farmer01 → merchant01`、`operator01 → admin01`、`regulator01 → admin02`。
  - `app/db/migrate.py` 新增 `migrate_role_values()`：老库启动时自动把角色值与账号名改写，
    幂等，无需手工迁移。

### 新增

- `CHANGELOG.md`（本文件）。
- 商品实拍图 9 张，补齐后 18 件商品全部为真实照片（Pexels License，免费商用、
  无需署名、无水印），统一裁切为 900×675 存放于 `app/web/static/img/products/`。
- `app/web/static/img/banners/`：首页 Hero 等氛围大图目录。

### 改进（前端）

- **顶栏**改为单行布局：品牌 → 主菜单 → 搜索 / 购物车 / 用户区，含 860px 折叠菜单。
- **首页**改为两栏 Hero（大图 + 个人信息卡 + 新鲜头条 + 溯源入口金卡）、
  圆形品类入口条、当季推荐四列商品卡。
- **商品中心**改为「左侧筛选栏 + 右侧网格」：分类树（一级 + 二级细分）、
  认证/有货开关、价格区间、排序页签、页内搜索、四列商品卡。
- **登录页**改为左右分栏：左侧实拍大图 + 品牌故事 + 三条卖点，右侧表单 +
  **消费者 / 商家 / 管理员** 三张身份卡 + 一键体验账号。
- **后台**侧边栏改为深墨绿，与前台导航解耦。
- 统一设计变量（`--wrap / --green-deep / --gold / --shadow-1/2`），补齐
  1100 / 960 / 860 / 640 四档响应式。
- 顶栏搜索框参数名由 `q` 修正为 `keyword`，此前该搜索不生效。

### 修复

- 旧双层顶栏遗留的 `.topbar .wrap { flex-direction: column }` 未被子规则覆盖，
  导致品牌、菜单、工具区竖排堆叠并溢出 66px 顶栏高度。

### 验证

- `pytest` **102 passed**
- `ruff check app tests scripts` → **All checks passed**
- 老库（四角色）启动后自动迁移成功，四个新账号均可登录，权限边界复核通过

---

## v0.2.0 · 2026-12-02

### 新增

- **品类域 `app/catalog`**（第五个业务域）：两级分类树 `Category`，
  `code` 作对外稳定标识、`parent_id` 表达层级、`enabled` 级联停用。
- 分类管理 API 6 个端点 + 后台页面 `/console/catalog`（行内改价改库存、上下架、
  分类增删改启停）+ 商品全字段编辑页 `/console/products/{id}/edit`。
- 商品结构化信息：`category_id / spec / grade / origin / shelf_life / storage /
  image_url / tags / is_recommended`。
- 检索能力：关键词（名称/标签/产地）、分类（一级含子类）、产地、价格区间、
  已认证产地、只看有货、5 种排序、分页。
- `app/db/migrate.py::ensure_columns`：声明式补列，老库无损升级。
- `scripts/make_assets.py`：生成 26 张 600×450 本地 SVG 插画。
- 种子：8 个一级 + 17 个二级分类，13 件新商品带完整溯源链，幂等补齐。

### 验证

- `pytest` 102 passed（新增 17 条品类用例）、`ruff` 全绿。

---

## v0.1.0 · 2026-12-01

### 新增

- 溯源链域 `app/trace`：批次、环节哈希链、溯源码、扫码日志、链校验。
- 交易域 `app/trade`：商品、购物车、订单、支付、发货收货、评价。
- 运营域 `app/ops`：产地认证、预警、看板、监管回溯与导出。
- 账号域 `app/account`：JWT 登录、RBAC 权限矩阵、审计留痕。
- Jinja2 服务端渲染页面：首页、商城、详情、购物车、订单、扫码溯源、后台。
- 测试 85 条，MySQL DDL 与 SQLite 双支持。
