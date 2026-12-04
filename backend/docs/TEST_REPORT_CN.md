# 测试报告 — Second Story（二手交易平台）

日期：2026-09-13 · 环境：macOS（Apple Silicon）、Python 3.9.6、Node v26.7.0 · English version: [TEST_REPORT.md](TEST_REPORT.md)

> 状态说明（2026-09-14）：下文表格中的数量记录的是 2026-09-13 那一次运行。其中前端部分描述的是重建
> 之前的前端，当时的测试只覆盖 `src/api.ts`。前端后来在恢复的原型设计上做了重建，现在
> `frontend/tests/` 下有五个套件、共 62 个测试，当前数据见
> [`../../frontend/docs/TEST_REPORT_CN.md`](../../frontend/docs/TEST_REPORT_CN.md)。
>
> 同样在 2026-09-14，验证报告中的 F8 已解决：匿名访问受保护接口现在返回 401 而不是 403，因为
> `config/authentication.py` 会返回 `WWW-Authenticate: Session realm="api"` 挑战头；同时所有路由都
> 接受可选的结尾斜杠。这次改动新增了 5 个后端测试和 1 个前端测试，后端套件现为 147 个（单元 83、
> 回归 64），语句覆盖仍为 98%（454 条语句，未覆盖 9 条），项目总数为 209 个。第 7 节的冒烟验证与附录
> 的命令输出已按新代码重跑，第 8 节第一段也已改为记录该偏差已修复。
>
> 同一天稍后，个人中心与订单流程也已落地：新增 `orders` 应用、`Address` 模型以及 `/api/me/**` 系列接口。
> 后端套件现为 325 个测试（单元 191、回归 134），在 PostgreSQL 16 与内存 SQLite 上均通过，语句覆盖
> 99%（980 条语句，未覆盖 9 条，全部位于 wsgi/asgi 入口与测试设置的 PostgreSQL 分支），新增
> `tests/unit/test_orders_models.py`、`test_orders_serializers.py`、`test_orders_services.py`、
> `tests/regression/test_account_regression.py` 与 `tests/regression/test_orders_regression.py`。下文
> 表格仍然对应 2026-09-13 的第一阶段套件；第二阶段的接口、状态码约定与覆盖情况见
> [`IMPLEMENTATION_REPORT.md`](IMPLEMENTATION_REPORT.md)。
>
> 之后图片上传功能落地：新增 `uploads` 应用与 `MediaFile` 表、`POST /uploads` 与
> `DELETE /uploads/{file_id}` 接口、商品可写的 `images` 数组，以及可上传的头像。后端套件现为 427 个
> 测试（单元 252、回归 175），在 PostgreSQL 16 与内存 SQLite 上均通过，语句覆盖 99%（1327 条语句，
> 未覆盖 10 条：wsgi/asgi 入口、测试设置的 PostgreSQL 分支，以及只在 `DEBUG` 下生效的媒体文件路由）。
> 新增文件为 `tests/unit/test_uploads_storage.py`（27 个，覆盖存储路径生成、格式/大小/尺寸/配额校验、
> 缩放、EXIF 清除与校验和）、`tests/unit/test_uploads_models.py`（26 个，覆盖校验和去重、账号配额、
> 引用检查、图片行的单一来源约束与头像解析）、`tests/unit/test_uploads_serializers.py`（6 个，覆盖绝对
> 媒体 URL 助手与归属解析）以及 `tests/regression/test_uploads_regression.py`（41 个，覆盖两个接口、
> 商品图片集合的挂载与整体替换、通过 `PATCH /auth/me` 的头像往返，以及孤儿文件清理命令）。这些测试都
> 运行在 `tests/media.py` 提供的临时 `MEDIA_ROOT` 下，图片由 Pillow 在内存中生成，因此仓库里没有二进制
> 测试素材，工作区也不会被写入文件。本报告附录记录的就是这一次运行。
>
> 2026-09-14 又做了一轮端到端实测，从浏览器一直打到真实的 PostgreSQL，查出两个套件没能拦住的缺陷。
> 一个是 `seed_data` 在按更早版本灌过数据的库上会中断：第二阶段改了种子买家的用户名却保留了同一个
> 邮箱，而命令只按用户名查账号，现在 `ensure_user()` 会认领已经占着这个邮箱的那一行。另一个是上传过
> 头像的用户在商品卡片、商品详情、订单卡片和评论区里仍然显示自动生成的占位头像：这些页面直接调了
> `avatarFor()`，而 `CommentSerializer.get_sender` 又自己拼了一个字典，没走共用的 `user_summary()`。
> 两个问题都已修复并有测试守住：
> `tests/unit/test_config_and_seed.py::test_seed_adopts_an_existing_account_that_owns_the_email`
> 守第一个，改写后的
> `tests/unit/test_interactions_serializers.py::test_sender_block_exposes_only_safe_fields`
> 守第二个的序列化器一侧，另有两个新增的前端用例守客户端一侧。后端套件现为 430 个测试
> （单元 255、回归 175），前端为 145 个。
>
> 2026-09-14 又对线上数据库做了一次审计，清掉了手工验证残留的记录，并在同一条"接管既有账号"的
> 路径上发现另一个缺口：被接管的账号会保留注册时创建的空白 profile，因为 `ensure_user()` 只把
> 展示名和所在地作为 `get_or_create` 的 defaults 传入。`seed_data` 现在会填补空白字段，同时保留
> 用户自己填过的内容，由 `tests/unit/test_config_and_seed.py::test_seed_fills_a_blank_profile_on_an_adopted_account`
> 与 `::test_seed_keeps_profile_details_a_person_already_set` 守住。后端套件由此达到当前的 430 个
> 测试（单元 255、回归 175），语句覆盖 99%，1341 条语句中仍是漏测 10 条。

