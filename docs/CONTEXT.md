# 项目领域词汇表（CONTEXT）

> 本文件是项目级领域词汇的单一真相来源。新开发者 / AI agent 进入项目时，先读本文件。
> 配合 `docs/adr/` 一起用：CONTEXT 定义概念，ADR 记录决策。

## 1. 用户与角色

| 概念 | 定义 | 在哪里 |
|------|------|------|
| 辅助调查员 | 国家统计局贵阳调查队系统内的调查员，本系统的主要用户 | `whitelist_db.user.name` + `phone` |
| 调查户 | 被调查的家庭户/住户，是制度文档的对象 | 仅在 KB 与制度文档中出现，后端无显式字段 |
| 制度 | 《劳动力调查制度》年度定稿，国家统计局发布；新版放年份子目录，`rebuild_all.py` 按最新年份选择，同年份优先 `定稿`、其次 `修订转换` | `knowledge-base/raw/markdown/<YYYY>/劳动力调查制度（YYYY年定期报表）-*.md` |
| 调查周期 | 通常是月度调查 | 仅在 KB `source` 字段和制度文档章节中出现 |
| 参考周 | 调查时点前一周，作为就业状态判定的时间窗口 | KB 与制度文档，后端无显式字段 |
| 包工头 | 自行组织工人承接建筑工程、自负盈亏的个人承包者；总队口径下只要仍在从事包工头工作即视为就业，无论参考周内是否有在建项目。可能建议 F10「否」的负面场景统一走固定兜底话术，不做自动判定（详见 ADR 0023、0024） | KB 条目 429-434、ADR 0023、0024 |

## 2. 指标与编号

| 概念 | 定义 | 在哪里 |
|------|------|------|
| 指标 | 制度文档定义的统计指标（2027 口径：F25 = 上月工作报酬，F27 = 平台派单/按订单计酬） | `knowledge-base/indicator_catalog.json` |
| 指标编号 | `F` 前缀 = 制度正式指标；`H` 前缀 = 制度草稿/试行指标 | `indicator_catalog.json` 每个指标的 `id` 字段 |
| `indicators` 字段 | KB 中每条 QA 关联的指标编号列表 | `knowledge-base/qa/faq.json` 每条 QA |
| `_indicators_topic` | 非指标类条目标记（如程序、抽样、入户技巧） | `faq.json` 部分条目的特殊字段 |
| `migration_map.json` | 制度变更时指标 rename/remove/add 的映射；`added[].module` 可选，默认 `工作情况` | `knowledge-base/migration_map.json` |
| `regulations-migrate` skill | 制度变更时的标准化 7 步流程 | `.codex/skills/regulations-migrate/` |

## 3. 区域五级

