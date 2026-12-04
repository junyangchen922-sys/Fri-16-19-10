# 前端测试报告

日期：2026-09-14
范围：按原型设计重建、并完成账户中心（第二阶段）与图片上传（第三阶段）之后的 `frontend/`
英文版：[TEST_REPORT.md](TEST_REPORT.md)

## 1. 结论

五个 Vitest 套件共 145 个自动化测试全部通过，`npm run build`（`tsc -b && vite build`）无类型错误。
浏览、发布、账户中心和两处上传入口另外都在浏览器里对着真实运行的 Django API 和 PostgreSQL 走过一遍，
包括一张头像和一张商品图从选择文件一路存入后端再显示回页面；套件本身跑在 mock 后的 API 上。

```bash
cd frontend
npm test               # 145 个测试，5 个文件，约 4 秒
npm run test:coverage
npm run build
```

| 套件 | 测试数 | 保护的内容 |
| --- | --- | --- |
| `tests/api.unit.test.ts` | 30 | URL 拼装、CSRF 引导、请求头组装、错误归一化、同时兼容嵌套与扁平结构的字段读取、订单与资料辅助函数、`readSummary` 的归一化、`mediaUrl` 与 `mediaFileId` 的地址解析，以及上传接口：multipart 请求体不带 `Content-Type` 但带 `X-CSRFToken`、cookie 缺失时先取 CSRF、`file` 字段错误、`DELETE /uploads/:id` 及其 409，以及 `memberAvatar` 优先使用已解析的头像而不是占位服务 |
| `tests/api.regression.test.ts` | 16 | 查询串编码、分页信封、无内容响应、代表"没有会话"的 401 与代表"无权限"的 403 的区分、`/me/summary` 与 `PATCH /auth/me` 的契约、地址增删改与设为默认、`?status=` 过滤，以及商品已被预订和状态流转非法时的 409 |
| `tests/screens.unit.test.tsx` | 61 | 各页面行为：空状态、搜索接线、收藏开关、评论校验、表单五条字段提示、二次确认删除、登录被拒、按状态与角色挑选订单操作、页签到状态的映射、地址校验与编辑、改密码的确认校验、新设备提醒开关及其失败回滚、个人资料只提交改动过的字段，汇总数据未到时用破折号而不是 0 占位、图片规则与 slot 辅助函数、`ImageUploader` 的十个场景（本地预览换成服务端地址、超大文件与非图片被拒、拖入图片被接受、方向键与设为封面的排序、移除与卸载时释放 object URL、八张上限、上传失败与重试、单图替换），以及头像的四个场景，包括 `avatarChange` 产生的载荷和上传未完成时拒绝保存 |
| `tests/screens.regression.test.tsx` | 26 | 报告规定的文案与契约忠实度：分类 id 透传、增量翻页、排序页签、拥有者与访客的控件差异、失败文案、提问排序、注册交给登录页的提示、从下单到评价的完整买家流程、买已预订商品时的 409，地址簿跟随后端指定的默认地址，以及图片契约：按卖家排好的顺序发布、编辑时整组替换而不是追加、移除全部图片时提交 `images: []`、上传未结束时提交按钮停在 `Waiting for photos…`、上传失败会拦住发布、服务端在 `images` 上的报错显示在选图控件旁，详情页图集渲染解析后的上传地址，以及卖家上传过的头像会取代自动生成的占位图 |
| `tests/shell.unit.test.tsx` | 12 | 登录拦截、会话占位、顶栏搜索与快捷入口、退出登录清缓存、八项侧边栏及其来自同一次汇总请求的计数、顶栏浮层复用同一查询，以及包含 `/account/listings` 的路由跳转表 |

## 2. 覆盖率

`npm run test:coverage` 统计 `src/` 下除 `main.tsx` 以外的全部代码；`main.tsx` 只负责挂载组件树，
由浏览器验证覆盖。

| 指标 | 结果 |
| --- | --- |
| 语句 | 96.85% |
| 分支 | 85.05% |
| 函数 | 82.43% |
| 行 | 96.85% |