## 1. 结论概览

163 条自动化测试全部通过。后端套件跑了两遍：一遍针对项目真正的目标数据库 PostgreSQL 16，一遍针对内存 SQLite，结果一致。编写测试的过程中发现了 3 个真实的 API 缺陷，另有 1 处校验器类型问题，均已修复，前三个有回归测试守住。

| 套件 | 框架 | 数量 | 结果 | 耗时 |
| --- | --- | --- | --- | --- |
| 后端单元测试（`backend/tests/unit/`） | Django `TestCase` / pytest | 81 | 通过 | — |
| 后端回归测试（`backend/tests/regression/`） | Django `TestCase` / pytest | 61 | 通过 | — |
| 后端合计（PostgreSQL 16.15） | `manage.py test` | 142 | 通过 | 0.84 秒 |
| 后端合计（内存 SQLite） | `pytest` | 142 | 通过 | 1.68 秒 |
| 前端单元测试（`api.unit.test.ts`） | Vitest + jsdom | 14 | 通过 | — |
| 前端回归测试（`api.regression.test.ts`） | Vitest + jsdom | 7 | 通过 | 0.7 秒 |

覆盖率：后端语句覆盖 98%（450 条语句，未覆盖 9 条）；前端 `src/api.ts` 的语句、分支、函数、行覆盖率均为 100%。

辅助检查：`manage.py check` 无问题；把测试文件纳入编译后 `tsc -b` 仍然通过；`npm run build` 能正常产出生产包；另外在已 seed 数据的本地 PostgreSQL 上启动真实服务做了一轮手工冒烟，确认文档描述的请求流程端到端可用。

## 2. 环境

