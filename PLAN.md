# Public Roadmap and TODO

本计划面向公开仓库维护，不记录任何真实数据规模、真实对象名或本地私密路径。当前产品主线是对象化工作区、脱敏后云分析、FastAPI、本地/局域网 `web/legacy` 仪表盘、PK、Agent、RAG 和图片生成工具。

## 当前已具备

- 对象工作区：`data/objects/<对象ID>/{source,private,derived}`。
- 配置页创建对象、切换对象和按钮化运行 12 步流水线。
- 关系分支：`romantic` / `friends`。
- 预处理、5 小时 session 切分、语音转写按 `localId` 匹配。
- 词表和规则脱敏，云分析边界在 `sessions_redacted.json`。
- fast 高频分析、lowfreq 候选筛选和低频深挖。
- summary 聚合、低频事件合并、关键词索引、hashing/BGE 向量索引。
- FastAPI 端点、`web/legacy` 主前端、`/refactor` Vite 入口。
- 搜索/RAG、PK、Agent 工具路由、漫画/图片生成工具。
- 10 张对象化架构图：`docs/architecture-diagrams/`。

## 发布前检查

- README 只保留快速运行、对象创建、流水线、页面入口和隐私边界。
- AGENTS.md 只保留维护规则、对象化架构、模块映射和 TODO，不写真实对象名或数据规模。
- `.env.example` 不写平铺 `data/derived` 覆盖路径；默认让 API 跟随当前对象。
- `docs/draft/` 保持 Git 忽略，只提交可公开文档和 SVG。
- `data/`、`models/`、`config/agent/`、`.env`、生成图片和 run 产物保持忽略。
- 发布前需要用户选择许可证；不要擅自添加 LICENSE。

## 优先 TODO

1. 派生产物一致性治理

   给 `sessions_redacted.json`、analysis、summary、search index、vector index 引入同一批次 manifest 或稳定 session 指纹。`--resume`、summary 聚合和索引构建必须校验输入指纹，避免局部重建后旧结果指向错 session。

2. 对象流水线恢复能力

   继续增强 `pipeline_status.json`，区分 `pending`、`queued`、`running`、`completed`、`failed` 和手动重跑；失败时保留命令、耗时、尾部日志和明确下一步。

3. Agent 图片生成可靠性

   确保漫画、插画、海报、头像、表情包请求稳定走图片工具。图片 Provider 缺 key、模型名错误、余额不足、轮询超时或下载失败时返回结构化错误，不让 `/api/agent/chat` 冒泡 500。

4. Mock 数据与公开测试夹具

   增加不含真实聊天的合成 WeFlow JSON、语音转写 JSONL 和预期派生产物小样，便于 CI 覆盖导入、脱敏、summary、RAG、PK 和 Agent 基础路径。

5. 前端对象体验

   配置页保持单屏，补足对象构建失败态、缺文件提示、当前对象来源提示和状态面板跳转。默认页面名继续使用“搜索”“性格特质”。

6. Provider 配置体验

   配置页清楚区分 `text_provider`、`image_provider`、`embedding_model`。文本模型可用不代表图片模型可用，状态页应单独显示。

7. 安全与部署说明

   补充局域网使用边界、API Key 管理、反向代理/CORS 注意事项和“不要暴露公网”的说明。

8. 文档维护

   README 面向普通用户；AGENTS.md 面向维护者；`docs/architecture-diagrams/` 面向解释和排障；草稿继续放本地 `docs/draft/`。

## 暂不做

- 不把原始聊天、原始媒体、脱敏映射或私有词表上传云端。
- 不做医疗、心理诊断或高风险决策结论，只做关系互动分析、证据整理和沟通建议。
- 不把 `web/src` 设为默认首页，除非明确启动 `/refactor` 重构。
- 不引入联邦学习、LoRA 聚合或多人云同步，先保证单机/局域网私密产品稳定。
