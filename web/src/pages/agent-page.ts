import { BaseComponent } from "../core/base-component";
import { AgentService } from "../services/agent-service";
import type { AgentChart, AgentRuntimeEvent } from "../types/api";
import { EventType } from "../types/events";
import { escapeHtml } from "../utils/format";

export class AgentPage extends BaseComponent {
  private readonly agentService = new AgentService();

  protected render(): void {
    const analysis = this.store.select((state) => state.analysis);
    this.root.innerHTML = `
      <style>
        :host { display: block; }
        .layout { display: grid; grid-template-columns: minmax(320px, 0.8fr) minmax(0, 1.2fr); gap: 16px; }
        .panel { border: 1px solid #d9e1ee; border-radius: 8px; padding: 16px; background: #fff; min-width: 0; }
        .messages { display: grid; gap: 10px; max-height: 58vh; overflow: auto; margin-bottom: 12px; }
        .message { border-radius: 8px; padding: 10px 12px; line-height: 1.5; white-space: pre-wrap; overflow-wrap: anywhere; }
        .assistant { background: #f5f7fb; color: #172033; }
        .user { background: #2f80ed; color: #fff; margin-left: 32px; }
        .input { display: grid; grid-template-columns: 1fr auto auto; gap: 8px; }
        textarea { min-height: 72px; resize: vertical; border: 1px solid #cdd8e8; border-radius: 6px; padding: 10px; font: inherit; line-height: 1.5; }
        textarea:focus-visible, button:focus-visible { outline: 2px solid #2f80ed; outline-offset: 2px; }
        button { min-height: 38px; border: 1px solid #2f80ed; border-radius: 6px; padding: 0 12px; background: #2f80ed; color: #fff; font: inherit; cursor: pointer; white-space: nowrap; transition: border-color 0.15s ease, background 0.15s ease, color 0.15s ease; }
        button:hover { background: #236fd0; border-color: #236fd0; }
        button.secondary { border-color: #cdd8e8; color: #172033; background: #fff; }
        button.secondary:hover { border-color: #2f80ed; color: #2f80ed; background: #f5f9ff; }
        h2, h3 { margin: 0 0 10px; letter-spacing: 0; }
        .workspace { display: grid; gap: 12px; }
        .block { border: 1px solid #e4ebf5; border-radius: 8px; padding: 12px; background: #fff; }
        .events { display: grid; gap: 8px; }
        .event-row { display: grid; grid-template-columns: 112px minmax(0, 1fr); gap: 8px; align-items: start; }
        .event-type { color: #31425f; font-weight: 600; overflow-wrap: anywhere; }
        .event-content { color: #5c667a; overflow-wrap: anywhere; }
        .muted { color: #5c667a; }
        .followups { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
        .followups button { min-height: 30px; color: #2f80ed; background: #f5f9ff; }
        .error { color: #9f2d20; background: #fff6f4; }
        @media (max-width: 900px) { .layout, .input, .event-row { grid-template-columns: 1fr; } .user { margin-left: 0; } }
        @media (max-width: 520px) { .panel { padding: 12px; } .messages { max-height: 44vh; } .input button { width: 100%; } }
      </style>
      <section class="layout">
        <div class="panel">
          <div class="messages">
            ${this.renderMessages()}
            ${analysis.agentLoading ? `<div class="message assistant">Agent 正在生成回答...</div>` : ""}
          </div>
          ${analysis.agentError ? `<div class="block error">${escapeHtml(analysis.agentError)}</div>` : ""}
          <div class="input">
            <textarea data-input placeholder="例如：最近冷淡是怎么开始的？有哪些修复迹象？"></textarea>
            <button type="button" data-send>${analysis.agentLoading ? "处理中" : "发送"}</button>
            <button class="secondary" type="button" data-new>新对话</button>
          </div>
        </div>
        <div class="panel">
          ${this.renderWorkspace()}
        </div>
      </section>
    `;
  }

  protected attachEventListeners(): void {
    this.subscribe(EventType.StateChanged, () => this.render());
    this.root.addEventListener("click", (event) => {
      const target = event.target;
      if (!(target instanceof Element)) return;
      if (target.matches("[data-send]")) {
        void this.send();
      }
      if (target.matches("[data-new]")) {
        this.agentService.newChat();
      }
      const followup = target.closest<HTMLButtonElement>("[data-followup]");
      if (followup) {
        void this.agentService.sendMessage(followup.dataset.followup || "");
      }
    });
  }

  private async send(): Promise<void> {
    const input = this.root.querySelector<HTMLTextAreaElement>("[data-input]");
    const value = input?.value ?? "";
    if (input) input.value = "";
    await this.agentService.sendMessage(value);
  }

