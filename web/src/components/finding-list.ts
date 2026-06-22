import { BaseComponent } from "../core/base-component";
import { AnalysisService } from "../services/analysis-service";
import { SessionService } from "../services/session-service";
import type { LowFrequencyFinding } from "../types/api";
import { EventType } from "../types/events";
import { escapeHtml, formatDateRange, formatScore } from "../utils/format";

export class FindingList extends BaseComponent {
  private readonly analysisService = new AnalysisService();
  private readonly sessionService = new SessionService();

  protected render(): void {
    const overview = this.store.select((state) => state.overview);
    const findingCounts = overview.summary?.finding_counts ?? {};
    this.root.innerHTML = `
      <style>
        :host {
          display: block;
        }

        .panel {
          border: 1px solid #d9e1ee;
          border-radius: 8px;
          padding: 16px;
          background: #fff;
        }

        .head {
          display: flex;
          align-items: end;
          justify-content: space-between;
          gap: 12px;
          margin-bottom: 12px;
        }

        .controls {
          display: flex;
          gap: 8px;
        }

        select,
        input {
          min-height: 34px;
          border: 1px solid #cdd8e8;
          border-radius: 6px;
          padding: 0 10px;
          background: #fff;
          font: inherit;
        }

        select:focus-visible,
        input:focus-visible,
        button:focus-visible {
          outline: 2px solid #2f80ed;
          outline-offset: 2px;
        }

        .list {
          display: grid;
          gap: 8px;
          max-height: 420px;
          overflow: auto;
        }

        .row {
          width: 100%;
          border: 1px solid #e4ebf5;
          border-radius: 8px;
          padding: 12px;
          text-align: left;
          background: #fff;
          cursor: pointer;
          transition: border-color 0.15s ease, background 0.15s ease;
        }

        .row:hover {
          border-color: #f4bd45;
          background: #fffaf0;
        }

        .title {
          display: flex;
          justify-content: space-between;
          gap: 10px;
          color: #172033;
          font-weight: 700;
          overflow-wrap: anywhere;
        }

        .meta,
        .summary {
          margin-top: 6px;
          color: #5c667a;
          font-size: 13px;
          line-height: 1.5;
          overflow-wrap: anywhere;
        }

        .empty {
          border-radius: 8px;
          padding: 16px;
          color: #5c667a;
          background: #f9fbff;
        }

        @media (max-width: 760px) {
          .panel {
            padding: 12px;
          }

          .head,
          .controls {
            display: grid;
          }

          .title {
            display: grid;
          }
        }
      </style>
      <section class="panel">
        <div class="head">
          <div class="controls">
            <select data-finding-type>
              <option value="">全部类型</option>
              ${Object.entries(findingCounts)
                .sort((left, right) => right[1] - left[1])
                .map(([type, count]) => `<option value="${escapeHtml(type)}"${overview.findingFilters.findingType === type ? " selected" : ""}>${escapeHtml(type)} (${count})</option>`)
                .join("")}
            </select>
            <input data-min-severity type="number" min="0" max="100" value="${overview.findingFilters.minSeverity}" />
          </div>
        </div>
        ${overview.findingLoading ? `<div class="empty">加载发现中...</div>` : this.renderRows(overview.findings)}
      </section>
    `;
  }

  protected attachEventListeners(): void {
    this.subscribe(EventType.StateChanged, () => this.render());
    this.root.addEventListener("change", (event) => {
      const target = event.target;
      if (target instanceof HTMLSelectElement && target.matches("[data-finding-type]")) {
        void this.analysisService.loadFindings({ findingType: target.value });
      }
      if (target instanceof HTMLInputElement && target.matches("[data-min-severity]")) {
        void this.analysisService.loadFindings({ minSeverity: Number(target.value || 0) });
      }
    });

    this.root.addEventListener("click", (event) => {
      const target = event.target;
      if (!(target instanceof Element)) {
        return;
      }
      const row = target.closest<HTMLButtonElement>("[data-session-id]");
      const sessionId = Number(row?.dataset.sessionId);
      if (Number.isFinite(sessionId) && sessionId > 0) {
        void this.sessionService.selectSession(sessionId);
      }
    });
  }

  private renderRows(findings: LowFrequencyFinding[]): string {
    if (!findings.length) {
      return `<div class="empty">当前阈值下没有低频事件。</div>`;
    }
    return `
      <div class="list">
        ${findings.map((finding) => this.renderRow(finding)).join("")}
      </div>
    `;
  }

  private renderRow(finding: LowFrequencyFinding): string {
    const sessionId = finding.session_id ?? finding.start_session_id ?? 0;
    const sessionText =
      finding.start_session_id && finding.end_session_id && finding.start_session_id !== finding.end_session_id
        ? `#${finding.start_session_id}-${finding.end_session_id}`
        : `#${sessionId}`;
    return `
      <button class="row" type="button" data-session-id="${sessionId}">
        <span class="title">
          <span>${escapeHtml(finding.title || finding.finding_type || "事件")}</span>
          <span>${formatScore(finding.severity)}</span>
        </span>
        <span class="summary">${escapeHtml(finding.summary || "")}</span>
        <span class="meta">${escapeHtml(sessionText)} · ${escapeHtml(formatDateRange(finding.start_time, finding.end_time))} · ${escapeHtml(finding.resolution_state || "未评估")}</span>
      </button>
    `;
  }
}

customElements.define("finding-list", FindingList);