| 概念 | 定义 | 在哪里 |
|------|------|------|
| 区域五级 | 省 / 市 / 县 / 乡 / 社区 五个层级的行政区划 | `query_log._REGION_LEVELS`、`feedback_analytics.REGION_LEVELS` |
| 区域下钻 | Dashboard 从 province 逐级下钻到 community | `GET /api/admin/feedback/stats/region`（支持 cascading 过滤） |
| 省级行政区划代码 | 稳定识别省级行政区划的标准代码，省级知识包绑定使用它作为主键；名称和简称仅用于显示与兼容 | ADR 0026 |
| 省级行政区划目录 | 仅维护省级行政区划代码、规范名称和兼容别名的全国目录；它与按省逐步补充的标准调查点目录相互独立 | ADR 0026 |
| `province_catalog.json` | 34 个省级行政区划代码、规范名称和兼容别名的唯一数据源；账号省名先经它归一为代码 | `knowledge-base/shared/province_catalog.json` |
| 知识包版本兼容解析 | 选择当前全国发布版本，并为已绑定省份选择基于该全国版本的省级发布版本；不兼容时保留最后一个兼容组合，没有可用省级版本时显式失败 | `backend/app/services/kb_pack_resolver.py` |
| `LSX_KB_PACK_ENABLED` | 多知识包运行时总开关；默认 0，关闭时完全绕过注册库、省份目录和独立索引 | `.env` / `kb_pack_runtime.py` |
| 独立 release 检索 | 每个 release 使用隔离的 Chroma 目录和 BM25 文件；缓存 key 包含 release_id，避免同条数串包 | `rag/index_paths.py` / `rag/retriever.py` / `rag/bm25.py` |
| `rule_key` 覆盖 | 全国包与省级包同时检索后，省级条目按 rule_key 确定性优先，被覆盖的全国条目不作为并列结论 | `rag/combination_retriever.py` |
| `global_entry_key` | `kb_id:release_id:entry_id` 的全局唯一知识条目键；避免跨包三位 QA ID 冲突并进入日志/来源快照 | `rag/combination_retriever.py` / `models/schemas/chat.py` |
| 省份热点隔离 | 热点按账号省份缓存和过滤；`province_code` 优先，老日志按 `province` 兼容 | `persistence/query_log.py` / `services/hot_questions.py` |
| 知识包注册库 | 独立于白名单/会话/日志/测验的知识包管理库；保存知识包、不可变版本、省份绑定和管理审计 | `backend/data/knowledge_admin.db` / `knowledge_registry.py` |
| `LSX_DB_KB_ADMIN` | 知识包注册库后端选择变量；PG DSN 或 SQLite 路径，未设置时使用默认 SQLite 文件 | `.env`（可选） / `knowledge_registry.py` |
| 知识包发布 | 只有 `build_status=success` 且 `eval_status=passed` 的不可变版本能移动包的 `current_release_id`；回滚同样复用已通过版本 | `knowledge_registry.py::publish_release / rollback_release` |
| `artifact_manifest.json` | release 产物清单，记录语义产物（bm25 / chunks / chroma.sqlite3）的大小和 SHA-256；chroma 派生段文件打开即重写、不参与校验 | `release_artifacts.py` |
| `/kb-admin` | 知识包管理页，展示包 / 版本 / 省份绑定 / 审计 / 检索预览；写操作仅系统管理员，省级业务管理员只读本省组合 | `backend/static/kb-admin.html` / `backend/app/api/kb_admin.py` |
| 知识包漂移 | 知识包源内容与已发布 release 不一致的状态；检测脚本输出 OK / DRIFT / NEW / PENDING / CHECK / ORPHAN，生产机每 2 小时自动检测，有漂移即触发发布链路 | `scripts/kb_pack_drift.py` / `docs/runbooks/20261030-kb-drift-monitor-and-release-chain.md` |
| `adopted_sources` | 省级包已采纳的外部参考资料；来源 `source` 原样保留，适用范围由包归属决定 | `knowledge-base/packs/*/manifest.json` |
| 标准调查点目录 | 供白名单表单选择的省 / 市 / 县 / 乡 / 社区标准调查点集合；它不是账号数据或知识内容 | `backend/data/region_points.json` |

> **注意**：`query_log` 和 `feedback_analytics` 各自维护一份区域层级元组，修改层级时要同步两处。

## 4. 知识库检索

