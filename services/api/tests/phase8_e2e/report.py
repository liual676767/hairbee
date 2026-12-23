"""第八阶段全链路测试报告生成器。

由 ``conftest.pytest_sessionfinish`` 在 pytest 会话结束时调用：读取 ``e2e-results.json``，
在 ``docs/phase8/`` 下生成：

- ``e2e-report.md``          —— 全链路测试报告（十条链路逐步骤通过/失败、期望 vs 实际、证据）
- ``e2e-failed-items.md``    —— 未通过项目清单（如有）
- ``e2e-summary.json``       —— 机器可读汇总（供 CI / 看板消费）

报告中的结论完全来自本轮真实执行结果，不含任何预置的「通过」。
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

REPORT_MD = "e2e-report.md"
FAILED_MD = "e2e-failed-items.md"
SUMMARY_JSON = "e2e-summary.json"
FIXES_MD = "fixes.md"


def _load(results_file: Path) -> dict[str, Any]:
    return json.loads(results_file.read_text(encoding="utf-8"))


def _cell(value: Any, limit: int = 400) -> str:
    text = "" if value is None else str(value)
    text = text.replace("\r", " ").replace("\n", " ").replace("|", "\\|")
    if len(text) > limit:
        text = text[: limit - 1] + "…"
    return text


def _summary(data: dict[str, Any]) -> dict[str, Any]:
    chains = data.get("chains") or []
    steps = [s for c in chains for s in (c.get("steps") or [])]
    failed_steps = [
        {"chain": c.get("id"), "chain_title": c.get("title"), "step": s.get("name"), "expected": s.get("expected"), "actual": s.get("actual")}
        for c in chains for s in (c.get("steps") or []) if s.get("status") != "pass"
    ]
    return {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "started_at": data.get("started_at"),
        "environment": data.get("environment") or {},
        "chains_total": len(chains),
        "chains_passed": sum(1 for c in chains if c.get("status") == "passed"),
        "chains_failed": sum(1 for c in chains if c.get("status") != "passed"),
        "steps_total": len(steps),
        "steps_passed": sum(1 for s in steps if s.get("status") == "pass"),
        "steps_failed": len(failed_steps),
        "pass_rate": round((sum(1 for s in steps if s.get("status") == "pass") / len(steps)) if steps else 0.0, 4),
        "failed_steps": failed_steps,
        "chains": [
            {"id": c.get("id"), "title": c.get("title"), "status": c.get("status"), "steps": len(c.get("steps") or []),
             "failed": sum(1 for s in (c.get("steps") or []) if s.get("status") != "pass"), "note": c.get("note", "")}
            for c in chains
        ],
    }


def _verdict(summary: dict[str, Any]) -> str:
    chains_failed = summary["chains_failed"]
    steps_failed = summary["steps_failed"]
    if chains_failed == 0 and steps_failed == 0 and summary["chains_total"] > 0:
        return f"通过 —— {summary['chains_total']}/10 条链路全部走通，{summary['steps_total']} 个检查点全部通过"
    return f"未完全通过 —— {summary['chains_passed']}/{summary['chains_total']} 条链路通过，{steps_failed}/{summary['steps_total']} 个检查点未通过"


def build(results_file: Path, docs_dir: Path) -> dict[str, str]:
    data = _load(Path(results_file))
    docs_dir = Path(docs_dir)
    docs_dir.mkdir(parents=True, exist_ok=True)
    s = _summary(data)
    chains = data.get("chains") or []
    env = s["environment"] or {}

    # ------------------------------------------------------------------ summary json
    (docs_dir / SUMMARY_JSON).write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")

    # ------------------------------------------------------------------ full report
    L: list[str] = []
    L.append("# 发小蜜 · 第八阶段全链路业务联调测试报告")
    L.append("")
    L.append(f"- 生成时间：{s['generated_at']}")
    L.append(f"- 开始时间：{s['started_at']}")
    L.append(f"- 总体结论：**{_verdict(s)}**")
    L.append(f"- 链路通过：{s['chains_passed']} / {s['chains_total']}；检查点通过：{s['steps_passed']} / {s['steps_total']}（通过率 {s['pass_rate'] * 100:.1f}%）")
    L.append("")
    L.append("## 一、测试方式与证据链")
    L.append("")
    L.append("- 每条链路都以真实用户操作顺序走统一网关（FastAPI，`/api/v1/**`）真实 HTTP 接口，不使用函数 monkeypatch 绕过接口；")
    L.append("- 断言同时核对三处：**接口返回**、**PostgreSQL 测试库落库行**（直连查询）、**页面同源聚合接口**（个人中心 overview / 列表 / 详情），专门覆盖「前端显示成功但数据库未更新」「数据库更新但页面未同步」「接口 200 但业务结果错误」三类风险；")
    L.append("- 独立测试库 `hairbee_phase8_e2e`（每次运行重建，不写开发库），独立 Redis DB `/9`，后端为真实 `uvicorn app.main:app` 子进程；")
    L.append("- 外部大模型（文本/视觉/Embedding）使用 **TEST ONLY** 的 `tests.ai.stub_provider_server` / `embed_stub` 确定性桩（1024 维），**不代表真实模型质量**；其余链路（数据库、鉴权、上传质检、推荐过滤排序、积分账本、后台审核、pgvector 检索、隐私删除）全部为真实实现。")
    L.append("")
    if env:
        L.append("### 测试环境")
        L.append("")
        L.append("| 项 | 值 |")
        L.append("|---|---|")
        for k, v in env.items():
            L.append(f"| {k} | {_cell(v, 300)} |")
        L.append("")

    L.append("## 二、链路总览")
    L.append("")
    L.append("| # | 链路 | 目标 | 检查点 | 通过 | 未通过 | 结论 |")
    L.append("|---|---|---|---|---|---|---|")
    for i, c in enumerate(chains, 1):
        steps = c.get("steps") or []
        passed = sum(1 for x in steps if x.get("status") == "pass")
        failed = len(steps) - passed
        status = "✅ 通过" if c.get("status") == "passed" else "❌ 未通过"
        L.append(f"| {i} | {_cell(c.get('title'), 60)} | {_cell(c.get('goal'), 120)} | {len(steps)} | {passed} | {failed} | {status} |")
    L.append("")

    L.append("## 三、逐链路步骤明细")
    L.append("")
    for i, c in enumerate(chains, 1):
        steps = c.get("steps") or []
        passed = sum(1 for x in steps if x.get("status") == "pass")
        failed = len(steps) - passed
        L.append(f"### 链路 {i}：{c.get('title')}")
        L.append("")
        L.append(f"- 目标：{c.get('goal')}")
        L.append(f"- 结论：{'✅ 通过' if c.get('status') == 'passed' else '❌ 未通过'}（{passed}/{len(steps)} 通过）")
        if c.get("note"):
            L.append(f"- 说明：{_cell(c.get('note'), 1200)}")
        L.append("")
        L.append("| # | 检查项 | 结果 | 期望 | 实际 |")
        L.append("|---|---|---|---|---|")
        for j, st in enumerate(steps, 1):
            flag = "✅" if st.get("status") == "pass" else "❌"
            L.append(f"| {j} | {_cell(st.get('name'), 260)} | {flag} | {_cell(st.get('expected'), 300)} | {_cell(st.get('actual'), 420)} |")
        L.append("")
        evid = [(j, st) for j, st in enumerate(steps, 1) if st.get("evidence") is not None or st.get("status") != "pass"]
        if evid:
            L.append("<details><summary>关键证据（失败项与证据字段）</summary>")
            L.append("")
            for j, st in evid:
                if st.get("evidence") is not None:
                    L.append(f"- **步骤 {j}** `{_cell(st.get('name'), 120)}` 证据：`{_cell(json.dumps(st.get('evidence'), ensure_ascii=False, default=str), 1600)}`")
                else:
                    L.append(f"- **步骤 {j}** `{_cell(st.get('name'), 120)}` 失败：期望 `{_cell(st.get('expected'), 300)}`；实际 `{_cell(st.get('actual'), 900)}`")
            L.append("")
            L.append("</details>")
            L.append("")

    # fixes section (optional static file authored alongside code changes)
    fixes_file = docs_dir / FIXES_MD
    if fixes_file.exists():
        L.append("## 四、本轮联调发现并修复的问题")
        L.append("")
        L.append(fixes_file.read_text(encoding="utf-8").strip())
        L.append("")

    L.append("## 五、未通过项目清单")
    L.append("")
    if not s["failed_steps"]:
        L.append("本轮运行无未通过项。")
    else:
        L.append(f"共 {s['steps_failed']} 个检查点未通过，详见 [未通过项目清单]({FAILED_MD})：")
        L.append("")
        L.append("| 链路 | 检查项 | 实际 |")
        L.append("|---|---|---|")
        for f in s["failed_steps"]:
            L.append(f"| {_cell(f['chain_title'], 40)} | {_cell(f['step'], 200)} | {_cell(f['actual'], 420)} |")
    L.append("")
    L.append("## 六、边界与说明")
    L.append("")
    L.append("- 测试中的 AI 分析结果、视觉观察与 Embedding 向量由确定性测试桩生成，验证的是**业务流程、数据流与契约**，不是模型效果；真实模型接入后需另行做效果评测；")
    L.append("- 未配置的外部服务（微信登录、支付、短信、邀请奖励）按设计返回 503/未配置状态，不在本轮十条链路验收范围内；")
    L.append("- 本报告由 `tests/phase8_e2e/report.py` 自动生成，数据源为 `docs/phase8/e2e-results.json`（逐步骤断言结果）。")
    L.append("")
    report_text = "\n".join(L)
    (docs_dir / REPORT_MD).write_text(report_text, encoding="utf-8")

    # ------------------------------------------------------------------ failed items list
    F: list[str] = []
    F.append("# 发小蜜 · 第八阶段全链路联调 · 未通过项目清单")
    F.append("")
    F.append(f"- 生成时间：{s['generated_at']}")
    F.append(f"- 总体结论：**{_verdict(s)}**")
    F.append(f"- 未通过检查点：{s['steps_failed']} 个（链路 {s['chains_failed']} / {s['chains_total']} 条未全部通过）")
    F.append("")
    if not s["failed_steps"]:
        F.append("本轮运行无未通过项。")
    else:
        idx = 0
        for c in chains:
            bad = [st for st in (c.get("steps") or []) if st.get("status") != "pass"]
            if not bad:
                continue
            F.append(f"## {c.get('title')}（{c.get('id')}）— {len(bad)} 项")
            F.append("")
            if c.get("note"):
                F.append(f"> 链路说明：{_cell(c.get('note'), 800)}")
                F.append("")
            for st in bad:
                idx += 1
                F.append(f"### {idx}. {st.get('name')}")
                F.append("")
                F.append(f"- **期望**：{st.get('expected') or '（未填写）'}")
                F.append(f"- **实际**：{st.get('actual') or '（未填写）'}")
                if st.get("evidence") is not None:
                    F.append(f"- **证据**：`{_cell(json.dumps(st.get('evidence'), ensure_ascii=False, default=str), 2000)}`")
                F.append("")
    (docs_dir / FAILED_MD).write_text("\n".join(F) + "\n", encoding="utf-8")

    print(f"[phase8] 报告已生成: {docs_dir / REPORT_MD}")
    print(f"[phase8] 未通过清单: {docs_dir / FAILED_MD} (未通过 {s['steps_failed']} 项)")
    return {"report": str(docs_dir / REPORT_MD), "failed": str(docs_dir / FAILED_MD), "summary": str(docs_dir / SUMMARY_JSON)}


if __name__ == "__main__":
    import sys

    here = Path(__file__).resolve()
    docs = here.parents[4] / "docs" / "phase8"
    res = Path(sys.argv[1]) if len(sys.argv) > 1 else docs / "e2e-results.json"
    print(build(res, docs))
