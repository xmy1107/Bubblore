import { BaseComponent } from "../core/base-component";
import { SessionService } from "../services/session-service";
import type { SessionOrderBy, SessionSummary } from "../types/api";
import { EventType } from "../types/events";
import type { StoreState } from "../types/state";
import { escapeHtml, formatDateRange, formatScore, metricLabel } from "../utils/format";
import { isComposingInput } from "../utils/keyboard";

export class SessionList extends BaseComponent {
  private readonly sessionService = new SessionService();

  protected render(): void {
    const state = this.store.select((snapshot) => snapshot);
    const overview = state.overview;
    this.root.innerHTML = `
      <style>
        :host {
          display: block;
          min-width: 0;
        }

        .toolbar {
          display: grid;
          grid-template-columns: 1fr 1fr;
          gap: 10px;
          margin-bottom: 14px;
        }

        label {
          display: grid;
          gap: 6px;
          color: #5c667a;
          font-size: 12px;
        }

        select,
        input {
          min-height: 36px;
          border: 1px solid #cdd8e8;
          border-radius: 6px;
          padding: 0 10px;
          color: #172033;
          background: #fff;
          font: inherit;
        }

        select:focus-visible,
        input:focus-visible,
        button:focus-visible {
          outline: 2px solid #2f80ed;
          outline-offset: 2px;
        }

        .meta {
          margin-bottom: 10px;
          color: #5c667a;
          font-size: 13px;
        }

        .list {
          display: grid;
          gap: 8px;
          max-height: 68vh;
          overflow: auto;
          padding-right: 4px;
        }

        .row {
          display: grid;
          grid-template-columns: 88px 1fr;
          gap: 12px;
          width: 100%;
          border: 1px solid #d9e1ee;
          border-radius: 8px;
          padding: 12px;
          text-align: left;
          color: #172033;
          background: #fff;
          cursor: pointer;
          transition: border-color 0.15s ease, background 0.15s ease;
        }

        .row:hover,
        .row.is-active {
          border-color: #2f80ed;
          background: #f5f9ff;
        }

        .time {
          color: #5c667a;
          font-size: 12px;
          line-height: 1.4;
        }

        .id {
          display: block;
          margin-top: 6px;
          color: #2f80ed;
          font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
          font-size: 12px;
        }

        .title {
          display: flex;
          justify-content: space-between;
          gap: 10px;
          margin-bottom: 8px;
          font-weight: 700;
          overflow-wrap: anywhere;
        }

        .scores {
          display: flex;
          flex-wrap: wrap;
          gap: 6px;
          margin-bottom: 8px;
        }

        .score,
        .chip {
          border-radius: 999px;
          padding: 3px 8px;
          background: #eef3fb;
          color: #334056;
          font-size: 12px;
        }

        .chip.is-alert {
          color: #9f2d20;
          background: #fff0ed;
        }

        .empty,
        .error,
        .load-more {
          border: 1px dashed #cdd8e8;
          border-radius: 8px;
          padding: 18px;
          color: #5c667a;
          background: #fff;
        }

        .error {
          color: #9f2d20;
          border-color: #f0b4aa;
          background: #fff6f4;
        }

        .load-more {
          width: 100%;
          border-style: solid;
          padding: 10px;
          cursor: pointer;
          font: inherit;
        }

        .load-more:hover {
          border-color: #2f80ed;
          background: #f5f9ff;
        }

        @media (max-width: 640px) {
          .toolbar,
          .row {
            grid-template-columns: 1fr;
          }

          .list {
            max-height: none;
            padding-right: 0;
          }

          .title {
            display: grid;
          }
        }
      </style>
      <section>
        <div class="toolbar">
          <label>
            排序
            <select data-order>
              ${this.renderOrderOptions(overview.filters.orderBy)}
            </select>
          </label>
          <label>
            Flag
            <input data-flag type="search" placeholder="例如 cold / repair" value="${escapeHtml(overview.filters.flag)}" />
          </label>
        </div>
        <div class="meta">${overview.loading ? "加载会话中..." : `已加载 ${overview.sessions.length} / ${overview.total} 个会话`}</div>
        ${overview.error ? `<div class="error">${escapeHtml(overview.error)}</div>` : this.renderRows(state)}
      </section>
    `;
  }

