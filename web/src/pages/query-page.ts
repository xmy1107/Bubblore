import { BaseComponent } from "../core/base-component";
import { SearchService } from "../services/search-service";
import { SessionService } from "../services/session-service";
import type { SearchResult } from "../types/api";
import { EventType } from "../types/events";
import { escapeHtml, formatDateRange, formatScore } from "../utils/format";
import { isComposingInput } from "../utils/keyboard";

export class QueryPage extends BaseComponent {
  private readonly searchService = new SearchService();
  private readonly sessionService = new SessionService();

  protected render(): void {
    const analysis = this.store.select((state) => state.analysis);
    this.root.innerHTML = `
      <style>
        :host { display: block; }
        .panel { border: 1px solid #d9e1ee; border-radius: 8px; padding: 16px; background: #fff; }
        .search { display: grid; grid-template-columns: 1fr 180px auto; gap: 10px; margin-bottom: 14px; }
        input, select, button { min-height: 38px; border: 1px solid #cdd8e8; border-radius: 6px; padding: 0 10px; font: inherit; min-width: 0; }
        input:focus-visible, select:focus-visible, button:focus-visible { outline: 2px solid #2f80ed; outline-offset: 2px; }
        button { background: #2f80ed; color: #fff; cursor: pointer; border-color: #2f80ed; white-space: nowrap; transition: border-color 0.15s ease, background 0.15s ease; }
        button:hover { background: #236fd0; border-color: #236fd0; }
        .list { display: grid; gap: 10px; }
        .card { border: 1px solid #e4ebf5; border-radius: 8px; padding: 12px; background: #fff; text-align: left; cursor: pointer; transition: border-color 0.15s ease, background 0.15s ease; }
        .card:hover { border-color: #2f80ed; background: #f5f9ff; }
        .head { display: flex; justify-content: space-between; gap: 12px; color: #172033; font-weight: 700; }
        .head span { overflow-wrap: anywhere; }
        .text { margin-top: 8px; color: #334056; white-space: pre-wrap; line-height: 1.5; overflow-wrap: anywhere; }
        .meta { margin-top: 8px; color: #5c667a; font-size: 13px; }
        .empty, .error { border-radius: 8px; padding: 16px; background: #f9fbff; color: #5c667a; }
        .error { color: #9f2d20; background: #fff6f4; }
        @media (max-width: 760px) { .panel { padding: 12px; } .search { grid-template-columns: 1fr; } .head { display: grid; } }
      </style>
      <section class="panel">
        <div class="search">
          <input data-query type="search" placeholder="搜索冷淡、修复、支持、转账等主题" value="${escapeHtml(analysis.query)}" />
          <select data-type>
            <option value="">全部片段</option>
            <option value="message_window"${analysis.searchType === "message_window" ? " selected" : ""}>聊天片段</option>
            <option value="session_analysis"${analysis.searchType === "session_analysis" ? " selected" : ""}>会话分析</option>
            <option value="finding"${analysis.searchType === "finding" ? " selected" : ""}>事件发现</option>
          </select>
          <button type="button" data-search>${analysis.searchLoading ? "检索中..." : "检索"}</button>
        </div>
        ${analysis.searchError ? `<div class="error">${escapeHtml(analysis.searchError)}</div>` : this.renderResults(analysis.searchResults, analysis.searchLoading)}
      </section>
    `;
  }

  protected attachEventListeners(): void {
    this.subscribe(EventType.StateChanged, () => this.render());
    this.root.addEventListener("click", (event) => {
      const target = event.target;
      if (!(target instanceof Element)) return;
      if (target.matches("[data-search]")) {
        void this.runQuery();
        return;
      }
      const card = target.closest<HTMLElement>("[data-session-id]");
      const sessionId = Number(card?.dataset.sessionId);
      if (Number.isFinite(sessionId) && sessionId > 0) {
        void this.sessionService.selectSession(sessionId);
        this.store.setPage("overview", "query-page");
      }
    });
    this.root.addEventListener("keydown", (event) => {
      const target = event.target;
      if (event instanceof KeyboardEvent && event.key === "Enter" && !isComposingInput(event) && target instanceof HTMLInputElement && target.matches("[data-query]")) {
        void this.runQuery();
      }
    });
  }

  private async runQuery(): Promise<void> {
    const query = this.root.querySelector<HTMLInputElement>("[data-query]")?.value ?? "";
    const chunkType = this.root.querySelector<HTMLSelectElement>("[data-type]")?.value ?? "";
    await this.searchService.query({ query, chunkType });
  }

  private renderResults(results: SearchResult[], loading: boolean): string {
    if (loading) {
      return `<div class="empty">正在检索本地向量索引...</div>`;
    }
    if (!results.length) {
      return `<div class="empty">输入检索词后会显示相关脱敏证据。</div>`;
    }
    return `<div class="list">${results.map((result) => this.renderResult(result)).join("")}</div>`;
  }

  private renderResult(result: SearchResult): string {
    const text = result.text || result.snippet || "";
    const sessionId = result.session_id ?? "";
    return `
      <article class="card" ${sessionId ? `data-session-id="${sessionId}"` : ""}>
        <div class="head">
          <span>${escapeHtml(result.chunk_type || result.doc_type || "证据片段")} ${sessionId ? `#${sessionId}` : ""}</span>
          <span>${formatScore((Number(result.score) || 0) * 100)}</span>
        </div>
        <div class="text">${escapeHtml(text.slice(0, 420))}</div>
        <div class="meta">${escapeHtml(formatDateRange(result.start_time, result.end_time))}</div>
      </article>
    `;
  }
}

customElements.define("query-page", QueryPage);
