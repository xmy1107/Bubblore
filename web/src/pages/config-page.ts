import { getApiClient } from "../core/api-client";
import { BaseComponent } from "../core/base-component";
import { AgentService } from "../services/agent-service";
import { PkService } from "../services/pk-service";
import type { AgentConfigResponse, AgentRunSummary, PkSessionSummary } from "../types/api";
import { escapeHtml, formatDateTime } from "../utils/format";

export class ConfigPage extends BaseComponent {
  private readonly apiClient = getApiClient();
  private readonly agentService = new AgentService();
  private readonly pkService = new PkService();
  private config: AgentConfigResponse | null = null;
  private status = "配置未载入";
  private bootstrapped = false;

  protected render(): void {
    const agentRuns = this.store.select((state) => state.analysis.agentRuns);
    const pkSessions = this.store.select((state) => state.pk.sessions);
    this.root.innerHTML = `
      <style>
        :host { display: block; }
        .layout { display: grid; grid-template-columns: minmax(360px, 1fr) minmax(320px, 0.85fr); gap: 16px; }
        .panel { border: 1px solid #d9e1ee; border-radius: 8px; padding: 16px; background: #fff; min-width: 0; }
        .head { display: flex; justify-content: space-between; gap: 10px; align-items: center; margin-bottom: 12px; }
        .group { display: grid; gap: 10px; margin-bottom: 14px; }
        .row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
        label { display: grid; gap: 6px; color: #5c667a; font-size: 13px; }
        textarea, input, select, button { border: 1px solid #cdd8e8; border-radius: 6px; font: inherit; }
        textarea { width: 100%; min-height: 140px; padding: 10px; line-height: 1.5; resize: vertical; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 13px; }
        textarea.soul { min-height: 280px; }
        input, select, button { min-height: 34px; padding: 0 10px; background: #fff; }
        button { cursor: pointer; transition: border-color 0.15s ease, background 0.15s ease, color 0.15s ease; }
        button:hover { border-color: #2f80ed; color: #2f80ed; background: #f5f9ff; }
        button.primary { border-color: #2f80ed; color: #fff; background: #2f80ed; }
        button.primary:hover { border-color: #236fd0; color: #fff; background: #236fd0; }
        textarea:focus-visible, input:focus-visible, select:focus-visible, button:focus-visible { outline: 2px solid #2f80ed; outline-offset: 2px; }
        .status { color: #5c667a; font-size: 13px; }
        .block { border: 1px solid #e4ebf5; border-radius: 8px; padding: 12px; background: #f9fbff; }
        .models { display: grid; gap: 10px; }
        .model-row { display: grid; grid-template-columns: minmax(96px, 0.7fr) minmax(120px, 1fr) minmax(150px, 1.2fr); gap: 8px; align-items: center; }
        .model-row.wide { grid-template-columns: minmax(96px, 0.7fr) minmax(0, 2.2fr); }
        .history { display: grid; gap: 8px; }
        .history-item { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 8px; align-items: center; }
        .history-title { font-weight: 700; color: #172033; overflow-wrap: anywhere; }
        .history-meta { margin-top: 4px; color: #5c667a; font-size: 12px; }
        .history-actions { display: flex; gap: 6px; }
        .icon-grid { display: grid; grid-template-columns: repeat(8, minmax(34px, 1fr)); gap: 8px; }
        .icon-option { display: grid; place-items: center; min-height: 42px; padding: 4px; border-color: #d9e1ee; background: #fff; }
        .icon-option.is-active { border-color: #2f80ed; background: #eef5ff; box-shadow: 0 0 0 2px rgba(47, 128, 237, 0.12); }
        .icon-option img { width: 30px; height: 30px; object-fit: contain; display: block; }
        @media (max-width: 900px) { .layout, .history-item { grid-template-columns: 1fr; } }
      </style>
      <section class="layout">
        <div class="panel">
          <div class="head">
            <span class="status">${escapeHtml(this.status)}</span>
            <div class="row">
              <button type="button" data-reload>重新载入</button>
              <button class="primary" type="button" data-save>保存配置</button>
            </div>
          </div>
          <div class="group">
            <label>USER.md
              <textarea data-user>${escapeHtml(this.config?.user_md || "")}</textarea>
            </label>
          </div>
          <div class="group">
            <div class="row">
              <label>SOUL 模板
                <select data-template>
                  ${this.renderTemplateOptions()}
                </select>
              </label>
            </div>
            <label>SOUL.md
              <textarea class="soul" data-soul>${escapeHtml(this.config?.soul_md || "")}</textarea>
            </label>
          </div>
        </div>
        <div class="panel">
          <div class="group">
            <strong>模型选择</strong>
            <div class="block models">
              ${this.renderModelRow("统一文本模型", "text", "llm-options", "Agent / 性格 / PK 共用")}
              ${this.renderModelRow("图片生成", "image", "image-options", "gpt-image-2")}
              <div class="model-row wide">
                <label>向量检索</label>
                <input data-model="embedding_model" list="embedding-options" value="${escapeHtml(this.config?.models?.embedding_model || "")}" placeholder="index default" />
              </div>
            </div>
            <datalist id="llm-options">${this.renderModelOptions()}</datalist>
            <datalist id="image-options">${this.renderImageModelOptions()}</datalist>
            <datalist id="embedding-options">${this.renderEmbeddingOptions()}</datalist>
          </div>
          <div class="group">
            <strong>界面图标</strong>
            <div class="block icon-grid">${this.renderIconOptions()}</div>
          </div>
          <div class="group">
            <strong>PK 历史导入</strong>
            <div class="history">${this.renderPkSessions(pkSessions)}</div>
          </div>
          <div class="group">
            <strong>Agent 历史导入</strong>
            <div class="history">${this.renderAgentRuns(agentRuns)}</div>
          </div>
        </div>
      </section>
    `;
  }

