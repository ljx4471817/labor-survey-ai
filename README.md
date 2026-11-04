# 劳动力调查 AI 助手

为辅助调查员提供基于 RAG 的即时填报指导，载体是 H5 单页应用 + FastAPI 后端，通过 Cloudflare Tunnel 暴露公网。

> 2026-06-21 反转：原计划"微信小程序"已改为 H5。详见 `docs/adr/0001-前端选型.md`。
>
> 2026-06-21 补充：语音识别（讯飞 ASR）已停用，依赖现代手机输入法自带语音转写。后端代码完整保留，未来可恢复（步骤见 `.env.example`）。

## 当前状态

**迭代 3 进行中 · 内测服务可用**

- ✅ 后端：FastAPI + chat / conversations / hot-questions / feedback / auth / admin / quiz / whitelist / knowledge-admin 分域 API（voice 2026-06-21 已停用）
- ✅ 前端：H5 多页面（对话 / 登录 / 答题 / 测验管理 / 完成率 / 统一后台 / 白名单管理 / 知识包管理），支持服务端会话历史、开始新对话与近一月热点问题
- ✅ 知识库：Vector + BM25 hybrid 双轨检索，578 条（432 QA + 146 制度 chunk）；制度底本已切换 2027 版，`rebuild_all.py` 自动选择最新年度制度（同年份优先 `定稿`，其次 `修订转换`）
- ✅ 鉴权：手机号白名单 + HMAC token（`whitelist.db` 实时唯一事实源）；双维度权限 admin_level × sys_role + 写操作审计
- ✅ 后台：统一数据看板 dashboard（KB 复核队列 / 使用监测 + 7/30 日使用频率趋势）+ 区域 5 级下钻；顶部导航进入白名单管理、月度测验系统（出题 / 下发 / 完成率）与知识包管理
- ✅ 多知识包：全国基础包 + 省级覆盖包、独立 release 索引、`rule_key` 覆盖与省份绑定已完成；生产检索默认仍走旧 flat 链路（`LSX_KB_PACK_ENABLED=0`）
- ✅ 内网穿透：Cloudflare Tunnel quick 模式
- ✅ 数据库：SQLite / PostgreSQL 双后端（`LSX_DB_*` 环境变量一条配置切换，可随时切回；切换与迁移见 `docs/pg-migration.md`）
- ✅ 质量门禁：单元测试 + 114 项 RAG 全量评测
- ⏳ 迭代 3 材料已就绪，待领导决策后启动（域名备案 15-20 工作日）

## 快速开始

```bash
# 1. 安装后端依赖
cd backend
pip install -r requirements.txt
cd ..

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env 填入 DEEPSEEK_API_KEY、DASHSCOPE_API_KEY（XUNFEI_* 2026-06-21 起停用），并设置 LSX_SYSTEM_ADMIN_PHONE（系统管理员手机号）

# 3. 构建知识库（首次必跑；QA + 制度原文双轨）
python scripts/rebuild_all.py

# 4. 启动后端 + 内网穿透（一键）
scripts\start_tunnel.bat
# 把输出的 https://xxx.trycloudflare.com 链接发给同事即可
```

仅开发后端（不需要公网访问）：

```bash
cd backend
uvicorn app.main:app --reload --port 8001
# 访问 http://localhost:8001/
```

## 项目结构

```
labor-survey-ai/
├── docs/                       # 文档（方案、审核、架构、ADR、PRD、运维手册）
├── knowledge-base/             # 知识库（原始素材 + QA + packs + shared + 构建脚本）
├── backend/
│   ├── app/                    # FastAPI 应用代码
│   │   ├── api/                # chat / conversations / hot-questions / feedback / admin / kb-admin 子路由
│   │   ├── core/               # config
│   │   ├── models/schemas/     # 按领域拆分的 Pydantic schemas
│   │   └── rag/                # bm25 / llm / prompts / retriever
│   ├── data/                   # chroma / bm25 / kb_releases / SQLite 运行库（不入仓）
│   ├── static/                 # H5 前端（单页应用）
│   └── tests/                  # 单元测试
├── scripts/
│   ├── build_kb.py             # 向量库构建
│   ├── build_bm25.py           # BM25 索引构建
│   ├── split_knowledge_packs.py # 全国 / 省级知识包拆分
│   ├── build_release_index.py   # 独立 release 索引构建
│   ├── start_tunnel.bat        # 一键启动后端 + Cloudflare Tunnel
│   └── ...                     # 评估 / 验证 / 修补脚本
└── reports/                    # 评估报告
```

> `miniprogram/` 目录保留为空骨架（决策反转前已建），后续如确认不再用 H5 改回小程序，可重新启用。

## 技术栈