Python 环境放在仓库根目录的 `.venv`，用系统解释器创建：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python -m pip install pytest pytest-django pytest-cov coverage
```

已安装版本：Django 4.2.30、djangorestframework 3.15.2、django-cors-headers 4.9.0、psycopg2-binary 2.9.12、python-dotenv 1.2.1、pytest 8.4.2、pytest-django 4.11.1、pytest-cov 7.1.0、coverage 7.10.7。

前端测试工具装到 `frontend` 的 devDependencies：

```bash
cd frontend && npm install -D vitest@2.1.9 jsdom@25.0.1 @vitest/coverage-v8@2.1.9
```

项目本身以 PostgreSQL 为目标，所以本地真装真跑了一套 PostgreSQL 16，而不是用 mock 绕过：

```bash
brew install postgresql@16
export PATH="/opt/homebrew/opt/postgresql@16/bin:$PATH"
pg_ctl -D /opt/homebrew/var/postgresql@16 -l /tmp/pg16.log start
psql -d postgres -c "CREATE ROLE postgres LOGIN SUPERUSER PASSWORD 'postgres';"
createdb -O postgres secondhand
```

服务端版本：`PostgreSQL 16.15 (Homebrew) on aarch64-apple-darwin25.6.0`。这里用 `pg_ctl` 启动而不是 `brew services`，避免把数据库注册成开机自启项；停止命令是 `pg_ctl -D /opt/homebrew/var/postgresql@16 stop`。

### 测试配置

`backend/src/config/settings_test.py` 完整继承 `config.settings`，让测试跑在生产配置上，只替换数据库：不加环境变量时仍用 PostgreSQL 并创建 `test_secondhand`；设置 `TEST_DATABASE_ENGINE=sqlite` 时切换为内存 SQLite，方便在没有数据库服务的机器上跑同一套测试。同时把 `PASSWORD_HASHERS` 固定为 MD5（仍然走完整的加密与校验流程，只是更快），并强制 `DEBUG=False`，让错误响应与生产一致。

`backend/pytest.ini` 把 pytest-django 指向该 settings 模块，将 `src` 与后端根目录加入 `pythonpath`，并把收集范围限定在 `tests`。

## 3. 运行方式

```bash
# 后端，跑在 PostgreSQL 上（会自动创建并删除 test_secondhand）
cd backend
../.venv/bin/python manage.py test tests --settings=config.settings_test
../.venv/bin/python -m pytest --cov=src --cov-report=term-missing

# 本机没有 PostgreSQL 时
TEST_DATABASE_ENGINE=sqlite ../.venv/bin/python manage.py test tests --settings=config.settings_test

