# 25-checkin-and-history

🟡 部分完成

GET/PUT checkins/tasks 读写本人当日清单。打卡首次 201，重复 409，不重复奖励。新浏览器上下文任务及打卡均恢复。RC2 的 remote 模式改用 /user-center/care-journal。以北京时间的本人打卡为依据，GET 每页 21 条，PUT 允许编辑当日内容，DELETE /{day} 仅删笔记。字段含 day、washed、product、experience、oil。可选字段没有默认判定，空笔记不自动创建。隐私导出包含 care_journal。已验证两个账户隔离、旧日期拒绝、修改与第二浏览器上下文回读、删除后保留打卡。未实测跨时区真机。
