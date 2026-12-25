# 发小蜜 HairBee 2.0 · 合并记录（MERGE_LOG）

> 第五阶段执行记录。格式见 `INTEGRATION_PLAN.md` §3.2。

---

## 0. 合并前状态

| 分支 | 起点 | HEAD（合并前） |
|---|---|---|
| `feature/ui-integration` | `feature/ui-audit-baseline` @ `c171544` | 合并基线 |
| `feature/ui-home` | `b486f67` | 见 §1 |
| `feature/ui-detection` | `b486f67` | 见 §1 |
| `feature/ui-commerce` | `b486f67` | 见 §1 |

---

## 1. 合并顺序与结果

_（合并执行后填写）_

---

## 2. 冲突记录

_（逐个填写）_

---

## 3. 合并后主控修复项（必须全部处理）

> 这些是「单个 Agent 视角看不到、但跨页对照后必须修」的问题。每条都要有验证。

### M-01 · 首页 Hero 在 320px 下出现大片空白

- **现象**：截图 `docs/ui-upgrade/screenshots/home/client-home-320-viewport.png` 显示，主标题与蜜蜂之间、蜜蜂与按钮之间有合计约 400px 的空白，首屏只呈现「标题 + 孤立的蜜蜂 + 两个按钮」，显得空旷而非精致。
- **原因**：`.hero { min-height: calc(100vh - 180px); display:flex; justify-content:space-between }` 强制 Hero 撑满一屏，而内容量不足（1 行问候 + 2 行标题 + 1 张图 + 2 个按钮），`justify-content: space-between` 把空隙平均分配。
- **修复方向**：去掉 `min-height: calc(100vh - 180px)`，改为内容驱动的自然高度（建议 `padding: 24px 18px 20px`，图片 `200×200`，标题与图片间距 `16px`）。首屏「不超过 3 个功能入口」的要求仍然满足，因为快捷入口本来就在 Hero 之外。
- **验证**：320 / 390 / 430 三档截图，Hero 底部到快捷入口之间无 > 32px 的异常空隙。
- **状态**：待修

### M-02 · `mine` 页 `coupon` 图标不存在

- **现象**：`apps/client/src/pages/mine/index.vue` 使用 `uni-icons type="coupon"`，字库无 `uniui-coupon`，渲染为空白。
- **状态**：待确认（第四阶段 Agent 负责范围内，需核对是否已改为 `wallet`）

### M-03 · 跨端令牌收口

- **目标**：`python -I -X utf8 scripts/ui_consistency_check.py` 的「非令牌色值」总数：
  - `apps/client` 侧 ≤ 5
  - `apps/web` 侧 ≤ 20（现有 180 个色值，主要集中在 `ProfileView`/`PhotoView`/`ReportView`/`CheckinView`/`HistoryView`）
- **状态**：待修（合并后统一处理）

### M-04 · 演示标注完整性

- H5 `AnalyzingView.vue` 必须有「当前为演示进度，非真实模型推理」
- H5 `AdvisorView.vue` 必须有「当前为规则回复（演示），未接入大模型」
- 所有评分/匹配度数值旁有「规则推导」
- **状态**：待核对

---

## 4. 已知遗留（不阻塞本次交付，但须如实记录）

| 项 | 说明 |
|---|---|
| 小程序问卷字段未与后端对齐 | `QuestionnaireAnswers` vs 后端 `Questionnaire`（`extra="forbid"`）仍不一致。第三阶段按指令未改字段，因此**小程序端仍无真实 AI 链路**，报告页为演示数据 + 明确标注 |
| `qc-capture.mjs` 只检测横向溢出 | 纵向遮挡靠人工看图，脚本本身未升级 |
| 微信小程序真机未验证 | 无开发者工具 GUI 与真机 |
| 安全门禁未放行 | 见 `TEST_REPORT.md` §3 |
