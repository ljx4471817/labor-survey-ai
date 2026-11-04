# 2027 年制度变更迁移执行结果

执行日期：2026-11-04
分支：`codex/regulations-2027-migrate`

## 输入与转换

- 源文件：`C:\Users\Administrator\Desktop\劳动力调查制度（2027）_修订模式 (1).doc`
- 检测到 711 处修订、0 条批注；按接受全部修订后的最终稿转换。
- Markdown：`knowledge-base/raw/markdown/2027/劳动力调查制度（2027年定期报表）-修订转换.md`
- QC：85,406 bytes、33,632 字符、无乱码字符、必要章节齐全。
- 原始 `.doc` 未修改。

## 指标迁移

- `indicator_catalog.json`：2026 / 63 项 → 2027 / 61 项。
- 新增：F26、F26.1、F26.2、F27。
- 删除旧创建者与旧互联网业务指标；工作情况、无工作情况按新题号顺移。
- `migration_map.json` 已执行 `--write`。
- 修正 `migrate_indicators.py`：
  - 重命名链一次性原子替换，避免 F31→F30→F29 连锁误改；
  - 正文替换支持指标代码紧跟中文的场景；
  - catalog 按 removed → renamed → added 顺序应用；
  - 支持顺移到当前 catalog 尚不存在的新编号。
- 修正 `validate_faq.py`：`_indicators_removed` 进入待复核警告，不再误报未知编号。

## FAQ 清理

- 迁移后 435 条，删除 2 条过时创建者条目后为 433 条。
- 已按建议改写 19 条，删除 2 条。
- 尚待人工处理 9 条：
  - `083, 093, 125, 127, 139, 306, 308, 319, 335`
- 清单：`reports/regulations-2027-conversion/removed-entries-review.md`
- FAQ 验证：0 errors。
- 另修复 105 个 FAQ 字段和 10 个 eval 字段的顺移正文引用。
- 制度来源年份已从 2026 对齐到 2027；独立题库和历史年份保留原样。

## 索引与验证

- `rebuild_all.py` 全量重建成功：
  - Chroma QA：433
  - Chroma chunks：142
  - BM25：575
- 全量测试：425 passed，16 skipped。
- 全量 eval：114/114 = 100%。
- 本地 8765 后端已停止。
- LLM 路由已恢复为原状态：`dashscope`、自动模式。

## 其他

- `.codex/skills/regulations-migrate/SKILL.md` 中旧项目路径已改为当前路径。
- `knowledge-base/_here_test.json` 已按用户确认删除。