  protected attachEventListeners(): void {
    this.root.addEventListener("click", (event) => {
      const target = event.target;
      if (!(target instanceof Element)) return;
      if (target.matches("[data-reload]")) void this.loadAll();
      if (target.matches("[data-save]")) void this.saveConfig();
      const loadPk = target.closest<HTMLButtonElement>("[data-load-pk]");
      if (loadPk) void this.loadPkSession(loadPk.dataset.loadPk || "");
      const deletePk = target.closest<HTMLButtonElement>("[data-delete-pk]");
      if (deletePk) void this.deletePkSession(deletePk.dataset.deletePk || "");
      const loadRun = target.closest<HTMLButtonElement>("[data-load-run]");
      if (loadRun) void this.loadAgentRun(loadRun.dataset.loadRun || "");
      const deleteRun = target.closest<HTMLButtonElement>("[data-delete-run]");
      if (deleteRun) void this.deleteAgentRun(deleteRun.dataset.deleteRun || "");
      const icon = target.closest<HTMLButtonElement>("[data-app-icon]");
      if (icon && this.config) {
        this.config = {
          ...this.config,
          ui: {
            ...(this.config.ui || {}),
            app_icon: icon.dataset.appIcon || this.config.ui?.app_icon || this.defaultIcon()
          }
        };
        this.render();
      }
    });
    this.root.addEventListener("change", (event) => {
      const target = event.target;
      if (target instanceof HTMLSelectElement && target.matches("[data-template]")) {
        const soul = this.root.querySelector<HTMLTextAreaElement>("[data-soul]");
        const template = this.config?.soul_templates?.[target.value];
        if (soul && template) soul.value = template;
      }
    });
    this.root.addEventListener("input", (event) => {
      const target = event.target;
      if (target instanceof HTMLTextAreaElement && target.matches("[data-soul]")) {
        const select = this.root.querySelector<HTMLSelectElement>("[data-template]");
        if (select) select.value = "custom";
      }
    });
  }

