# Second Story 前端

Second Story 二手交易平台的 React + TypeScript 单页应用。界面沿用最初的静态原型设计（原型保存在
`frontend/legacy-prototype/`，仅作设计参考），全部数据来自 Django REST API。

English version: [README.md](README.md)

## 本地开发

```bash
npm install
echo 'VITE_API_BASE_URL=http://localhost:8000/api/v1' > .env.local
npm run dev        # http://localhost:5173
```

API 根路径默认为 `/api/v1`，可用 `VITE_API_BASE_URL` 覆盖。所有请求都带 `credentials: 'include'`
以携带 Django 会话 Cookie；首次写操作之前客户端会先请求 `GET /auth/csrf`，再把令牌放进
`X-CSRFToken` 请求头。

```bash
npm run build          # tsc -b && vite build，产物在 dist/
npm run preview        # 本地预览生产构建
npm test               # vitest run
npm run test:coverage  # 覆盖率统计（src/ 下除 main.tsx）
```

## 页面路由

| 路由 | 页面 |
| --- | --- |
| `/login`、`/register` | 登录与注册，不在应用外壳内 |
| `/marketplace` | 商品浏览页：首屏介绍、分类侧栏、搜索结果概要与排序标签 |
| `/listings/:listingId` | 商品详情：图片画廊、卖家卡片、卖家操作与提问区 |
| `/listings/new`、`/listings/:listingId/edit` | 发布与编辑共用的商品表单，含图片上传 |
| `/account` | 账户概览：资料完整度、本月售出、收藏数量、最近购买 |
| `/account/for-sale` | 我发布的商品，含 All / Active / Reserved / Drafts 标签、编辑与二次确认删除 |
| `/account/sold` | 我卖出的订单，卖家可标记发货 |
| `/account/purchased` | 我买到的订单：付款、取消、确认收货、申请退款、评价 |
| `/account/saved` | 收藏列表，可直接取消收藏 |
| `/account/details` | 头像上传，以及昵称、邮箱、电话、所在地与简介，按字段增量提交 |
| `/account/security` | 登录方式、修改密码弹窗、验证器 MFA 设置与恢复码 |
| `/account/addresses` | 收货地址簿，可新增、编辑、删除与设为默认 |
| `/account/listings` | 重定向到 `/account/for-sale`，兼容旧链接 |
| `/`、其他未知路径 | 重定向到 `/marketplace` |

外壳内的页面都需要登录。`AppShell` 读取 `GET /auth/me`，未登录访问会跳转 `/login`，并记住原本要去
的地址。八个账户面板都渲染在 `AccountLayout` 内，由它统一请求一次 `GET /me/summary`，再通过 outlet
context 共享给各面板。

## 目录结构

```text
frontend/
├── index.html
├── vite.config.ts
├── vitest.config.ts
├── src/
│   ├── main.tsx                 # provider：QueryClient、BrowserRouter、ToastProvider
│   ├── App.tsx                  # 路由表
│   ├── api.ts                   # 类型化客户端、CSRF 处理、分页响应
│   ├── styles.css               # 原型样式表，另附标注过的新增样式段
│   ├── lib/format.ts            # 价格、成色、相对时间、头像与图片兜底
│   ├── lib/imageRules.ts        # 允许的图片类型、5 MB 上限、单文件校验
│   ├── components/              # AppShell、TopBar、MobileNav、ListingCard、StateBlock、
│   │                            # ToastProvider、ConfirmDialog、CategoryIcon、
│   │                            # ImageUploader、AvatarUploader
│   └── features/
│       ├── auth/                # 会话 hooks、登录页、注册页
│       ├── listings/            # 浏览页、详情页、商品表单
│       ├── comments/            # 提问区
│       ├── favourites/          # 收藏切换
│       ├── orders/              # 结算弹窗
│       └── account/             # 账户外壳与八个面板，以及订单卡片、订单列表、
│                                # 订单标签、地址表单、密码弹窗、评价弹窗
├── tests/                       # Vitest 测试，与 src/ 同级
└── legacy-prototype/            # 最初的静态演示，仅作设计参考
```

## 相关文档

- [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) — 浏览与发布页面的实现计划
- [ACCOUNT_CENTER_PLAN.md](ACCOUNT_CENTER_PLAN.md) — 账户中心与订单的实现计划
- [IMAGE_UPLOAD_PLAN.md](IMAGE_UPLOAD_PLAN.md) — 商品图片与头像上传的实现计划
- [IMPLEMENTATION_REPORT.md](IMPLEMENTATION_REPORT.md) — 实际交付内容与偏差说明
- [TEST_REPORT.md](TEST_REPORT.md)（[中文](TEST_REPORT_CN.md)）— 测试套件、覆盖率与浏览器验证

## 说明

界面文案保持英文，与作业报告 §4 规定的提示语一致；本文档与代码注释之外的中文说明仅用于团队沟通。