| 概念 | 定义 | 在哪里 |
|------|------|------|
| QA 条目 | KB 中结构化的人工整理条目（question + answer + indicators），当前 432 条 | `knowledge-base/qa/faq.json` |
| Chunk 条目 | 制度文档 markdown 切片入库后的检索单元，当前 146 条 | `knowledge-base/chunks.jsonl`（构建产物） |
| 双轨检索 | QA 与 chunk 双源同时入库，BM25 + Chroma 都覆盖 | `build_bm25.py` / `bm25.py` 同时加载两源 |
| Hybrid 检索 | Chroma 向量检索 + BM25 关键词检索 + RRF 融合 | `rag/retriever.py` 的 `retrieve()` 函数 |
| RRF | Reciprocal Rank Fusion，Cormack 2009 提出的排名融合算法，c=60 | `rag/pure.py::rrf_fuse()` |
| `doc_type` | 元数据字段，区分 QA 条目和 chunk 条目 | `rag/prompts.py.format_kb_results` 据此分别渲染 |
| 全国基础知识包 | 承载全国统一制度、指标定义和通用填报指导的知识内容 | ADR 0026 |
| 知识包 | 可独立构建、发布和回滚的知识内容单元，包含知识条目、来源内容、检索索引和评估集；不包含账号、调查点目录或模型配置 | ADR 0026 |
| 内容适用范围 | 决定一条知识内容归入全国包还是省级包的业务边界；由人工按实际服务对象确定，不按资料标题自动推断 | ADR 0027 |
| 来源出处 | 知识内容原始资料的名称，保存在 QA/chunk 的 `source`，与内容适用范围分离且不得为了归包而篡改 | ADR 0027 |
| 采纳来源 | 某省已经实际采用的外省参考资料；可归入省级包，但保留原始 `source` 并在 manifest 记录 `adopted_sources` | ADR 0027 |
| 省级知识包 | 承载某省特有解释、操作口径和差异规则的知识内容；检索时优先于全国基础知识包 | ADR 0026 |
| Embedding | 将 QA、chunk 和用户问题映射为语义向量；当前模型为 DashScope `text-embedding-v4` | `DASHSCOPE_MODEL` / `rag/retriever.py::embed_query` |
| 近一月热点问题 | 对话前台展示的滚动 30 天热门 QA；调查员只看当前省份有效知识包范围内的热点，管理端支持按知识包 / 省份下钻；仅统计有 top1 QA 的成功 RAG 请求，最多展示 5 条标准问法 | `services/hot_questions.py` / `api/hot_questions.py` / `static/index.html` |
| `top_qa_id` | chat 命中 QA 时记录的 top1 QA 条目 ID；不回填历史数据 | `query_log.db` 的 `query_log` 表 / `api/chat.py` |
| 全局知识条目键 | 跨知识包唯一标识一个知识条目的复合键，由知识包标识和包内条目标识组成；用于日志、热点和反馈归因 | ADR 0026 |
| 业务规则键 | 知识内容覆盖和迁移时使用的稳定业务规则标识；同一规则的不同问法共享该键，省级同键内容覆盖全国同键内容 | ADR 0026 |
| Grounding 锚点 | RAG 回答缺失 top1 QA 关键词、场景词或指标编号时，追加的知识库内要点提示 | `rag/grounding.py` / `api/chat.py` |
| 历史会话 | 服务端按手机号永久保存的连续问答；用户可跨设备继续，管理端不可直接查看完整内容 | `persistence/conversations.py` / `api/conversations.py` |
| 会话轮次 | 一条用户消息 + 一条成功助手回复；失败轮次不进入会话 | `api/chat.py` / `persistence/conversations.py` |
| 来源快照 | 助手回答当时命中的 QA / 图片 / 来源 / 分数快照，用于历史回看还原依据 | `conversation_messages.sources_json` |

## 5. 检索模式枚举

> **使用位置**：`backend/app/core/constants.py::RetrievalMode`

| 模式 | 含义 | 触发条件 |
|------|------|--------|
| `rag` | 命中 KB 且 LLM 生成有效回答 | LLM 回答未触发 REFUSAL_PATTERNS |
| `out_of_kb` | LLM 主动拒答（"未找到相关内容"） | `REFUSAL_PATTERNS` 正则命中 |
| `out_of_scope` | 问题超出劳动力调查范围 | `is_in_scope()` 关键词过滤 |
| `ambiguous` | 多轮上下文中第 1 轮问题太模糊，需要追问 | `is_ambiguous()` 启发式 |

## 6. 反馈闭环

| 概念 | 定义 | 在哪里 |
|------|------|------|
| 反馈事件 | 调查员对 AI 回复的采纳/不采纳投票 | `POST /api/feedback` 写入 `backend/data/feedback.jsonl` |
| 反馈评级 | `up` = 采纳 / `down` = 不采纳 | `backend/app/core/constants.py::FeedbackRating` |
| 答案纠错反馈 | RAG 命中后选择“答案不正确，反馈”时必填的 `corrected_answer` + `evidence`；同一 `phone + request_id` 只能提交一次 | `POST /api/feedback` / `backend/data/feedback.jsonl` |
| 反馈复核 | 管理员对负面反馈标记 `accepted` / `rejected`，可改判，最新事件生效 | `POST /api/admin/feedback/resolve` / `backend/data/feedback_resolved.jsonl` |
| 复核状态 | `pending` / `accepted` / `rejected`；Dashboard 按状态分组展示 | `services/feedback_reviews.py` / `static/dashboard.html` |
| Query 日志 | 每次 chat 请求的元数据（不含答案内容），也是使用频率趋势的数据源 | `backend/data/query_log.db`（SQLite） |
| 使用频率趋势 | 按 UTC+8 自然日聚合的每日对话次数；每次 `/api/chat` 算一次，支持 7/30 天窗口并补零 | `persistence/usage_trend.py` / `api/usage_trend_admin.py` / `static/dashboard.html` |
| 开始新对话 | 前台加载历史会话后的显式出口；清空当前会话与会话 ID，保留输入内容 | `static/index.html` |
| Dashboard | 数据看板：系统管理员全量（KB 复核队列 / 使用监测）；区县业务管理员登录直落「白名单管理」独立页，进入数据看板默认「使用监测」；顶部统一导航（数据看板 / 测验管理 / 白名单管理） | `backend/static/dashboard.html` |
| KB 改进候选 | 现在仅来自用户提交的负面反馈修正建议，不再从高频 query 自动生成 | `services/feedback_reviews.py::build_improvement_candidates` |

