# 变更日志

本项目采用语义化版本号，格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)。

---

## v0.3.2 · 2026-12-03

修掉「用 run.bat 启动后打开的不是首页」这条链路上的三个问题，并补齐溯源页视觉与分类层级能力。

### 新增

- **根路径按登录态分流**：`GET /` 匿名时 303 到 `/login?next=/`，已登录渲染首页。
  判定逻辑抽到 `app/web/context.py::user_from_cookie()`，主入口与页面路由共用，
  避免两处各写一遍 JWT 校验。公开浏览仍保留在 `/shop`、`/trace`。
- **分类层级支持 3 级**（`app/catalog/service.py::MAX_LEVEL`）：
  `descendant_ids`、`tree`、`flat`、`resolve_filter`、停用级联全部改为递归；
  新增子树整体搬迁 + 层级重算、成环拦截、超深拒绝。种子数据仍是两级，行为向后兼容。
- `app/catalog/images.py`：配图解析统一为「实拍 → 插画 → 分类图 → 占位图」，
  并用 `MATCHES` 登记每张图的匹配类型（同名实拍 / 通用替代 / 现场裁切）与说明；
  新增 `tests/test_images.py` 校验「每张实拍图都已登记」。
- `docs/配图清单.md`：18 件商品的图源对照表、通用替代策略、笋干裁切方案与替换步骤。
- `docs/screenshots/` 补 `trace-entry.png`、`trace-scan.png`、`login.png`。

### 修复

- **`run.bat` 打开的是扫码页而不是首页**：启动后写死跳转
  `/trace/PC-20251101-DEMO-ITM0001`，所以每次双击都停在溯源档案页，
  看起来像「系统没有登录入口」。改为打开根路径，并把过期的 `farmer01` 账号提示
  更正为三角色演示账号。
- **扫码页头部整块塌陷**：首页 Hero 的 `.hero-main` 规则（绝对定位图片层、深色遮罩、
  `align-items: flex-end`）没有限定作用域，把 `scan.html` 里同名容器也套上了，
  标题被裁成一块空渐变。规则收敛到 `.home-hero .hero-main`，并在注释里写明原因。
- 历史 5 件商品（山核桃散装/礼盒、云雾茶、笋干、红茶）规格/等级/产地/保质期/储存/标签
  全为空，详情页整列显示「—」。`backfill_products()` 增加按品名关键词的属性回填，
  空值从 5/18 降到 0/18，且只填空值、不覆盖用户改过的内容。

### 改进（视觉）

- **溯源档案页改金色主题**（不再只是换配色）：圆形「溯」印章 + 菜品/批次/农场信息区
  + 右侧四行证据表 + 底部校验结论条；时间轴改为金色圆点与金色环节标签；
  异常（断链）时整卡切换为红色系。
- **商品详情页**新增金色「追溯这份产品」入口卡（`.trace-cta`），与商城墨绿主色区分。

### 验证

- `pytest` **115 passed**（新增：三级分类与超深拒绝、子树移动重算层级、成环拦截、
  一级分类覆盖三级后代、根路径匿名/登录分流、已登录访问登录页回落、配图登记与兜底）
- `ruff check app tests scripts` → **All checks passed**
- 手工复核：匿名 `GET /` → 303 `/login?next=%2F`；带 Cookie → 200 且含 `home-hero`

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
