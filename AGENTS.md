# Repository Instructions

本文件面向维护者和 AI 协作者。README 面向使用者；实现细节、边界、模块映射和协作规则保留在这里。

## 操作规则

- 每次新功能或有意义的更改后，提交并推送更改。
- 提交信息使用中文描述；允许英文约定前缀，例如 `feat:`、`fix:`、`docs:`。
- 未经用户明确批准，不得访问 `data/` 目录下的文件。
- 经批准后，默认允许的数据读取仅限于必要文件和必要范围。除非任务明确需要，不读取原始 `source/data.json` 全量、媒体文件、`private/redaction_map.json` 或私有词表。
- 测试和排查优先使用 `examples/`、临时目录或合成数据。
- 所有代码、提示词、工具说明、测试、计划和文档改动都必须围绕通用能力设计，不围绕用户临时举例、真实姓名、具体日期、具体话术或单次需求硬编码。
- 可以使用用户例子理解需求和验证行为；除非用户明确要求保留，不把例子写入产品代码、默认 prompt、系统规则、工具描述或测试夹具。

## 前端边界

- 当前正式前端是 `web/legacy/` 的暗色无构建仪表盘。虽然目录名是 legacy，但它是日常主界面。
- 不要因为目录名把 `web/legacy/` 当成可废弃旧页面。
- `web/src/` 是 Vite/TypeScript 重构入口，只在用户明确点名 `/refactor`、Vite、新 TS 前端或 `web/src` 时修改。
- 默认路由命名：`query` 页面 UI 叫“搜索”，`map` 页面 UI 叫“性格特质”。保留内部 `data-page="query"` 和 `data-page="map"`。
- 配置、搜索、PK、Agent 页面不能超过一个视口高度，溢出内容放内部滚动容器。
- 只有总览和性格特质页面允许超过一个视口并向下滚动。
- 配置页必须单屏展示；`USER.md` 和 `SOUL.md` 编辑区在可用编辑高度内各占一半。
- 侧栏展开态图标和文字水平间隔固定为 6px；收起态只显示图标。

## 产品形态

这是一个本地优先、对象化的微信关系分析仪表盘，用于分析经双方同意使用的数据。当前主流程：

```text
data/objects/<object-id>/source/data.json
  + data/objects/<object-id>/source/voice_transcriptions.jsonl
  -> relationship_profile romantic/friends
  -> messages/sessions
  -> messages_redacted/sessions_redacted
  -> fast analysis
  -> lowfreq candidate selection and analysis
  -> analysis_summary + merged_lowfreq_events
  -> search_index + vector_index
  -> FastAPI + web/legacy
```

云端文本分析默认只使用脱敏 session 和脱敏派生证据。Agent 原文授权是显式开关，不是默认行为。

## 对象工作区

```text
data/objects/
  current_object.json
  <object-id>/
    object.json
    pipeline_status.json
    source/
      data.json
      voice_transcriptions.jsonl
    private/
      redaction_lexicon.json
      redaction_map.json
    derived/
      relationship_profile.json
      messages.jsonl
      sessions.json
      messages_redacted.jsonl
      sessions_redacted.json
      analysis/
      rag/
      pk_sessions/
      agent_runs/
      agent_artifacts/
      generated_images/
      llm_raw_*/
```

当前对象选择顺序：

1. `.env` / 环境变量里的 `WECHAT_AI_ACTIVE_OBJECT_ID`。
2. `data/objects/current_object.json`。
3. 没有当前对象时，API 状态页应明确提示缺少对象或派生产物。

除调试外，不要写死 `WECHAT_AI_SUMMARY_PATH`、`WECHAT_AI_VECTOR_INDEX_PATH`、`WECHAT_AI_SESSIONS_PATH` 等平铺路径；这些覆盖项会绕过当前对象。

## 流水线

按钮化构建和 `scripts/pipeline/build_mvp.sh` 应保持同一顺序：

1. `relationship_profile`
2. `preprocess`
3. `redact`
4. `analyze_fast`
5. `audit_fast`
6. `select_lowfreq_candidates`
7. `analyze_lowfreq`
8. `audit_lowfreq`
9. `build_summary`
10. `merge_lowfreq_events`
11. `build_search_index`
12. `build_vector_index`

常用命令：

```bash
bash scripts/pipeline/build_mvp.sh --object-id <object-id> --relationship-type romantic
bash scripts/pipeline/build_mvp.sh --object-id <object-id> --relationship-type friends
bash scripts/pipeline/build_mvp.sh --object-id <object-id> --fresh
bash scripts/pipeline/build_mvp.sh --object-id <object-id> --skip-llm
```

## 关系分支