## 7. 鉴权与权限（PRD 权限系统改造后）

| 概念 | 定义 | 在哪里 |
|------|------|------|
| 手机号白名单 | 通过手机号 + 5 级区域预登记的可访问用户列表；**whitelist.db 是实时唯一事实源**（xlsx 仅初始导入/恢复模板） | `backend/data/whitelist.db`（SQLite） |
| `admin_level` | 业务管辖范围；界面表述为「管理范围」，取值：省级 / 市级 / 区县 / 调查员 | `whitelist` 表 + `core/constants.py::AdminLevel` |
| `sys_role` | 系统职能；界面表述为「账号类型」，取值：系统管理员 / 业务管理员 / 普通用户 | `whitelist` 表 + `core/constants.py::SysRole` |
| 标准调查点 | 白名单新增时四级区域的唯一可选数据源；先由源 Excel 转成 JSON，再通过接口下发 | `backend/data/region_points.json` / `services/region_points.py` / `api/whitelist_regions.py` |
| 调查点选择器 | 白名单表单中省 / 市 / 县 / 乡镇 / 社区的可搜索级联下拉；新增流程不允许手填兜底 | `static/whitelist-form.js` / `static/whitelist.html` |
| 系统管理员 | `sys_role=系统管理员`，仅 1 人（`.env` 的 `LSX_SYSTEM_ADMIN_PHONE` 指定）；全后台：反馈/KB/LLM/审计 | `.env` → `whitelist_db._migrate` 强制 active=1 |
| 业务管理员 | `sys_role=业务管理员`，按 `admin_level` 管辖本区域白名单 + 只读统计；市级及以上可管理测验 | `infra/auth.py` |
| `region_scope(actor)` | 管辖范围元组 (province, city, county)；系统管理员 = None（无限制） | `infra/auth.py` 纯函数 |
| `in_scope(actor, target)` | 目标记录是否在管辖范围内（省级=同省，市级=同市，区县=同县） | `infra/auth.py` 纯函数 |
| `allowed_admin_levels(actor)` | 业务管理员可为目标设置的管理员层级上限 | `infra/auth.py` 纯函数 |
| 保护测试号 | 13985000001-4：仅系统管理员可操作 | `infra/auth.py::is_protected_phone` |
| HMAC token | 登录后由服务端签发的 token，前端存在 localStorage | `infra/auth.py::sign_token` / `verify_token` |
| `LSX_AUTH_SECRET` | HMAC 签名的密钥（生产必须设置） | `.env` |
| `LSX_SYSTEM_ADMIN_PHONE` | 系统管理员手机号（未设置时系统管理员专属功能 403） | `.env` |
| `LSX_CONVERSATIONS_DB_PATH` | 会话历史 SQLite 路径；默认 `backend/data/conversations.db` | `.env` / `persistence/conversations.py` |
| `require_user` | 登录 + 每次请求查 whitelist 确认 active（停用即时生效） | `infra/auth.py` |
| `require_whitelist_admin` | `sys_role ∈ {系统管理员, 业务管理员}`，返回完整 user | `infra/auth.py` |
| `require_quiz_admin` | `sys_role ∈ {系统管理员, 业务管理员}` 且 `admin_level ∈ {省级, 市级}` | `infra/auth.py` |
| `require_quiz_stats` | `sys_role ∈ {系统管理员, 业务管理员}`（任意层级，完成率只读） | `infra/auth.py` |
| `require_system_admin` | `sys_role = 系统管理员` | `infra/auth.py` |
| 白名单审计 | 所有写操作留痕（actor/action/target/before/after），保留 12 个月 | `whitelist_audit` 表 + `whitelist_db.log_audit` |
| 手机号正则 | 11 位、`1[3-9]` 开头 | `models/schemas/admin.py::WhitelistEntry.phone` |
| 软删除 | 删除白名单不真删，标记 `active=0`；`PATCH .../enable` 恢复 | `persistence/whitelist_db.py::delete(soft=True)` / `enable` |
| 权限迁移脚本 | 上线前 dry-run 输出 diff，apply 前自动备份 | `scripts/migrate_whitelist_rbac.py` |