  private renderMessages(): string {
    const messages = this.store.select((state) => state.analysis.messages);
    if (!messages.length) {
      return `<div class="message assistant">输入你想分析的问题，我会使用脱敏摘要、趋势和 RAG 证据生成回答。人格和用户身份从配置页的 Markdown 注入。</div>`;
    }
    return messages
      .map(
        (message) => `
          <div class="message ${message.role === "user" ? "user" : "assistant"}">
            ${escapeHtml(message.content || "")}
            ${message.role !== "user" && message.followups?.length ? this.renderFollowups(message.followups) : ""}
          </div>
        `
      )
      .join("");
  }

  private renderWorkspace(): string {
    const result = this.store.select((state) => state.analysis.agentResult);
    const events = this.store.select((state) => state.analysis.agentEvents);
    if (!result && !events.length) {
      return `<div class="block muted">Agent 输出的图表、证据和运行信息会显示在这里。</div>`;
    }
    if (!result) {
      return `<div class="workspace">${this.renderRuntimeEvents(events)}</div>`;
    }
    const workspace = Array.isArray(result.workspace_answer) ? result.workspace_answer : [result.workspace_answer].filter(Boolean);
    return `
      <div class="workspace">
        ${workspace.length ? `<div class="block">${workspace.map((item) => `<p>${escapeHtml(item)}</p>`).join("")}</div>` : ""}
        ${this.renderCharts(result.charts || [])}
        <div class="block">
          <h3>证据</h3>
          ${
            result.evidence?.length
              ? result.evidence.slice(0, 5).map((item) => `<p><strong>#${item.session_id ?? "--"} ${escapeHtml(item.chunk_type || "证据")}</strong> ${escapeHtml((item.text || "").slice(0, 180))}</p>`).join("")
              : `<p class="muted">没有返回证据片段。</p>`
          }
        </div>
        ${this.renderRuntimeEvents(events)}
        <div class="block muted">Run: ${escapeHtml(result.run_id || "--")} · Source: ${escapeHtml(result.source || "--")}</div>
      </div>
    `;
  }

  private renderCharts(charts: AgentChart[]): string {
    if (!charts.length) {
      return "";
    }
    return `
      <div class="block">
        <h3>图表</h3>
        ${charts
          .slice(0, 4)
          .map((chart) => {
            const pointCount = Array.isArray(chart.points) ? chart.points.length : Array.isArray(chart.rows) ? chart.rows.length : Array.isArray(chart.series) ? chart.series.length : 0;
            return `<p><strong>${escapeHtml(chart.title || chart.kind || "图表")}</strong> ${pointCount ? `${pointCount} 个数据点` : escapeHtml(chart.note || "")}</p>`;
          })
          .join("")}
      </div>
    `;
  }

  private renderRuntimeEvents(events: AgentRuntimeEvent[]): string {
    if (!events.length) {
      return "";
    }
    return `
      <div class="block">
        <h3>运行事件</h3>
        <div class="events">
          ${events
            .slice(-8)
            .map((event) => {
              const message = this.record(event.message);
              const type = this.eventLabel(String(message.type || event.event || "event"));
              return `
                <div class="event-row">
                  <div class="event-type">${escapeHtml(type)}</div>
                  <div class="event-content">${escapeHtml(this.eventContent(event, message))}</div>
                </div>
              `;
            })
            .join("")}
        </div>
      </div>
    `;
  }

  private eventContent(event: AgentRuntimeEvent, message: Record<string, unknown>): string {
    const content = message.content ?? event.content ?? event.status ?? "";
    if (typeof content === "string") {
      return content.slice(0, 220);
    }
    const record = this.record(content);
    if (typeof record.tool === "string") {
      const success = typeof record.success === "boolean" ? ` · ${record.success ? "成功" : "失败"}` : "";
      const data = this.record(record.data);
      const count = typeof data.count === "number" ? ` · ${data.count} 条` : "";
      return `${record.tool}${success}${count}`;
    }
    return JSON.stringify(record).slice(0, 220);
  }

  private eventLabel(type: string): string {
    const labels: Record<string, string> = {
      thinking: "思考",
      tool_call: "工具调用",
      tool_result: "工具结果",
      text: "回答",
      error: "错误",
      "agent.run.end": "运行结束",
      "agent.message.update": "运行更新"
    };
    return labels[type] ?? type;
  }

  private record(value: unknown): Record<string, unknown> {
    return typeof value === "object" && value !== null && !Array.isArray(value) ? (value as Record<string, unknown>) : {};
  }

  private renderFollowups(followups: string[]): string {
    return `<div class="followups">${followups.slice(0, 3).map((item) => `<button type="button" data-followup="${escapeHtml(item)}">${escapeHtml(item)}</button>`).join("")}</div>`;
  }
}

customElements.define("agent-page", AgentPage);