  connectedCallback(): void {
    super.connectedCallback();
    if (!this.bootstrapped) {
      this.bootstrapped = true;
      void this.loadAll();
    }
  }

  private async loadAll(): Promise<void> {
    this.status = "载入配置中...";
    this.render();
    this.config = await this.apiClient.get<AgentConfigResponse>("/api/agent/config");
    await Promise.all([this.agentService.loadRuns(50), this.pkService.loadSessions(50)]);
    this.status = "配置已载入";
    this.render();
  }

  private async saveConfig(): Promise<void> {
    const payload = {
      soul_template: this.root.querySelector<HTMLSelectElement>("[data-template]")?.value || "custom",
      soul_md: this.root.querySelector<HTMLTextAreaElement>("[data-soul]")?.value || "",
      user_md: this.root.querySelector<HTMLTextAreaElement>("[data-user]")?.value || "",
      models: {
        text_provider: this.root.querySelector<HTMLSelectElement>("[data-provider='text']")?.value || "auto",
        text_model: this.root.querySelector<HTMLInputElement>("[data-model='text']")?.value || "",
        image_provider: this.root.querySelector<HTMLSelectElement>("[data-provider='image']")?.value || "auto",
        image_model: this.root.querySelector<HTMLInputElement>("[data-model='image']")?.value || "",
        embedding_model: this.root.querySelector<HTMLInputElement>("[data-model='embedding_model']")?.value || ""
      },
      ui: {
        app_icon: this.selectedIcon()
      }
    };
    this.config = await this.apiClient.post<AgentConfigResponse>("/api/agent/config", payload);
    this.status = "配置已保存";
    this.render();
  }

  private async loadPkSession(sessionId: string): Promise<void> {
    if (!sessionId) return;
    await this.pkService.loadSession(sessionId);
    this.store.setPage("pk", "config-page");
  }

  private async deletePkSession(sessionId: string): Promise<void> {
    if (!sessionId || !window.confirm("删除这条 PK 历史记录？")) return;
    await this.pkService.deleteSession(sessionId);
    await this.pkService.loadSessions(50);
    this.render();
  }

  private async loadAgentRun(runId: string): Promise<void> {
    if (!runId) return;
    await this.agentService.loadRun(runId);
    this.store.setPage("agent", "config-page");
  }

  private async deleteAgentRun(runId: string): Promise<void> {
    if (!runId || !window.confirm("删除这条 Agent 历史记录？")) return;
    await this.agentService.deleteRun(runId);
    await this.agentService.loadRuns(50);
    this.render();
  }

  private renderTemplateOptions(): string {
    const selected = this.config?.soul_template || "default";
    const labels: Record<string, string> = {
      default: "默认",
      incendiary: "拱火",
      psychologist: "心理分析师",
      custom: "自定义"
    };
    return ["default", "incendiary", "psychologist", "custom"]
      .map((value) => `<option value="${value}"${selected === value ? " selected" : ""}>${labels[value]}</option>`)
      .join("");
  }

  private renderModelRow(label: string, key: "text" | "image", listId: string, placeholder: string): string {
    const models: Record<string, string | undefined> = this.config?.models || {};
    const provider = models[`${key}_provider`] || (key === "text" ? models.agent_provider : undefined) || "auto";
    const model = models[`${key}_model`] || (key === "text" ? models.agent_model || models.personality_model || models.pk_model : "") || "";
    return `
      <div class="model-row">
        <label>${label}</label>
        <select data-provider="${key}">${this.renderProviderOptions(provider)}</select>
        <input data-model="${key}" list="${listId}" value="${escapeHtml(model)}" placeholder="${escapeHtml(placeholder)}" />
      </div>
    `;
  }