  protected attachEventListeners(): void {
    this.subscribe(EventType.StateChanged, () => this.render());

    this.root.addEventListener("change", (event) => {
      const target = event.target;
      if (target instanceof HTMLSelectElement && target.matches("[data-order]")) {
        const orderBy = target.value as SessionOrderBy;
        void this.sessionService.loadSessions({
          orderBy,
          descending: this.sessionService.defaultDescending(orderBy)
        });
      }
    });

    this.root.addEventListener("keydown", (event) => {
      const target = event.target;
      if (event instanceof KeyboardEvent && event.key === "Enter" && !isComposingInput(event) && target instanceof HTMLInputElement && target.matches("[data-flag]")) {
        void this.sessionService.loadSessions({ flag: target.value.trim() });
      }
    });

    this.root.addEventListener(
      "blur",
      (event) => {
        const target = event.target;
        const currentFlag = this.store.select((state) => state.overview.filters.flag);
        if (target instanceof HTMLInputElement && target.matches("[data-flag]") && target.value.trim() !== currentFlag) {
          void this.sessionService.loadSessions({ flag: target.value.trim() });
        }
      },
      true
    );

    this.root.addEventListener("click", (event) => {
      const target = event.target;
      if (target instanceof Element) {
        const loadMore = target.closest<HTMLButtonElement>("[data-load-more]");
        if (loadMore) {
          void this.sessionService.loadMoreSessions();
          return;
        }
        const button = target.closest<HTMLButtonElement>("[data-session-id]");
        const sessionId = Number(button?.dataset.sessionId);
        if (Number.isFinite(sessionId)) {
          void this.sessionService.selectSession(sessionId);
        }
      }
    });
  }

  private renderRows(state: StoreState): string {
    const sessions = state.overview.sessions;
    if (!sessions.length) {
      return `<div class="empty">没有匹配的会话。</div>`;
    }

    return `
      <div class="list">
        ${sessions.map((session) => this.renderRow(session, state.overview.selectedSessionId)).join("")}
        ${
          state.overview.hasMore
            ? `<button class="load-more" type="button" data-load-more>${state.overview.loadingMore ? "加载中..." : "加载更多"}</button>`
            : ""
        }
      </div>
    `;
  }

  private renderRow(session: SessionSummary, selectedSessionId: number | null): string {
    const isActive = selectedSessionId === session.session_id;
    const flags = session.flags ?? [];
    return `
      <button class="row${isActive ? " is-active" : ""}" type="button" data-session-id="${session.session_id}">
        <span class="time">
          ${escapeHtml(formatDateRange(session.start_time, session.end_time))}
          <span class="id">#${session.session_id}</span>
        </span>
        <span>
          <span class="title">
            <span>${escapeHtml(session.vibe || "常规交流")}</span>
            <span>${formatScore(session.message_count)} 条</span>
          </span>
          <span class="scores">
            <span class="score">亲密 ${formatScore(session.sweetness_score)}</span>
            <span class="score">关心 ${formatScore(session.care_score)}</span>
            <span class="score">冷淡 ${formatScore(session.coldness_score)}</span>
          </span>
          <span class="scores">
            ${flags.length ? flags.map((flag) => this.renderChip(flag)).join("") : `<span class="chip">正常互动</span>`}
          </span>
        </span>
      </button>
    `;
  }

  private renderChip(flag: string): string {
    const alertFlags = new Set(["conflict", "cold", "risk", "anomaly"]);
    return `<span class="chip${alertFlags.has(flag) ? " is-alert" : ""}">${escapeHtml(flag)}</span>`;
  }

  private renderOrderOptions(selected: SessionOrderBy): string {
    const options: SessionOrderBy[] = [
      "session_id",
      "time",
      "coldness_score",
      "sweetness_score",
      "care_score",
      "user_a_emotion_score",
      "user_b_emotion_score"
    ];
    return options
      .map((value) => `<option value="${value}"${selected === value ? " selected" : ""}>${metricLabel(value)}</option>`)
      .join("");
  }
}

customElements.define("session-list", SessionList);