- `romantic` 保留情侣关系语义，但默认标签保持通用，不写真实姓名。
- `friends` 使用朋友关系语义，使 `sweetness_score` 表示友情温度/亲密度，而不是浪漫甜度。
- 关系分支必须在云分析之前写入当前对象的 `derived/relationship_profile.json`。
- `WECHAT_AI_RELATIONSHIP_PROFILE_PATH` 只作为调试覆盖项；常规运行随当前对象解析。

## 隐私边界

- 默认只允许脱敏后的 session、summary、RAG 证据进入文本模型。
- 原始 `source/data.json`、媒体原件、未脱敏 `messages/sessions`、`private/redaction_map.json`、私有词表和 `.env` 不进入云端。
- Agent 配置页的“允许大模型读取本地文本原文”打开后，RAG 命中可从当前对象 `derived/sessions.json` 补充 `raw_text_context` 给文本模型。这个能力必须保留显式授权和 `safety.raw_data_access` 标记。
- 图片生成是独立能力。漫画、插画、海报、头像、表情包等请求走 image provider，不要误判成折线图或柱状图。
- 文本模型可用不代表图片模型可用。图片 Provider/API Key/模型名/余额/下载失败时必须返回可读边界和检查项，不能让 `/api/agent/chat` 直接冒泡 500。
- API key 只能从 `.env`、环境变量或配置页写入的本地 `config/agent/` 读取。

## API 和前端

本地启动：

```bash
uv run uvicorn wechat_relationship_ai.api:app --reload --host 127.0.0.1 --port 8000
```

局域网启动：

```bash
uv run uvicorn wechat_relationship_ai.api:app --host 0.0.0.0 --port 8000
```

默认前端路径：

- `/` 和 `/legacy`：`web/legacy/`
- `/refactor`：`web/dist/index.html`，需要 `npm run frontend:build`

重要端点：

```text
GET  /health
GET  /api/system/status
GET  /api/objects
POST /api/objects
POST /api/objects/{object_id}/activate
POST /api/objects/{object_id}/pipeline/run-all
GET  /api/summary
GET  /api/sessions
GET  /api/search
GET  /api/vector-rag/query
POST /api/pk/start
POST /api/pk/round
POST /api/agent/chat
POST /api/agent/chat-events
GET  /api/agent/runs
GET  /api/agent/images/{filename}
```

## 模块映射

- `domain/`: schema 和关系分支元数据。
- `ingestion/`: WeFlow 读取、语音转写加载、会话切分。
- `privacy/`: 脱敏、候选词扫描、本地显示映射。
- `analysis/`: prompt、fast/lowfreq 分析、候选筛选、summary 聚合、低频事件合并。
- `audit/`: fast/lowfreq/media 审计命令，不打印原始聊天。
- `rag/`: 关键词索引、向量索引、检索。
- `pk/`: PK 会话、云评估、本地启发式 fallback。
- `agent/`: Agent runtime、tool registry、工具插件、配置文件。
- `services/`: 业务编排，包括对象工作区、Agent、PK、RAG、媒体、图片生成。
- `stores/`: 文件读写和缓存边界。
- `api_routes/`: FastAPI 路由。
- `webapi/`: app/dependency 组装；`api.py` 保留 `wechat_relationship_ai.api:app` 兼容入口。
- `web/legacy/`: 正式前端。
- `web/src/`: `/refactor` Vite/TypeScript 重构入口。
- `scripts/pipeline/build_mvp.sh`: 一键流水线包装器。
- `docs/architecture-diagrams/`: 对象化架构 SVG。

## 遗留和原型文件

- `scripts/media/voice_transcriber.py`: Faster-Whisper 批量转写器。
- `scripts/media/image_transcriber.py`: 图片描述原型。
- `scripts/pipeline/main_pipeline.py`: 旧 RAG/checkpoint 原型，不是当前主路径。
- `scripts/rag/build_rag.py` 和 `scripts/rag/query_rag.py`: 旧 Chroma/BGE 原型。
- `prompts/relationship_analysis_v0.txt`: 较旧完整输出 prompt 参考。

## 验证

常规检查：

```bash
uv run python -m pytest -q
node --check web/legacy/app.js
npm run frontend:typecheck
npm run frontend:test
git diff --check
```

公开前检查：

```bash
git status --short
git ls-files | rg '(^data/|^config/agent/|^\.env$|^models/|^tmp/|node_modules|web/dist)'
git grep -n -I -E 'sk-[A-Za-z0-9_-]{12,}|API_KEY=.*[A-Za-z0-9]' -- ':!.env.example'
```

## TODO

- 引入派生批次 manifest 或稳定会话指纹，防止局部重建后旧 summary/RAG 指向错位。
- 让 `--resume`、summary 聚合、索引构建校验输入指纹。
- 补充公开许可证和更完整的 mock 数据。
- 保持 README 面向运行用户；工程细节留在本文件或 `PLAN.md`。
