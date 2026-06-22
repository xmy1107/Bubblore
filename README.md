# WeChat Relationship AI

一个本地优先的微信关系洞察仪表盘。它把经双方同意使用的 WeFlow 聊天导出、语音转写和少量媒体占位信息处理成可浏览的关系分析工作区，支持总览、趋势、低频事件、性格特质图、搜索/RAG、PK 模式和聊天式 Agent。

项目默认面向个人电脑或可信局域网运行。原始聊天、脱敏映射、API key、本地模型、Agent 运行记录和生成图片都应保留在本机，并被 `.gitignore` 排除。

## 功能

- 对象化工作区：每段关系一个对象，互相隔离数据、配置、分析结果和 Agent 记录。
- 数据流水线：预处理、会话切分、脱敏、fast 分析、lowfreq 深挖、summary 聚合、RAG 索引。
- 关系分支：支持 `romantic` 和 `friends` 两套语义。
- 仪表盘：总览、搜索、性格特质图、PK、Agent、配置页。
- RAG/Agent：支持查询历史证据、生成图表、复盘事件、模拟沟通和生成关系视觉图。
- 图片生成：文本模型和图片模型分离配置，图片失败会返回可读错误，不直接打断 Agent。
- 隐私授权：默认只把脱敏证据发给文本模型；配置页可显式授权 Agent 在 RAG 命中时读取当前对象的未脱敏文本上下文。

## 隐私边界

默认云端文本分析只使用：

```text
data/objects/<object-id>/derived/sessions_redacted.json
data/objects/<object-id>/derived/analysis/*
data/objects/<object-id>/derived/rag/*
```

这些内容不应进入云端：

```text
data/objects/<object-id>/source/data.json
data/objects/<object-id>/source/voice_transcriptions.jsonl
data/objects/<object-id>/derived/messages.jsonl
data/objects/<object-id>/derived/sessions.json
data/objects/<object-id>/private/redaction_map.json
data/objects/<object-id>/private/redaction_lexicon.json
.env
config/agent/
models/
tmp/
```

例外：配置页的“允许大模型读取本地文本原文”开关打开后，Agent/RAG 命中证据时会把当前对象 `derived/sessions.json` 中对应的文本上下文发送给文本模型。这个开关默认关闭，只适合你确认模型 provider 和网络环境可信时使用。

本项目不是医疗、法律或心理诊断工具。输出只能作为个人复盘和沟通辅助。

## 环境

- Python `>=3.12`
- `uv`
- Node.js 和 npm

安装依赖：

```bash
uv sync
npm install
```

如果没有 `uv`：

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv python install 3.12
uv sync
```

## 配置模型

复制环境变量示例：

```bash
cp .env.example .env
```

至少配置一个文本模型：

```text
TEXT_LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=
DEEPSEEK_MODEL=deepseek-v4-pro
DEEPSEEK_THINKING=disabled
```

图片生成是独立能力，需要图片 provider：

```text
IMAGE_LLM_PROVIDER=apimart
APIMART_API_KEY=
APIMART_IMAGE_MODEL=gpt-image-2-official
```

也可以使用 OpenAI-compatible relay：

```text
TEXT_LLM_PROVIDER=autocode
AUTOCODE_TEXT_API_KEY=
AUTOCODE_BASE_URL=
AUTOCODE_TEXT_MODEL=gpt-5.5