`api.ts`、`App.tsx`、`session.ts`、`AccountLayout.tsx`、`PersonalDetailsPage.tsx`、`SoldPage.tsx`、
`PurchasedPage.tsx`、`AddressForm.tsx`、`CommentThread.tsx`、`useFavourite.ts`、`ToastProvider.tsx`、
`MarketplacePage.tsx`、`ListingFormPage.tsx`、`AvatarUploader.tsx` 和 `imageRules.ts` 的语句覆盖接近
或达到满值，`ImageUploader.tsx` 为 93.88%。没覆盖到的都属于装饰性或
兜底代码：`CategoryIcon` 里的图标分支、`ListingCard` 和 `format.ts` 中的 `onError` 图片兜底、只在
请求进行中出现的按钮 pending 状态，以及集合请求失败后的"无法加载"提示块。

## 3. 套件是怎么组织的

测试位于 `frontend/tests/`，与 `src/` 同级，在 jsdom 上运行，使用 `@testing-library/react` 和
`@testing-library/user-event`。

API 层的两个套件用一个会记录调用的 `fetch` 替身（`tests/testUtils.ts`）取代真实 `fetch`，因此测试
可以断言客户端实际发出的 URL、方法和请求头。页面套件保留真实的客户端接线，改用 `vi.spyOn` 监视
导出的 `api` 对象，把断言停在页面真正依赖的层面上：调用了哪个接口、传了什么参数。

`tests/renderScreen.tsx` 把页面挂载在应用真正使用的 Provider 里——一个关掉重试的临时
QueryClient、一个按被测路由和 history state 初始化的 `MemoryRouter`，以及 toast 容器；另外提供
`renderTree`，供需要自带路由表的 shell 测试，以及需要真实 `AccountLayout` 通过 outlet context 传入
汇总数据的概览页使用，还有 `LocationProbe` 用于断言跳转的落点。

上传测试需要三个辅助工具，都放在 `tests/testUtils.ts`。jsdom 既没有实现 `URL.createObjectURL` 也没有
实现 `URL.revokeObjectURL`，因此 `stubObjectUrls()` 装上替身，返回可预测的 `blob:preview-N` 地址并
记录每次释放，泄漏相关的断言就靠它。`imageFile()` 用几个真实字节造出 `File` 并改写 `size`，所以
6 MB 被拒的场景不需要真的准备大文件。`mediaFixture(id)` 返回上传接口的响应结构。

有一点值得留给后来扩展这些套件的人：`userEvent.upload` 会按 input 的 `accept` 静默过滤传给它的文件，
所以 `.txt` 永远走不到组件里。类型被拒的场景改用 `fireEvent.drop` 打在上传网格上，顺带把拖放区也覆盖
了。上传组件是受控组件，因此这些测试挂了一个小壳组件，用 `useState` 持有数组并记录每一次回调值，
载荷断言读取最后一次。

订单相关测试共用 `tests/testUtils.ts` 里的 `orderFixture`、`addressFixture` 和 `summaryFixture`。
买家流程回归测试在 `api.purchases` 替身后面保留一个可变的 `status` 变量，因此每次状态流转后的重新
拉取返回的都是后端真会给出的新状态，而不是过期的旧副本。

## 4. 测试发现的缺陷

- 发布表单发送的是 `category`，而序列化器要的是 `category_id`，于是发布失败，返回的校验错误也没有
  地方显示。现在的载荷测试把五个可写字段全部钉死。
- 清空顶栏搜索框后 URL 里仍留着上一次的 `q`，列表继续显示旧结果。shell 套件断言该参数被移除。
- `useInfiniteQuery` 在最后一页之后仍然显示"Load more listings"，因为按钮由当页条数而不是 `next`
  决定。翻页测试断言按钮会消失。
- 退出登录后上一位用户的商品数据仍留在查询缓存里，同一浏览器上的下一位用户会短暂看到。退出测试
  断言缓存已被清空。
- `Order.listing` 最初被标注为完整的 `Listing`，但订单序列化器只嵌了一份摘要，没有 `description`
  和 `item_condition`。写订单辅助函数的测试时暴露了这个不一致，现在改用范围更窄的 `OrderListing`。
