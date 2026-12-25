# Agent G 任务书 —— 商品详情页做真（路线二：演示商品，站内完整详情 + 诚实标注）

## 背景与决策

用户明确选择**路线二**：**保留合成演示商品数据（虚构品牌），不做真实品牌接入**，但要求"点击商品能跳转、能看到完整的商品信息"这条交互真实成立。

上一轮的红线（不可突破）：
- `data/demo/recommendation/products.v1.jsonl` 与 `apps/web/src/data/products.ts` 里的品牌/名称/价格/功效全部是**虚构**的，**不得**被描述为真实在售商品。
- 数据库有硬约束 `ck_reco_demo_product_no_purchase_url`、校验规则 `DEMO_PRODUCT_HAS_PURCHASE_URL`（ERROR 级）——**演示商品禁止携带 purchase_url**。本轮**不得**放宽这两条。
- **不得**编造新的成分、价格、销量、品牌授权。
- **不得**把演示数据展示成真实数据。

因此本轮的"做真"指的是：
1. **站内跳转真实可用**：列表 → 详情 → 相关商品，路由跳转、状态、返回、深链刷新都能用。
2. **详情页信息完整**：成分表（INCI + 作用）、适用发质、使用方法、注意事项、匹配理由、规格价格**全部展示**，且数据全部来自现有 `products.ts`，一个字段都不许编。
3. **购买入口诚实**：现有 `buy()` 只弹"已复制购买口令"——这是**假的**（没有复制任何东西，也没有口令）。必须改成明确的演示态说明，**不得**伪造"已复制"。
4. **演示标注可见**：详情页与列表页都要有清晰但不喧宾夺主的演示数据标识，写明品牌与价格为演示用途。

## 分支与所有权

- 分支：`feature/G-product-detail`（由主控从 `feat/wechat-miniprogram` HEAD 切出）
- worktree：`D:\hairbee-wt\G`
- **只许改**：`apps/web/**`
- **禁止碰**：`services/**`、`apps/miniprogram/**`、`apps/admin/**`、`apps/web-user-center/**`、任何 `data/**`

## 硬性纪律

1. **只在 `D:\hairbee-wt\G` 内修改文件**。禁止 `cd` 到其他目录改文件；禁止 `git checkout/switch/rebase/merge/push`；只允许 `git add`/`git commit`/`git status`/`git diff`/`git log`。
2. **不要重新创建已有页面**，在 `ProductDetailView.vue`、`ProductsView.vue` 上改进。
3. **不要换框架**（Vue 3 + Vite + vue-router 不变）。**不要 npm install**（node_modules 是共享目录联接）。
4. 遵守 `apps/web/../docs/DESIGN_SYSTEM.md`：**无 Emoji 图标**（用 `lucide-vue-next`）、无假状态栏、无重度玻璃拟态。
5. 提交粒度：一个功能一个 commit，格式 `feat(g): <中文描述>`。

## 必读材料

1. `D:\hairbee-wt\G\docs\round2\INTERFACE_FREEZE.md` §5 Git 纪律
2. `D:\hairbee-wt\G\apps\web\src\views\ProductDetailView.vue` —— 你要改的主文件（注意第 66-69 行的假 `buy()`）
3. `D:\hairbee-wt\G\apps\web\src\views\ProductsView.vue` —— 列表页
4. `D:\hairbee-wt\G\apps\web\src\data\products.ts` —— 6 个商品的**唯一数据源**（只读，不许改）
5. `D:\hairbee-wt\G\apps\web\src\types\index.ts` —— `Product` / `IngredientMatch` / `ProductReview` 类型
6. `D:\hairbee-wt\G\docs\DESIGN_SYSTEM.md` —— 设计规范

## 具体任务

### 1. 修掉假的 `buy()`

当前：
```ts
const buy = () => {
  if (!product.value) return;
  toast(`已复制「${product.value.shortName}」购买口令，前往官方旗舰店`, "success", 2600);
};
```
问题：没有复制任何东西，也没有口令，是**谎报操作成功**。

改为：明确的演示态说明。建议做成一个信息更完整、不误导的入口，例如点击后展示"该商品为演示数据，暂无购买链接；真实商品接入后将在此跳转官方旗舰店"的说明（toast 或页内提示均可，但**不能**说"已复制"）。按钮文案也应改为不承诺购买的说法（如"了解演示说明"或保留"购买"但点击后如实说明）。

### 2. 详情页信息补全

确保以下信息都有清晰、可读的展示区块（缺的补，已有的优化排版）：
- 品牌 / 系列 / 规格 / 价格（含 `originalPrice` 时展示划线价）
- **成分表**：`ingredients: IngredientMatch[]` 的 `name`（+ `inci` 英文名）+ `benefit`，做成列表或表格
- 适用发质标签 `tags`
- 使用方法 `usage[]`（编号步骤）
- 注意事项 `caution`
- 匹配理由（已有"为什么它适合你"区块，确认在有推荐上下文/无上下文两种情况下都不崩）
- 用户评价 `reviews[]`（注意：这些也是演示数据，需与演示标注一致）

### 3. 演示数据标注

- **列表页**：在不破坏现有视觉的前提下，加一处清晰标识，说明当前商品为演示数据集（虚构品牌与价格）。
- **详情页**：在价格或购买区附近标注"演示数据"。措辞要简短，不要写成大段免责声明压垮页面。参考 `services/api/app/products/catalog.py:24-27` 的 `DEMO_PRODUCT_NOTICE` 口径（但不要整段照搬，前端要短）。

### 4. 站内跳转真实性核查

逐个验证并修复（用真实浏览器跑，不要只读代码）：
- 列表页点商品 → 详情页（`/product/:id`）
- 详情页"相关商品" → 另一个详情页（注意同一路由参数变化时组件是否真的重新渲染，这是 Vue Router 的经典坑）
- 详情页浏览器**刷新**（深链直接访问）不白屏
- 返回按钮行为正确
- 不存在的商品 id → 现有"这瓶暂时找不到"空态（保持）

### 5. 回归验证（必须全绿）

```bash
cd D:/hairbee-wt/G/apps/web
npm run typecheck     # 必须 0 错
npm run qa:e2e        # 基线 30/30
npm run qa:extra      # 基线 13/13
```
若你的改动导致既有 e2e 用例失败，**先判断是用例断言了旧的假文案**（那就要同步更新用例，并在报告中说明）还是**真的改坏了功能**（那就修代码）。

## 交付物

1. `feature/G-product-detail` 上的 commits
2. `D:\hairbee-wt\G\docs\round2\G_REPORT.md`：
   - 改动文件清单
   - 逐项说明：假 `buy()` 怎么改的、补了哪些信息区块、演示标注放在哪、跳转核查结果
   - 三个 npm 命令的**真实输出**
   - 明确写出**没做什么**（例如：未接真实品牌、未加 purchase_url、未改后端数据）
3. 最终回复：commit 列表、typecheck/qa:e2e/qa:extra 真实数字、报告路径

## 不许做的事

- 不许改 `data/**` 或后端任何商品数据
- 不许加 `purchase_url` 或任何外链购买地址
- 不许伪造"已复制""已跳转""已购买"之类的成功反馈
- 不许编造新的商品、成分、价格、评价
- 不许把演示数据说成真实在售商品

开始工作。不要问我问题，按上述约束与"诚实优先"原则自行决断，并在报告里记录判断依据。
