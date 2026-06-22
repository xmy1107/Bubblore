import { BaseComponent } from "../core/base-component";
import type { LowFrequencyFinding, SessionDetailResponse, SessionMessage } from "../types/api";
import { EventType } from "../types/events";
import { escapeHtml, formatDateRange, formatDateTime, formatScore } from "../utils/format";

export class SessionDetail extends BaseComponent {
  protected render(): void {
    const overview = this.store.select((state) => state.overview);
    this.root.innerHTML = `
      <style>
        :host {
          display: block;
          min-width: 0;
        }

        .panel {
          border: 1px solid #d9e1ee;
          border-radius: 8px;
          background: #fff;
          min-height: 70vh;
          overflow: hidden;
        }

        .head {
          border-bottom: 1px solid #e4ebf5;
          padding: 18px 20px;
        }

        h2,
        h3 {
          margin: 0;
          letter-spacing: 0;
        }

        h2 {
          font-size: 20px;
        }

        h3 {
          margin: 22px 0 10px;
          font-size: 15px;
        }

        .sub {
          margin-top: 6px;
          color: #5c667a;
          font-size: 13px;
        }

        .body {
          padding: 18px 20px 22px;
        }

        .score-grid {
          display: grid;
          grid-template-columns: repeat(5, minmax(0, 1fr));
          gap: 8px;
        }

        .score {
          border: 1px solid #e4ebf5;
          border-radius: 8px;
          padding: 10px;
          background: #f9fbff;
        }

        .score span {
          display: block;
          color: #5c667a;
          font-size: 12px;
        }

        .score strong {
          display: block;
          margin-top: 4px;
          color: #172033;
          font-size: 20px;
        }

        .vibe,
        .event,
        .warning,
        .empty {
          border-radius: 8px;
          padding: 12px;
          line-height: 1.6;
        }

        .vibe {
          margin-top: 14px;
          color: #334056;
          background: #f5f7fb;
        }

        .event {
          border-left: 3px solid #f4bd45;
          margin-bottom: 8px;
          background: #fffaf0;
        }

        .warning {
          margin-bottom: 10px;
          color: #8c5b00;
          background: #fff6d7;
        }

        .empty {
          color: #5c667a;
          background: #f9fbff;
        }

        .message-list {
          display: grid;
          gap: 10px;
        }

        .message {
          border: 1px solid #e4ebf5;
          border-radius: 8px;
          padding: 12px;
          background: #fff;
        }

        .message-head {
          display: flex;
          justify-content: space-between;
          gap: 10px;
          color: #5c667a;
          font-size: 12px;
          margin-bottom: 6px;
        }

        .message-text {
          color: #172033;
          white-space: pre-wrap;
          overflow-wrap: anywhere;
        }

        .media {
          display: inline-flex;
          margin-top: 8px;
          color: #2f80ed;
          text-decoration: none;
          font-size: 13px;
        }

        img.media-preview,
        video.media-preview {
          display: block;
          max-width: min(460px, 100%);
          max-height: 320px;
          margin-top: 10px;
          border-radius: 8px;
          object-fit: contain;
          background: #f5f7fb;
        }

        audio.media-preview {
          display: block;
          width: min(420px, 100%);
          margin-top: 10px;
        }

        @media (max-width: 900px) {
          .score-grid {
            grid-template-columns: repeat(2, minmax(0, 1fr));
          }
        }
      </style>
      <section class="panel">
        ${this.renderContent(overview.selectedSession, overview.detailLoading, overview.selectedSessionId)}
      </section>
    `;
  }

  protected attachEventListeners(): void {
    this.subscribe(EventType.StateChanged, () => this.render());
  }

