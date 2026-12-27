# 06-database-schema

✅ 已完成并验证

隔离 PG 17.12，public 共 76 张表，pgvector 0.8.6。users、refresh_tokens 负责认证，桥接 uc_users。integration_analysis_links 绑定任务，uc_daily_tasks 以用户和日期隔离。reco_dataset_versions 管理版本。此结论只覆盖本地建表与回读。