- 个人资料与安全页读取的字段，在一个接口里嵌在 `profile` 下，在另一个接口里被摊平到用户对象上，
  因此编辑页可能打开时是空的。`profileValue` 的测试把两种结构都钉住，`User` 类型也同时声明了它们。
- 个人资料表单一开始保存时会提交全部字段，导致没改过的邮箱在后端唯一性校验里和自己冲突。现在
  `changedFields` 只提交改动过的字段，并由一个单元测试和一个页面测试共同守住。
- `request()` 给所有请求体都加上 `Content-Type: application/json`，这会让每一次上传都失败，因为
  multipart 的分隔串必须由浏览器自己写进这个头。该判断在第三阶段规划时就已修好，现在有一个 API
  测试断言 `FormData` 请求体发出时不带 content type、且带着 `X-CSRFToken`。
- 编辑时只发 `{file_id}` 会把种子数据里的外链图片丢掉，因为那些图片背后没有上传记录。编辑回归测试
  钉住了混合载荷：原有图片用 `{image_url}`，新上传的用 `{file_id}`。

## 5. 浏览器验证

环境为 PostgreSQL 16、运行在 `:8000` 的 Django 和运行在 `:5173` 的 Vite；先以种子卖家
`demo_seller` 登录，再用界面新注册的第二个账号登录。

已确认：浏览页在原型设计下渲染出 hero、分类栏、排序页签和带价格的卡片；详情页显示图集、标签、
参数和拥有者控件；发表提问后标题变为 `Questions · 1`，而空提交被 `Comment cannot be empty.` 拒绝；
卡片上的收藏按钮提示 `Saved to your list`，商品出现在 `/account/saved`，在那里 Remove 提示
`Removed from saved items` 并留下 `No available favourite listings.`；空表单提交会同时给出五条字段
提示，发布成功提示 `Listing published`，编辑会回填并提示 `Changes saved`，删除先询问
`Delete this listing?` 再提示 `Listing deleted`；退出登录回到 `/login`，密码错误给出
`Invalid login credentials`，注册完成后回到登录页并带有 `Account created. Please sign in.`；搜索
无结果时显示 `No listings found.` 和 `Clear search`。

2026-09-14 又做了第二轮真实环境验证，覆盖账户中心和两处上传入口。`/account/sold` 列出五笔订单，
`Mark as shipped` 只出现在 `to_ship` 那张卡片上，点 Completed 页签后地址变为 `?tab=completed` 并只
剩一笔；`/account/purchased` 显示两笔订单；概览页用一次 `/me/summary` 请求给出资料完成度和本月成交
数；`/account/addresses` 新建了一个地址、显示出 `Set as default`，再通过确认弹窗删除并提示
`Address removed`；`/account/security` 和 `/account/saved` 都渲染出真实数据；在别人的商品上打开结账
弹窗，里面带着买家地址和"模拟支付"说明，随后取消，没有真的下单。一张头像和一张商品图分别从选择
文件经 `POST /uploads` 存入后端再显示回页面，重复上传相同字节会通过后端的 `(owner, checksum)` 去重
返回同一个地址。改密码接口是直接走 HTTP 验证的：当前密码错误和新密码过短都返回 400 字段错误，会话
保持有效，也没有真的改动任何密码。

## 6. 未覆盖的部分

- 浏览器里 `to_ship` 之后的订单流转。发货完成之后的状态变化是通过接口和套件验证的，真实环境那轮
  停在了 `Mark as shipped`。
- 通过设置弹窗真正改一次密码。该接口改用 HTTP 验证，种子账号的密码保持文档里写的那个。
- 视觉回归。设计还原程度是人工对照 `frontend/legacy-prototype/` 判断的，CI 里没有截图比对。
- 自动化套件里的图片上传。所有上传测试都把 `fetch` 或 `api.uploadImage` 换成了替身；真实的往返由
  第 5 节的浏览器验证覆盖，而不是由 CI 覆盖。
- 用真实指针拖动排序。jsdom 没有拖放实现，排序断言走的是前移、后移和设为封面按钮，拖放区用合成的
  drop 事件覆盖。把一张图拖到另一张上面的路径未经验证。
- 跨浏览器与真实设备布局。响应式规则来自原型样式表，只在一个浏览器里改窗口宽度检查过。