  private renderContent(detail: SessionDetailResponse | null, loading: boolean, selectedSessionId: number | null): string {
    if (loading) {
      return `
        <div class="head">
          <h2>Session #${selectedSessionId ?? "--"}</h2>
          <div class="sub">加载会话详情中...</div>
        </div>
        <div class="body"><div class="empty">正在读取会话分析和脱敏消息。</div></div>
      `;
    }

    if (!detail) {
      return `
        <div class="head">
          <h2>会话详情</h2>
          <div class="sub">选择左侧任意会话查看分析和脱敏消息。</div>
        </div>
        <div class="body"><div class="empty">当前没有选中的会话。</div></div>
      `;
    }

    const session = detail.session;
    const findings = detail.lowfreq_events.length ? detail.lowfreq_events : detail.lowfreq_findings;
    return `
      <div class="head">
        <h2>Session #${session.session_id}</h2>
        <div class="sub">${escapeHtml(formatDateRange(session.start_time, session.end_time))}</div>
      </div>
      <div class="body">
        <div class="score-grid">
          ${this.renderScore("用户 A 情绪", session.user_a_emotion_score)}
          ${this.renderScore("用户 B 情绪", session.user_b_emotion_score)}
          ${this.renderScore("亲密度", session.sweetness_score)}
          ${this.renderScore("关心度", session.care_score)}
          ${this.renderScore("冷淡度", session.coldness_score)}
        </div>
        <div class="vibe">${escapeHtml(session.vibe || "氛围和平未见异常特征")}</div>

        <h3>低频事件</h3>
        ${this.renderFindings(findings)}

        <h3>脱敏消息</h3>
        ${detail.message_session?.warning ? `<div class="warning">${escapeHtml(detail.message_session.warning)}</div>` : ""}
        ${this.renderMessages(detail.messages)}
      </div>
    `;
  }

  private renderScore(label: string, value: unknown): string {
    return `
      <div class="score">
        <span>${escapeHtml(label)}</span>
        <strong>${formatScore(value)}</strong>
      </div>
    `;
  }

  private renderFindings(findings: LowFrequencyFinding[]): string {
    if (!findings.length) {
      return `<div class="empty">该会话未触发低频事件阈值。</div>`;
    }

    return findings
      .map(
        (finding) => `
          <div class="event">
            <strong>${escapeHtml(finding.title || finding.finding_type || "事件")}</strong>
            <div>${escapeHtml(finding.summary || "")}</div>
            <div>严重度 ${formatScore(finding.severity)} · ${escapeHtml(finding.resolution_state || "未评估")}</div>
          </div>
        `
      )
      .join("");
  }

  private renderMessages(messages: SessionMessage[]): string {
    if (!messages.length) {
      return `<div class="empty">无对话还原证据。</div>`;
    }

    return `
      <div class="message-list">
        ${messages.map((message) => this.renderMessage(message)).join("")}
      </div>
    `;
  }

  private renderMessage(message: SessionMessage): string {
    const text = message.transcript_text || message.text || `[${message.kind || "media"}]`;
    return `
      <article class="message">
        <div class="message-head">
          <span>${escapeHtml(message.sender || "unknown")} · ${escapeHtml(message.kind || "text")}</span>
          <span>${escapeHtml(formatDateTime(message.time))}</span>
        </div>
        <div class="message-text">${escapeHtml(text)}</div>
        ${this.renderMedia(message)}
      </article>
    `;
  }

  private renderMedia(message: SessionMessage): string {
    if (!message.media_url) {
      return "";
    }
    const url = escapeHtml(message.media_url);
    const name = escapeHtml(message.media_name || "打开媒体");
    const kind = String(message.kind || "");
    if (kind === "image" || kind === "emoji") {
      return `<a class="media" href="${url}" target="_blank" rel="noreferrer">${name}</a><img class="media-preview" src="${url}" alt="${name}" loading="lazy" />`;
    }
    if (kind === "video") {
      return `<a class="media" href="${url}" target="_blank" rel="noreferrer">${name}</a><video class="media-preview" src="${url}" controls></video>`;
    }
    if (kind === "voice" || kind === "audio") {
      return `<audio class="media-preview" src="${url}" controls></audio>`;
    }
    return `<a class="media" href="${url}" target="_blank" rel="noreferrer">${name}</a>`;
  }
}

customElements.define("session-detail", SessionDetail);
