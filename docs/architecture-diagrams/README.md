# Architecture Diagrams

这组 SVG 用来解释对象化后的用户流程、数据边界、模型调用和开发分层。普通用户优先看 01、03、10；排查对象和流水线问题优先看 02、04、09；开发者优先看 05、06、07、08。

SVG 由 `generate_task_svgs.py` 统一生成；需要调整布局或文案时先改脚本，再重新生成，避免手工修改单张图后失去一致性。

| 图 | 用途 |
| --- | --- |
| [01-user-flow.svg](01-user-flow.svg) | 从创建/导入对象到运行流水线，再到总览、搜索、PK、Agent 和图片生成。 |
| [02-data-lifecycle.svg](02-data-lifecycle.svg) | `data/objects/<对象ID>/source` 到 `derived`、脱敏、分析、summary、索引、API/前端的完整生命周期。 |
| [03-privacy-boundary.svg](03-privacy-boundary.svg) | 原始数据、本地 private 文件、脱敏云分析边界、文本 Provider、图片 Provider 的职责边界。 |
| [04-object-workspace.svg](04-object-workspace.svg) | `source/`、`private/`、`derived/`、`current_object.json` 和 `WECHAT_AI_ACTIVE_OBJECT_ID` 如何共同决定当前对象。 |
| [05-agent-routing.svg](05-agent-routing.svg) | Agent 根据用户问题路由到趋势、统计、RAG、PK、图片生成或文本推理。 |
| [06-model-providers.svg](06-model-providers.svg) | 文本模型和图片模型是两套 Provider/Key/模型配置，文本可用不等于图片可用。 |
| [07-frontend-api-map.svg](07-frontend-api-map.svg) | `web/legacy` 各页面与 FastAPI 端点的映射。 |
| [08-code-layers.svg](08-code-layers.svg) | 请求从前端、路由、services、stores 到对象数据和领域模块的分层。 |
| [09-pipeline-state-machine.svg](09-pipeline-state-machine.svg) | 对象构建的 12 个步骤、依赖顺序和失败后重跑路径。 |
| [10-deployment-runtime.svg](10-deployment-runtime.svg) | 本机/局域网访问、`.env`、API Key、本地对象数据和外部 Provider 的运行关系。 |