# 前端
cd ../frontend
npm test              # vitest run
npm run test:coverage # vitest run --coverage
```

`frontend/package.json` 中新增了 `test`、`test:watch`、`test:coverage` 三个脚本。

## 4. 测试覆盖内容

### 4.1 后端单元测试（81 条）

单元测试直接操作模型和序列化器，不经过 HTTP 层，共用 `backend/tests/factories.py` 里的构造函数。

| 文件 | 数量 | 覆盖重点 |
| --- | --- | --- |
| `unit/test_accounts_models.py` | 10 | 自定义 manager（密码哈希、邮箱归一化、必填校验、超级用户标记）、用户名与邮箱唯一、一对一 profile、字符串表示、时间戳带时区 |
| `unit/test_accounts_serializers.py` | 15 | 注册校验（确认密码一致、8 位最小长度、大小写不敏感的重名重邮判定、邮箱格式、可选 profile 字段）、用户名或邮箱登录、错误密码与停用账号被拒，以及密码哈希绝不出现在响应中 |
| `unit/test_marketplace_models.py` | 15 | 分类名唯一、默认按时间倒序、价格非负的数据库约束（0 允许、负数拒绝）、五种成色取值、seller 与 category 的 `PROTECT`、删除商品级联图片、`display_order` 在同一商品内唯一、图片 URL 校验 |
| `unit/test_marketplace_serializers.py` | 16 | `category_id` 映射、空白描述拒绝、负价格、不存在的分类、只读的 seller/id 字段、嵌套图片，以及匿名与带注解查询下 `is_favourite` 的取值 |
| `unit/test_interactions_models.py` | 8 | 评论按时间正序、1000 字边界（1000 通过、1001 拒绝）、空内容拒绝、sender 的 `PROTECT`、收藏 `(user, listing)` 唯一、删除用户级联收藏 |
| `unit/test_interactions_serializers.py` | 8 | 内容裁剪空白、空白与超长拒绝、sender 块只暴露 `user_id`/`username`/`display_name`、sender 无法由请求体写入 |
| `unit/test_config_and_seed.py` | 9 | 分页默认值（每页 20、上限 100）、DRF 安全默认值（会话认证、`IsAuthenticated`、HttpOnly Cookie）、文档中每条路由都能解析到对应视图、数据库配置的两条分支（`DATABASE_URL` 与离散的 `POSTGRES_*` 变量）、`seed_data` 的确定性、幂等性与数据合法性 |

### 4.2 后端回归测试（61 条）

回归测试通过 Django 测试客户端走真实 URL 配置访问 API，因此路由、认证、CSRF、权限、分页和事务行为是被一起验证的。

| 文件 | 数量 | 覆盖重点 |
| --- | --- | --- |
| `regression/test_auth_regression.py` | 19 | 注册同时创建用户与 profile、注册后不自动登录、响应不泄露凭据、重名重邮返回字段级错误、profile 写入失败时用户行回滚、用户名或邮箱登录建立会话、会话 Cookie 为 HttpOnly、登出后会话失效、`PATCH /auth/me`（含 profile 缺失时自动创建）、CSRF 引导接口、无 token 的写请求被拒而带 token 被接受、所有受保护接口拒绝匿名访问 |
| `regression/test_listing_regression.py` | 21 | 完整的增查改删闭环、seller 取自会话而非请求体、字段级校验错误、商品不存在返回 404、图片按 display_order 返回、非所有者不能 `PATCH`/`PUT`/`DELETE` 但仍可读、我的商品只返回自己的、按时间倒序、大小写不敏感且只匹配标题的搜索、分类筛选与组合筛选、非数字分类返回 400、分页信封与 `page_size` 上限 100、分类接口不分页 |
| `regression/test_interactions_regression.py` | 13 | 发表与列出评论且按时间正序、评论按商品隔离、空评论拒绝、商品不存在返回 404、删除商品级联评论、重复收藏与取消收藏幂等、不同用户互不影响、`is_favourite` 随开关变化、收藏列表随删除同步 |
| `regression/test_query_regression.py` | 5 | 用 `CaptureQueriesContext` 断言商品列表、收藏列表、我的商品、评论列表与商品详情的查询条数有界且不随返回行数增长——这正是保护 `select_related`/`prefetch_related`/`annotate` 不被后续改动悄悄破坏的那道防线 |
| `regression/test_legacy_api.py` | 3 | 原有的 `backend/tests/tests/test_api.py` 冒烟用例，迁移到新目录后继续运行，保留历史 happy path |

### 4.3 前端测试（21 条）

`frontend/src/main.tsx` 在被 import 时就调用 `createRoot`，无法在测试中单独导入而不挂载整个应用，因此测试目标定在 `frontend/src/api.ts`——浏览器端与后端的契约实际就在这个文件里。`frontend/src/__tests__/testUtils.ts` 提供一个记录所有调用并按序回放响应的 `fetch` 替身，以及 Cookie 辅助函数和商品夹具。

| 文件 | 数量 | 覆盖重点 |
| --- | --- | --- |
| `api.unit.test.ts` | 14 | 展示辅助函数（`imageFor`、`idFor`、`categoryName`、`sellerName`）的各级回退分支；请求管道：`GET` 不预取 CSRF、缺少 Cookie 时先请求 token、存在时带上 `X-CSRFToken`、只有请求体时才设 `Content-Type`、解包分页信封、`204` 返回 `undefined`，以及错误信息按 `detail`、`message`、字段错误数组或裸状态码组装并附带 `status` |
| `api.regression.test.ts` | 7 | 钉住线上契约：认证路由与载荷结构（登录同时发 `username` 与 `email`，注册发全部四个字段）、包裹与裸用户响应两种形态、搜索参数编码与空白裁剪、商品 CRUD 的动词与路径、评论与收藏路由、每个请求都带 `credentials: 'include'`、两种集合响应形态都能解包 |

## 5. 覆盖率

后端，来自 `pytest --cov=src`（PostgreSQL 与 SQLite 下结果一致）：

```
TOTAL   450 statements   9 missed   98%
```

所有业务模块都是 100%：models、serializers、views、urls、admin、pagination 以及 `seed_data` 命令。未覆盖的 9 条是 `config/wsgi.py` 和 `config/asgi.py` 各 4 条（只有在真实服务器下才执行的入口），以及 `config/settings_test.py` 中 1 条 PostgreSQL 分支（跑 SQLite 时跳过，跑 PostgreSQL 时被覆盖）。

前端，来自 `npm run test:coverage`：

```
File     | % Stmts | % Branch | % Funcs | % Lines
api.ts   |     100 |      100 |     100 |     100
```

## 6. 发现并修复的缺陷

四个问题都是先定位、再修好的，前三个由先失败后通过的测试守住。

**1. `PATCH /api/v1/auth/me` 返回旧的 profile 数据。** `MeView.patch` 保存 profile 之后直接序列化 `request.user`，而它缓存的 `profile` 关系还是更新前的值，于是客户端把昵称改成 `Alice A.` 之后拿回的仍是旧昵称，只有刷新页面才看到变化。修复方式：在 `backend/src/accounts/views.py` 中用 `select_related("profile")` 重新读取用户再序列化。由 `test_profile_can_be_patched_through_me` 覆盖。

**2. 收藏列表里的 `is_favourite` 恒为 false。** `MyFavouritesView` 没有注解 `_is_favourite`，导致收藏列表——这个列表里按定义全都是已收藏的商品——每一项的标记都是 false，足以让取消收藏按钮显示成错误状态。修复方式：在 `backend/src/interactions/views.py` 中加上 `Exists(...)` 注解。由 `test_saved_items_collection` 覆盖。

**3. `?category=` 传非数字会让商品列表接口崩溃。** `ListingListCreateView.get_queryset` 把查询参数原样传给 `filter(category_id=...)`，因此 `/api/v1/listings?category=abc` 会在数据库层抛出 `ValueError` 并返回 500。修复方式：在 `backend/src/marketplace/views.py` 中抛出 DRF 的 `ValidationError`，现在返回 `400 {"category": "Category filter must be a numeric category id."}`。由 `test_non_numeric_category_filter_returns_400` 覆盖。

**4. `DecimalField` 的最小值校验器类型不对，每轮测试刷出 36 条告警。** `Listing.price` 写的是 `MinValueValidator(0)`，DRF 由此推导出 `min_value=0`，对 `DecimalField` 会持续提示 `min_value should be a Decimal instance`。校验本身是生效的，但告警把真实问题淹没在噪音里。修复方式：在 `backend/src/marketplace/models.py` 中改为 `MinValueValidator(Decimal("0.00"))`。`makemigrations --check` 确认无需新迁移（`0 == Decimal("0.00")`，字段 deconstruct 结果不变），测试输出的告警从 36 条降到 0 条。

### 查询条数测试带出的性能修复

`test_query_regression.py` 还暴露出几处 N+1 查询：它们不算功能缺陷，但查询数会随分页大小线性增长。两个序列化器都会读取 `seller.profile.display_name`，而这个关联从未被 join，于是商品列表每多一行就多一次查询。现在商品列表、我的商品、收藏列表和评论列表的查询集都会 `select_related` 到 profile，查询条数断言则保证它不会退化。同一轮改动还把 `MyFavouritesView` 里写在函数内部的 `import` 提到模块级，并清理了 `marketplace/views.py` 中两个未使用的 import。

## 7. 真实服务冒烟验证

为了确认测试反映的是真实运行行为而不只是测试客户端的行为，在本地 PostgreSQL 上执行迁移与 seed，再以 `DJANGO_DEBUG=false` 启动 `manage.py runserver`，用 `curl` 走了一遍：

| 请求 | 结果 |
| --- | --- |
| `GET /api/v1/listings`（匿名） | 401，并带 `WWW-Authenticate: Session realm="api"` |
| `GET /api/v1/auth/csrf` | 200，下发 `csrftoken` |
| `POST /api/v1/auth/login`（`demo_seller`） | 200，返回用户与 profile，响应体不含凭据 |
| `GET /api/v1/auth/me` | 200 |
| `GET /api/v1/listings` | 200，`{count: 2, next, previous, results}`，含嵌套的卖家、分类与图片 |
| `GET /api/v1/categories` | 200，五个分类，不分页 |
| `GET /api/v1/listings?category=abc` | 400，返回字段级错误信息 |
| `POST /api/v1/auth/logout` | 200，随后 `GET /auth/me` 返回 401 |

有一个细节值得前端注意：Django 会在登录时轮换 CSRF token，所以缓存了登录前 token 的客户端，下一次写请求会拿到 403。第一次冒烟正好复现了这个现象。`api.ts` 每次请求都重新读取 Cookie，因此不受影响。

## 8. 已知偏差与未覆盖部分

本报告初次撰写时，匿名访问受保护接口返回的是 **403，而实现计划里写的是 401**。这是 DRF 在会话认证下的标准行为——它默认不返回 `WWW-Authenticate` 挑战头。该偏差现已修复：`src/config/authentication.py` 继承 DRF 的 `SessionAuthentication`，在 `authenticate_header()` 中返回 `Session realm="api"` 挑战头，DRF 因此会保留 `NotAuthenticated` 的 401。认证方案特意不用 `Basic`，浏览器不会弹出原生登录框。CSRF 校验失败仍抛 `PermissionDenied` 并保持 403，已登录用户操作他人商品同样返回 403 且不带挑战头，两种情况仍可区分。两个状态码都在 `tests/regression/test_auth_regression.py` 中有断言。

没有组件测试和端到端浏览器测试。`main.tsx` 在被导入时就挂载应用，要测 React 组件树需要先重构入口文件；目前以 API 契约测试替代，界面行为通过上面的冒烟验证。

测试运行现在没有警告输出。此前的 36 条 DRF `min_value should be a Decimal instance` 已在第 6 节第 4 项中修掉。

后端没有 lint 或类型检查关卡（Ruff、Black、mypy 均未安装），仓库也没有任何 CI 配置，因此以上全部是在本地执行的。覆盖 `wsgi.py`/`asgi.py` 需要真实服务器的测试夹具，未做尝试。

## 附录 — 关键命令输出

```
$ ../.venv/bin/python manage.py test tests --settings=config.settings_test
Creating test database for alias 'default'...
Found 427 test(s).
System check identified no issues (0 silenced).
Ran 427 tests in 4.011s
OK

$ TEST_DATABASE_ENGINE=sqlite ../.venv/bin/python -m pytest --cov=src
427 passed, 1 warning in 3.34s
TOTAL   1327   10   99%

$ ../.venv/bin/python manage.py check
System check identified no issues (0 silenced).

$ ../.venv/bin/python manage.py makemigrations --check --dry-run
No changes detected
```

唯一的警告是 `urllib3` 抛出的 `NotOpenSSLWarning`，来自系统自带的 OpenSSL 构建，与本项目代码无关。
前端的命令输出见 [`../../frontend/docs/TEST_REPORT_CN.md`](../../frontend/docs/TEST_REPORT_CN.md)，
那份报告是前端当前的记录。
