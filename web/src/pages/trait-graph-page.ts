import { BaseComponent } from "../core/base-component";
import { SessionService } from "../services/session-service";
import { TraitGraphService } from "../services/trait-graph-service";
import type { TraitEventLink, TraitEventNode, TraitNode } from "../types/api";
import { EventType } from "../types/events";
import { escapeHtml, formatDateRange, formatScore } from "../utils/format";

export class TraitGraphPage extends BaseComponent {
  private readonly graphService = new TraitGraphService();
  private readonly sessionService = new SessionService();
  private bootstrapped = false;

  protected render(): void {
    const map = this.store.select((state) => state.map);
    const graph = map.graph;
    const activeLinks = new Set((graph?.links ?? []).filter((link) => link.event_id === map.selectedEventId).map((link) => link.trait_id));
    this.root.innerHTML = `
      <style>
        :host { display: block; }
        .toolbar { display: flex; align-items: center; gap: 10px; margin-bottom: 14px; }
        input { width: 90px; min-height: 34px; border: 1px solid #cdd8e8; border-radius: 6px; padding: 0 10px; font: inherit; }
        input:focus-visible, button:focus-visible { outline: 2px solid #2f80ed; outline-offset: 2px; }
        .board { display: grid; grid-template-columns: minmax(220px, 0.7fr) minmax(320px, 1fr) minmax(220px, 0.7fr); gap: 16px; }
        .panel { border: 1px solid #d9e1ee; border-radius: 8px; padding: 16px; background: #fff; min-width: 0; }
        h3 { margin: 0 0 10px; letter-spacing: 0; }
        .traits, .events { display: grid; gap: 8px; max-height: 72vh; overflow: auto; }
        .trait, .event-card { border: 1px solid #e4ebf5; border-radius: 8px; padding: 10px; overflow-wrap: anywhere; }
        .trait { background: #f9fbff; }
        .event-card { background: transparent; }
        .trait.is-active { border-color: #2f80ed; background: #f0f6ff; }
        .event-card.is-active { border-color: #f4bd45; background: transparent; }
        .event-select { display: block; width: 100%; border: 0; padding: 0; text-align: left; background: transparent; cursor: pointer; font: inherit; }
        .session-link { margin-top: 8px; min-height: 30px; border: 1px solid #cdd8e8; border-radius: 6px; padding: 0 10px; background: #fff; cursor: pointer; font: inherit; transition: border-color 0.15s ease, background 0.15s ease, color 0.15s ease; }
        .session-link:hover { border-color: #2f80ed; color: #2f80ed; background: #f5f9ff; }
        .meta { color: #5c667a; font-size: 13px; line-height: 1.5; margin-top: 6px; }
        .empty, .error { border-radius: 8px; padding: 16px; background: #f9fbff; color: #5c667a; }
        .error { background: #fff6f4; color: #9f2d20; }
        @media (max-width: 980px) { .board { grid-template-columns: 1fr; } }
        @media (max-width: 520px) { .panel { padding: 12px; } .toolbar { display: grid; } .session-link { width: 100%; } }
      </style>
      <section>
        <div class="toolbar">
          <label>严重度 <input data-severity type="number" min="0" max="100" value="${map.minSeverity}" /></label>
        </div>
        ${map.loading ? `<div class="empty">加载图谱中...</div>` : ""}
        ${map.error ? `<div class="error">${escapeHtml(map.error)}</div>` : ""}
        ${graph ? this.renderBoard(graph.participant_a_traits, graph.events, graph.participant_b_traits, activeLinks, graph.links) : `<div class="empty">暂无图谱数据。</div>`}
      </section>
    `;
  }

  protected attachEventListeners(): void {
    this.subscribe(EventType.StateChanged, () => this.render());
    this.root.addEventListener("change", (event) => {
      const target = event.target;
      if (target instanceof HTMLInputElement && target.matches("[data-severity]")) {
        void this.graphService.loadGraph(Number(target.value || 0));
      }
    });
    this.root.addEventListener("click", (event) => {
      const target = event.target;
      if (!(target instanceof Element)) return;
      const eventButton = target.closest<HTMLButtonElement>("[data-event-id]");
      if (eventButton) {
        this.graphService.selectEvent(eventButton.dataset.eventId || "");
        return;
      }
      const sessionButton = target.closest<HTMLButtonElement>("[data-session-id]");
      const sessionId = Number(sessionButton?.dataset.sessionId);
      if (Number.isFinite(sessionId) && sessionId > 0) {
        void this.sessionService.selectSession(sessionId);
        this.store.setPage("overview", "trait-graph-page");
      }
    });
  }

  connectedCallback(): void {
    super.connectedCallback();
    if (!this.bootstrapped) {
      this.bootstrapped = true;
      void this.graphService.loadGraph();
    }
  }

  private renderBoard(
    left: TraitNode[],
    events: TraitEventNode[],
    right: TraitNode[],
    activeLinks: Set<string>,
    links: TraitEventLink[]
  ): string {
    return `
      <div class="board">
        <div class="panel"><h3>A 特质</h3><div class="traits">${left.map((trait) => this.renderTrait(trait, activeLinks)).join("")}</div></div>
        <div class="panel"><h3>事件</h3><div class="events">${events.map((event) => this.renderEvent(event, links)).join("")}</div></div>
        <div class="panel"><h3>B 特质</h3><div class="traits">${right.map((trait) => this.renderTrait(trait, activeLinks)).join("")}</div></div>
      </div>
    `;
  }

  private renderTrait(trait: TraitNode, activeLinks: Set<string>): string {
    return `<div class="trait${activeLinks.has(trait.trait_id) ? " is-active" : ""}"><strong>${escapeHtml(trait.label)}</strong><div class="meta">${escapeHtml((trait.keywords || []).join(" / "))} · ${formatScore(trait.weight)}</div></div>`;
  }

  private renderEvent(event: TraitEventNode, links: TraitEventLink[]): string {
    const selected = this.store.select((state) => state.map.selectedEventId) === event.event_id;
    const sessionId = event.start_session_id ?? event.session_ids?.[0] ?? 0;
    const linkCount = links.filter((link) => link.event_id === event.event_id).length;
    return `
      <article class="event-card${selected ? " is-active" : ""}">
        <button class="event-select" type="button" data-event-id="${escapeHtml(event.event_id)}">
          <strong>${escapeHtml(event.title || event.finding_type || "事件")}</strong>
          <div class="meta">${escapeHtml(event.summary || "")}</div>
          <div class="meta">严重度 ${formatScore(event.severity)} · 关联特质 ${linkCount} · ${escapeHtml(formatDateRange(event.start_time, event.end_time))}</div>
        </button>
        ${sessionId ? `<button class="session-link" type="button" data-session-id="${sessionId}">查看会话 #${sessionId}</button>` : ""}
      </article>
    `;
  }
}

customElements.define("trait-graph-page", TraitGraphPage);
