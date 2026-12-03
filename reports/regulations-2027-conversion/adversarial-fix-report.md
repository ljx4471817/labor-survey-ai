# 2027 制度迁移 · 多 Agent 对抗性测试修复报告

日期：2026-11-04
分支：`codex/regulations-2027-migrate`

## 测试发现

- FAQ 正文仍残留旧 `F25/F28/F28.1` 语义，且部分条目挂错 `F32/F42/F18.1`。
- 无工作模块存在旧编号和错误跳转流程。
- eval 仍有旧 `F27` 收入语义、旧来源问题号。
- `rebuild_all.py` 只扫描顶层 Markdown，未选中 `2027/` 子目录中的新制度，导致 2026 制度 chunk 进入索引。
- 原始指标讲解与题库仍含旧平台/创建者语义。
- `migrate_indicators.py` validation error 时返回 `0`，自动化无法识别失败。

## 已修复

- FAQ：修复 29 条正文/指标/source 问题，删除 3 条过时条目，当前 432 条。
- eval：修正 11 条来源与收入指标引用，当前 114 条。
- Markdown：
  - 更新指标讲解中的 F25/F26/F27 与后续顺移编号；
  - 更新专业题库收入题 F26→F25；
  - 更新四川题库外卖骑手两道旧语义题。
- 索引源：`rebuild_all.py` 自动选择最新年度制度，排除旧 2026 制度文件。
- 迁移脚本：validation error 返回非零退出码，补充 eval 替换与退出码测试。
- 通过 CRLF/CR 清理，`git diff --check` 通过。

## 最终验证

- FAQ：432 条，`validate_faq.py` 0 errors。
- Chroma：QA 432、chunk 146。
- BM25：578（QA 432 + chunk 146）。
- 旧制度 chunk：0。
- 旧语义/旧代码 chunk：0。
- `_indicators_removed`：0。
- pytest：430 passed，16 skipped。
- eval：114/114 = 100%。
- 本地后端已停止，LLM 路由恢复 `dashscope` 自动模式。