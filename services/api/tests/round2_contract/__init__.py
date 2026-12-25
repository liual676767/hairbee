"""Agent F · Round 2 契约守护测试包（tests/round2_contract）。

合并期从 tests/round2/ 整体迁出：F 的用例使用相对导入 ``from .conftest import ...``，
需要目录构成 package；而 Agent A 的 test_web_overview.py 使用绝对导入
``from conftest import auth_header``，要求 tests/round2/ 不是 package。两者互斥，
因此 F 的契约测试独立成包，各自带 conftest，互不干扰。
"""