| 组件 | 选型 |
|------|------|
| 前端 | H5 单页应用（原生 HTML/CSS/JS） |
| 后端 | Python FastAPI |
| 向量库 | Chroma |
| 全文检索 | BM25（rank_bm25） |
| LLM | 三级路由：MiniMax M2.7-highspeed（主）→ qwen-flash（额度用尽优先）→ DeepSeek flash（兜底）；测验模块独立配置（默认 qwen-flash） |
| Embedding | DashScope text-embedding-v4 |
| ASR | 讯飞实时语音转写大模型（**2026-06-21 起停用**） |
| 公网暴露 | Cloudflare Tunnel（quick 模式） |

详见 `docs/03-架构设计.md` 和 `docs/adr/`。

## 文档索引

- `docs/01-技术方案.md` — 原始技术方案
- `docs/02-可行性审核.md` — 可行性审核报告
- `docs/03-架构设计.md` — 详细架构、接口、数据流
- `docs/04-知识库规范.md` — QA 录入模板与分类法
- `docs/05-prompt-提取编排.md` — 知识库提取 prompt 设计
- `docs/06-prompt-内容优化.md` — 知识库内容优化 prompt
- `docs/adr/0001-前端选型.md` — H5 替代小程序的决策
- `docs/adr/0002-向量库选型.md` — Chroma 选型
- `docs/adr/0003-embedding-部署方式.md` — Embedding API 选型
- `docs/adr/0004-内网穿透方案.md` — Cloudflare Tunnel 决策
- `docs/adr/0005-手机号白名单门禁.md` — HMAC token + whitelist 鉴权
- `docs/adr/0006-反馈闭环与Dashboard看板.md` — admin API + 看板设计
- `docs/adr/0007-多轮对话上下文.md` — history 字段 + 上下文注入
- `docs/adr/0008-制度对齐机制.md` — indicators 字段 + migration_map.json + regulations-migrate skill
- `docs/adr/0010-embedding-v4.md` — text-embedding-v4 + QA/chunk 共享 collection 重建边界
- `docs/adr/0011-不引入ponytail.md` — 评估后不引入（与分层规则冲突）
- `docs/adr/0012-月度测验系统.md` — 6 表 SQLite + LLM 要点提取 + 选择题生成
- `docs/adr/0013-rag-规则冲突裁决.md` — system prompt 硬规则 + eval 三层冲突裁决
- `docs/adr/0014-llm-主备切换.md` — LLM 三级路由（MiniMax 主用 → qwen-flash 备用 → DeepSeek 兜底）
- `docs/adr/0016-llm-三级路由.md` — 三级优先链 + fail-safe 沿链切换
- `docs/adr/0017-统一管理后台导航与数据看板收敛.md` — 后台导航与看板信息架构
- `docs/adr/0018-反馈复核闭环v2与近一月热点问题.md` — 结构化纠错反馈与热点问题
- `docs/adr/0019-rag-grounding锚点.md` — RAG 回答的知识库锚点
- `docs/adr/0020-服务端会话历史.md` — 永久会话、上下文与最近 10 轮回看
- `docs/adr/0021-标准调查点选择与账号类型表单.md` — 标准调查点唯一数据源与表单治理
- `docs/adr/0022-使用频率趋势与前台新对话入口.md` — 使用频率口径与前台会话入口
- `docs/adr/0023-包工头就业判定身份持续原则.md` — 包工头持续就业口径
- `docs/adr/0024-包工头F10负面场景统一兜底.md` — 负面场景固定兜底
- `docs/adr/0025-数据库双后端SQLite-PostgreSQL.md` — SQLite / PostgreSQL 双后端
- `docs/adr/0026-多知识包与省级口径覆盖.md` — 全国包 + 省级覆盖包
- `docs/adr/0027-知识包按适用范围归类.md` — 内容适用范围与来源出处分离
- `docs/adr/0028-知识包管理职责分离.md` — 运营动作与建包登记分离
- `docs/adr/0029-2027指标编号顺移与索引源选择.md` — 2027 指标编号、模块落位与最新制度源选择
- `docs/adr/0015-权限系统双维度.md` — admin_level × sys_role + 审计表 + 分级网页维护

## 项目级 Codex Skills（`.codex/skills/`，已 git 入仓）

- `kb-update-workflow/` — 5 阶段 KB 入库流程（源文档 → markdown → Q&A 抽取 → 查重 → 审核入库）
- `regulations-migrate/` — 年度《劳动力调查制度》变更 7 步迁移（12 月初触发）
- `kb-optimize/` — KB 检索质量优化
- `kb-cleanup/` — 单 query 检索结果优化
- `whitelist-sync/` — 权限表 xlsx → whitelist.db（**DEPRECATED**，仅初始导入/恢复）
- `pptx-structured-ocr/` — 图片型 PPTX 拆页结构化 + OCR