## 8. 部署与运行

| 概念 | 定义 | 在哪里 |
|------|------|------|
| Quick Tunnel | Cloudflare Tunnel 无域名模式，每次启动 URL 变 | `scripts/start_tunnel.bat` |
| Named Tunnel | Cloudflare Tunnel 绑定自有域名（生产模式，未启用） | 待 ADR 备案决策后启用 |
| DeepSeek 提额 | 单账号 ~45 并发连接瓶颈 | `reports/llm-bottleneck-analysis-20260629.md` |
| LLM 三级路由 | MiniMax M2.7-highspeed（主）→ qwen-flash（DashScope，额度用尽优先）→ DeepSeek flash（最后兜底）；5h>=85% 或 7d>=90% 切下一级，用量回落 <70% 且 7d<85% 且冷却 30min 回主；状态 backend/data/llm_route.json | `llm_router.py` / `minimax_quota.py` / `llm_switch_job.py` |

## 9. 数据库双后端（2026-09 起）

| 概念 | 定义 | 在哪里 |
|------|------|------|
| 双后端适配层 | 5 个持久化库经 `db.connect(target)` 建连；`postgres://`/`postgresql://` 开头 → PG（psycopg 3），其余 → SQLite 路径；不引入 ORM | `backend/app/persistence/db.py`（唯一连接创建点） |
| `LSX_DB_*` 环境变量 | 5 库各自独立选后端：`LSX_DB_WHITELIST` / `LSX_DB_CONVERSATIONS` / `LSX_DB_QUERY_LOG` / `LSX_DB_QUIZ` / `LSX_DB_KB_ADMIN`；未设置回落 SQLite 默认路径 | `.env.example` + `docs/pg-migration.md` |
| `GENERATED BY DEFAULT AS IDENTITY` | PG 自增主键策略（非 ALWAYS）：迁移脚本需显式写入 SQLite 的 id，迁移后由脚本 setval 重置序列 | 各模块 `_SCHEMA_PG` |
| 语句级 SAVEPOINT | PG 侧每条语句包 SAVEPOINT，失败只回滚该语句，对齐 SQLite 幂等迁移语义 | `db.py` `_PGConnection.execute` |

## 10. 月度测验系统（quiz）

| 概念 | 定义 | 在哪儿 |
|------|------|--------|
| 测验套 | 一次月度测验的完整数据单元（quiz_id = Q + YYYYMM + 序号） | `backend/data/quiz.db` → `quizzes` 表 |
| 要点 | 从月度通知中提取的可出题知识点 | `keypoints` 表 + `quiz_extract.py` |
| 题目 | 根据要点自动生成的 4 选 1 选择题 | `questions` 表 + `quiz_generator.py` |
| 下发 | 管理员选择目标用户并发布测验（action = publish/append/remove） | `quiz_admin.py` → `/quiz/publish` |
| 完成率 | 已完成人数 / 总目标人数 | `quiz-stats.html` + `/quiz/stats` |
| `_WRITE_LOCK` | 写串行化锁（SQLite 单写者，避免并发写 busy） | `quiz_db.py` 全局锁 |
| `require_quiz_admin` | 测验管理（系统管理员或省级/市级业务管理员）；`require_quiz_stats` 完成率只读（区县可看本县） | `infra/auth.py` |
| `QUIZ_MOCK_LLM` | 环境变量：=1 时跳过真实 LLM 调用（用于自动化测试） | `quiz_admin.py` → `_get_llm_chat()` |
| 测验 LLM 独立配置 | 测验模块独立于对话路由（默认 qwen-flash）；切换仅系统管理员、切换前探测、留痕 updated_by；业务管理员零感知 | `backend/data/quiz_llm_config.json` / `services/quiz_llm.py` / `POST /api/admin/quiz/llm-config` |
