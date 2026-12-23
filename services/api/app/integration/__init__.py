"""第六阶段集成层（integration glue）。

本包只包含「跨阶段接线」代码，不复制、不改写任何阶段的业务实现：

- ``env``          数据库 URL 归一化与模块选择（HAIRBEE_MODULES）
- ``envelope``     统一错误信封（同时兼容 {code,message,data,request_id} 与 {"error":{...}}）
- ``auth_bridge``  第一阶段 JWT → 第五阶段 uc_users 的身份桥接
- ``report_bridge``第三阶段分析报告 → 第五阶段 uc_reports 的幂等投影

所有文件均为第六阶段新增，不属于任何原阶段交付物。
"""

__all__ = ["env", "envelope", "auth_bridge", "report_bridge"]
