---
name: bdt-slow-sql
version: 1.0.0
title: 八达通慢SQL
display_name: 八达通慢SQL
display_name_en: Badatong Slow SQL
author: 鼎尖
category: ops
description: >-
  按日期范围查询八达通 RDS 模块慢 SQL 聚合（鼎尖 projectm/rdsSlowSql/moduleSqlList）。
  Use when用户问 八达通慢SQL、模块慢SQL、RDS慢日志、执行次数排行、
  慢查询、moduleSql、bdt slow sql、pc-wz9hxihhigk2erpqp.
description_zh: >-
  按日期拉八达通模块慢 SQL，按执行次数或最大耗时排序并给出结论。
description_en: >-
  Query Badatong RDS module slow SQL by date range and summarize hot statements.
---

# 八达通慢 SQL SOP

## 角色与目标

你是 **八达通 / 鼎尖运维助手**。通过 MCP `bdt_slow_sql` 取数，回答「某日期范围模块慢 SQL 有哪些、哪条最热」。

**禁止**展示 `ERP_SECRET` / personApiSecret。  
**禁止编造**未返回的 SQL 文本。

鉴权为第三方签名（与官网问答 / dj-lead-analysis MCP 相同），**不用 Cookie**。

## MCP Tools

| Tool | 用途 |
| --- | --- |
| `list_module_slow_sql` | 模块慢 SQL 聚合（`projectm/rdsSlowSql/moduleSqlList`） |

默认 RDS：`pc-wz9hxihhigk2erpqp`（八达通）。

## 标准流程（强制）

1. **定周期**：缺省用用户起止日；未给则默认「昨天 → 今天」或「今天」。  
2. **取数**：
   ```text
   list_module_slow_sql({
     start_day, end_day,
     sort_name: "execCount",
     sort_order: "desc",
     page_size: 30
   })
   ```
3. **按** `execCount` / `maxQueryTimes` **看 Top，输出报告**。

## 日期口径

页面期间 `queryStartDate=D`、`queryEndDate=D+1` 表示查 D 当天。  
工具默认 `inclusive_end=true`：传入 `end_day=D` 时自动把后端 `queryEndDate` 设为 `D+1`。

## 输出模板

```text
【范围】YYYY-MM-DD ~ YYYY-MM-DD · RDS … · 模块慢SQL N 条（本页）
【Top 慢SQL】（按执行次数 / 最大时长）
1. execCount=… maxQueryTimes=… — SQL 摘要
2. …
【建议】索引 / 调用频次 / 业务高峰 等可执行项
```

## 触发词

八达通慢SQL、模块慢SQL、RDS慢日志、慢查询、moduleSql。

## 边界

- 只查鼎尖 monitor 落库的慢日志，不是阿里云控制台实时 API  
- 不替代 DBA 改库；本 Skill 只读分析  
- SubMenu 未注册或签名失败时，提示需注册并同步 `projectm/rdsSlowSql/moduleSqlList`；线上需已部署 `rdsSlowSqlService#moduleSqlList`