IMAGE_LLM_PROVIDER=autocode
AUTOCODE_IMAGE_API_KEY=
AUTOCODE_IMAGE_MODEL=gpt-image-2
```

常用对象配置：

```text
WECHAT_AI_OBJECT_ROOT=data/objects
WECHAT_AI_ACTIVE_OBJECT_ID=
WECHAT_AI_EMBEDDING_MODEL=hashing
```

`WECHAT_AI_EMBEDDING_MODEL=hashing` 不需要下载模型，适合先跑通。要提升向量检索效果，再把本地 embedding 模型放入 `models/` 并改成对应路径。

## 启动

```bash
uv run uvicorn wechat_relationship_ai.api:app --reload --host 127.0.0.1 --port 8000
```

打开：

```text
http://127.0.0.1:8000/
```

需要局域网访问时：

```bash
uv run uvicorn wechat_relationship_ai.api:app --host 0.0.0.0 --port 8000
```

默认首页来自 `web/legacy/`。`web/src/` 是 Vite/TypeScript 重构入口，仅通过 `/refactor` 显式访问，构建命令是：

```bash
npm run frontend:build
```

## 创建对象

推荐从配置页创建对象：

1. 打开 `配置` 页面。
2. 点击 `配置对象` / `创建对象`。
3. 选择关系类型：情侣或朋友。
4. 上传 WeFlow 导出的聊天 JSON。
5. 可选上传语音转写 JSONL。
6. 填写脱敏信息表。

创建后会写入：

```text
data/objects/<object-id>/source/data.json
data/objects/<object-id>/source/voice_transcriptions.jsonl
data/objects/<object-id>/private/redaction_lexicon.json
data/objects/<object-id>/derived/
```

新对象会自动设为当前对象。切换对象也在配置页完成。

### 输入格式

聊天 JSON 需要是 WeFlow 导出的完整 JSON，顶层包含 `messages` 数组。每条消息至少需要：

```json
{
  "localId": 123456,
  "formattedTime": "2024-01-02 13:45:00",
  "isSend": 1,
  "type": "文本消息",
  "localType": 1,
  "content": "消息内容"
}
```

语音转写 JSONL 可选，一行一条：

```json
{"filename":"voice_xxx_123456_0_0.amr","text":"这条语音转成的文字"}
```

`filename` 里需要包含能匹配 `localId` 的数字。没有转写文件也能继续导入，只是语音消息没有转写文本。

脱敏词表示例见 [examples/redaction_lexicon.example.json](examples/redaction_lexicon.example.json)。

## 构建数据

配置页对象构建面板提供 12 个步骤，可单步执行，也可点击全部执行。

命令行一键构建：

```bash
bash scripts/pipeline/build_mvp.sh --object-id <object-id> --relationship-type romantic
bash scripts/pipeline/build_mvp.sh --object-id <object-id> --relationship-type friends
```

常用选项：

```bash
# 重新生成分析和索引
bash scripts/pipeline/build_mvp.sh --object-id <object-id> --fresh

# 只跑本地预处理和脱敏，不调用云 API
bash scripts/pipeline/build_mvp.sh --object-id <object-id> --skip-llm

# 跑完后启动服务
bash scripts/pipeline/build_mvp.sh --object-id <object-id> --serve
```

流水线顺序：

```text
relationship_profile
preprocess
redact
analyze_fast
audit_fast
select_lowfreq_candidates
analyze_lowfreq
audit_lowfreq
build_summary
merge_lowfreq_events
build_search_index
build_vector_index
```

## 生成目录

核心生成物在当前对象目录：

```text
data/objects/<object-id>/derived/relationship_profile.json
data/objects/<object-id>/derived/messages.jsonl
data/objects/<object-id>/derived/sessions.json
data/objects/<object-id>/derived/messages_redacted.jsonl
data/objects/<object-id>/derived/sessions_redacted.json
data/objects/<object-id>/derived/analysis/analysis_summary.json
data/objects/<object-id>/derived/analysis/merged_lowfreq_events.json
data/objects/<object-id>/derived/rag/search_index.json
data/objects/<object-id>/derived/rag/vector_index.jsonl
data/objects/<object-id>/derived/pk_sessions/
data/objects/<object-id>/derived/agent_runs/
data/objects/<object-id>/derived/agent_artifacts/
data/objects/<object-id>/derived/generated_images/
```

`source/`、`private/`、`derived/sessions.json` 和生成图片默认都只留在本地。

## 页面

- 总览：核心指标、趋势、事件和 session 回看。
- 性格特质：双方特质、重要事件和关联证据。
- 搜索：关键词和向量 RAG 查询。
- PK：围绕争议主题连续补充观点，保存历史记录。
- Agent：聊天式工具入口，可调用 RAG、图表、PK、图片生成和工作区 artifact。
- 配置：对象创建、模型/API key、隐私授权、历史加载。

## API

常用端点：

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

更完整的数据流、隐私边界和模块图见 [docs/architecture-diagrams](docs/architecture-diagrams/README.md)。

## 开发

```bash
# Python tests
uv run python -m pytest -q

# Frontend checks
node --check web/legacy/app.js
npm run frontend:typecheck
npm run frontend:test
```

公开仓库前建议检查：

```bash
git status --short
git ls-files | rg '(^data/|^config/agent/|^\\.env$|^models/|^tmp/|node_modules|web/dist)'
git grep -n -I -E 'sk-[A-Za-z0-9_-]{12,}|API_KEY=.*[A-Za-z0-9]' -- ':!.env.example'
```

## 说明

- 默认运行方式是本地或可信局域网，不建议直接暴露到公网。
- `.env`、`data/`、`config/agent/`、`models/`、`tmp/` 都被忽略。
- 公开部署前请补充自己的许可证文件。
- 维护者和 AI 协作者说明见 [AGENTS.md](AGENTS.md)。
