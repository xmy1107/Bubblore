import { BaseComponent } from "../core/base-component";
import { PkService } from "../services/pk-service";
import type { PkRuntimeEvent } from "../types/api";
import { EventType } from "../types/events";
import { escapeHtml, formatScore } from "../utils/format";

export class PkPage extends BaseComponent {
  private readonly pkService = new PkService();

  protected render(): void {
    const pk = this.store.select((state) => state.pk);
    const evaluation = pk.result?.evaluation ?? {};
    const score = Number(evaluation.support_score ?? 0);
    this.root.innerHTML = `
      <style>
        :host { display: block; }
        .layout { display: grid; grid-template-columns: 360px minmax(0, 1fr); gap: 16px; }
        .panel { border: 1px solid #d9e1ee; border-radius: 8px; padding: 16px; background: #fff; min-width: 0; }
        textarea { width: 100%; min-height: 140px; box-sizing: border-box; border: 1px solid #cdd8e8; border-radius: 6px; padding: 10px; font: inherit; line-height: 1.5; resize: vertical; }
        textarea:focus-visible, button:focus-visible { outline: 2px solid #2f80ed; outline-offset: 2px; }
        button { min-height: 36px; border: 1px solid #cdd8e8; border-radius: 6px; padding: 0 12px; background: #fff; font: inherit; cursor: pointer; white-space: nowrap; transition: border-color 0.15s ease, background 0.15s ease, color 0.15s ease; }
        button:hover { border-color: #2f80ed; color: #2f80ed; background: #f5f9ff; }
        button.primary, button.is-active { border-color: #2f80ed; color: #fff; background: #2f80ed; }
        button.primary:hover, button.is-active:hover { border-color: #236fd0; color: #fff; background: #236fd0; }
        .row { display: flex; flex-wrap: wrap; gap: 8px; margin: 10px 0; }
        .perspective-row { gap: 6px; margin-top: 0; }
        .perspective-chip { min-height: 22px; padding: 0 8px; font-size: 12px; color: #5c667a; }
        .perspective-chip.is-active { color: #2f80ed; background: #f0f6ff; }
        .meter { height: 12px; border-radius: 999px; background: linear-gradient(90deg, #2f80ed, #e4ebf5, #d94a38); position: relative; margin: 14px 0; }
        .meter::after { content: ""; position: absolute; top: -4px; left: calc(${Math.max(0, Math.min(100, (score + 100) / 2))}% - 5px); width: 10px; height: 20px; border-radius: 999px; background: #172033; }
        .grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
        .block { border: 1px solid #e4ebf5; border-radius: 8px; padding: 12px; background: #f9fbff; line-height: 1.6; overflow-wrap: anywhere; }
        .evidence p { margin: 8px 0 0; color: #5c667a; }
        .events { display: grid; gap: 8px; margin-top: 12px; }
        .event-row { display: grid; grid-template-columns: 96px minmax(0, 1fr); gap: 8px; color: #5c667a; }
        .event-type { color: #31425f; font-weight: 600; }
        .error { color: #9f2d20; background: #fff6f4; }
        @media (max-width: 900px) { .layout, .grid, .event-row { grid-template-columns: 1fr; } }
        @media (max-width: 520px) { .panel { padding: 12px; } .row button { flex: 1 1 auto; } }
      </style>
      <section class="layout">
        <div class="panel">
          <div class="row perspective-row" role="tablist" aria-label="评估视角">
            ${this.renderPerspective("joint", "中立")}
            ${this.renderPerspective("participant_a", "男方")}
            ${this.renderPerspective("participant_b", "女方")}
          </div>
          <textarea data-input placeholder="描述争议事实或补充一方观点"></textarea>
          <div class="row"><button class="primary" type="button" data-submit>${pk.loading ? "评估中..." : pk.activeSessionId ? "追加观点" : "开始评估"}</button></div>
          ${pk.error ? `<div class="block error">${escapeHtml(pk.error)}</div>` : ""}
        </div>
        <div class="panel">
          ${pk.result ? this.renderResult() : `<div class="block">提交争议后会显示支持分数、双方立场和证据。</div>`}
          ${this.renderEvents(pk.events)}
        </div>
      </section>
    `;
  }

  protected attachEventListeners(): void {
    this.subscribe(EventType.StateChanged, () => this.render());
    this.root.addEventListener("click", (event) => {
      const target = event.target;
      if (!(target instanceof Element)) return;
      const perspective = target.closest<HTMLButtonElement>("[data-perspective]");
      if (perspective) this.pkService.setPerspective(perspective.dataset.perspective || "joint");
      if (target.matches("[data-submit]")) {
        const input = this.root.querySelector<HTMLTextAreaElement>("[data-input]");
        const value = input?.value ?? "";
        if (input) input.value = "";
        void this.pkService.submit(value);
      }
    });
  }

  private renderPerspective(value: string, label: string): string {
    const current = this.store.select((state) => state.pk.perspective);
    return `<button type="button" class="perspective-chip${current === value ? " is-active" : ""}" data-perspective="${value}">${label}</button>`;
  }

  private renderResult(): string {
    const result = this.store.select((state) => state.pk.result);
    const evaluation = result?.evaluation ?? {};
    return `
      <div class="meter"></div>
      <div class="block">支持分数：${formatScore(evaluation.support_score)} · ${escapeHtml(result?.source || "unknown")}</div>
      <div class="grid">
        <div class="block"><strong>A 侧</strong><br />${escapeHtml(String(evaluation.participant_a_case || evaluation.male_case || "未返回"))}</div>
        <div class="block"><strong>B 侧</strong><br />${escapeHtml(String(evaluation.participant_b_case || evaluation.female_case || "未返回"))}</div>
      </div>
      <div class="block"><strong>共同点</strong><br />${escapeHtml(String(evaluation.common_ground || "未返回"))}</div>
      <div class="block"><strong>下一步</strong><br />${escapeHtml(String(evaluation.next_step || evaluation.suggested_message || "未返回"))}</div>
      <div class="block evidence">
        <strong>证据</strong>
        ${result?.evidence?.length ? result.evidence.slice(0, 4).map((item) => `<p>#${item.session_id ?? "--"} ${escapeHtml((item.text || "").slice(0, 160))}</p>`).join("") : `<p>没有返回证据片段。</p>`}
      </div>
    `;
  }

  private renderEvents(events: PkRuntimeEvent[]): string {
    if (!events.length) {
      return "";
    }
    return `
      <div class="block events">
        <strong>运行事件</strong>
        ${events
          .slice(-6)
          .map(
            (event) => `
              <div class="event-row">
                <span class="event-type">${escapeHtml(this.eventLabel(event.event))}</span>
                <span>${escapeHtml(event.content || event.status || event.action || "--")}</span>
              </div>
            `
          )
          .join("")}
      </div>
    `;
  }

  private eventLabel(type: string): string {
    const labels: Record<string, string> = {
      "pk.round.start": "开始",
      "pk.result": "结果",
      "pk.round.end": "结束",
      error: "错误"
    };
    return labels[type] ?? type;
  }
}

customElements.define("pk-page", PkPage);