  private renderProviderOptions(selected: string): string {
    const options = this.config?.provider_options?.length
      ? this.config.provider_options
      : [
          { value: "auto", label: "默认服务" },
          { value: "deepseek", label: "DeepSeek" },
          { value: "autocode", label: "Autocode" },
          { value: "audocode", label: "Audocode" }
        ];
    return options.map((option) => `<option value="${escapeHtml(option.value)}"${selected === option.value ? " selected" : ""}>${escapeHtml(option.label)}</option>`).join("");
  }

  private renderModelOptions(): string {
    const options = this.config?.llm_model_options?.length ? this.config.llm_model_options : ["deepseek-v4-pro", "gpt-5.5"];
    return options.map((value) => `<option value="${escapeHtml(value)}"></option>`).join("");
  }

  private renderImageModelOptions(): string {
    const options = this.config?.image_model_options?.length ? this.config.image_model_options : ["gpt-image-2", "gpt-image-1.5", "gpt-image-1", "dall-e-3"];
    return options.map((value) => `<option value="${escapeHtml(value)}"></option>`).join("");
  }

  private renderEmbeddingOptions(): string {
    const options = this.config?.embedding_model_options?.length
      ? this.config.embedding_model_options.filter(Boolean)
      : ["hashing", "models/bge-small-zh-v1.5", "BAAI/bge-small-zh-v1.5"];
    return options.map((value) => `<option value="${escapeHtml(value)}"></option>`).join("");
  }

  private renderIconOptions(): string {
    const selected = this.selectedIcon();
    const options = this.config?.ui?.app_icon_options?.length
      ? this.config.ui.app_icon_options
      : Array.from({ length: 16 }, (_, index) => `/static/legacy/assets/icons/bubbles/bubble-${String(index + 1).padStart(2, "0")}.png`);
    return options.map((value, index) => `
      <button class="icon-option${value === selected ? " is-active" : ""}" type="button" data-app-icon="${escapeHtml(value)}" aria-label="泡泡图标 ${index + 1}" aria-pressed="${value === selected ? "true" : "false"}">
        <img src="${escapeHtml(value)}" alt="" loading="lazy" />
      </button>
    `).join("");
  }

  private selectedIcon(): string {
    return this.config?.ui?.app_icon || this.defaultIcon();
  }

  private defaultIcon(): string {
    return this.config?.ui?.app_icon_default || "/static/legacy/assets/icons/bubbles/bubble-01.png";
  }

  private renderPkSessions(sessions: PkSessionSummary[]): string {
    if (!sessions.length) return `<div class="block">暂无 PK 历史记录。</div>`;
    return sessions.slice(0, 10).map((session) => `
      <div class="block history-item">
        <div>
          <div class="history-title">${escapeHtml(session.title || session.session_id)}</div>
          <div class="history-meta">${escapeHtml(formatDateTime(session.updated_at || session.created_at))} · ${session.round_count ?? 0} 轮</div>
        </div>
        <div class="history-actions">
          <button type="button" data-load-pk="${escapeHtml(session.session_id)}">加载</button>
          <button type="button" data-delete-pk="${escapeHtml(session.session_id)}">删除</button>
        </div>
      </div>
    `).join("");
  }

  private renderAgentRuns(runs: AgentRunSummary[]): string {
    if (!runs.length) return `<div class="block">暂无 Agent 历史记录。</div>`;
    return runs.slice(0, 10).map((run) => `
      <div class="block history-item">
        <div>
          <div class="history-title">${escapeHtml(run.task || run.run_id)}</div>
          <div class="history-meta">${escapeHtml(formatDateTime(run.created_at))} · ${escapeHtml(run.source || "--")}</div>
        </div>
        <div class="history-actions">
          <button type="button" data-load-run="${escapeHtml(run.run_id)}">加载</button>
          <button type="button" data-delete-run="${escapeHtml(run.run_id)}">删除</button>
        </div>
      </div>
    `).join("");
  }
}

customElements.define("config-page", ConfigPage);
