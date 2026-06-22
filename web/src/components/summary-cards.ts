import { BaseComponent } from "../core/base-component";
import { EventType } from "../types/events";
import { formatScore } from "../utils/format";

export class SummaryCards extends BaseComponent {
  protected render(): void {
    const summary = this.store.select((state) => state.overview.summary);
    const average = summary?.average_scores ?? {};
    this.root.innerHTML = `
      <style>
        :host {
          display: block;
        }

        .grid {
          display: grid;
          grid-template-columns: repeat(4, minmax(0, 1fr));
          gap: 10px;
        }

        .card {
          border: 1px solid #d9e1ee;
          border-radius: 8px;
          padding: 14px;
          background: #fff;
        }

        span {
          display: block;
          color: #5c667a;
          font-size: 12px;
        }

        strong {
          display: block;
          margin-top: 6px;
          color: #172033;
          font-size: 24px;
        }

        @media (max-width: 760px) {
          .grid {
            grid-template-columns: repeat(2, minmax(0, 1fr));
          }
        }
      </style>
      <section class="grid">
        ${this.renderCard("互动会话", summary?.session_count)}
        ${this.renderCard("低频事件", summary?.merged_lowfreq_events_count ?? summary?.lowfreq_findings_count)}
        ${this.renderCard("亲密均值", average.sweetness_score)}
        ${this.renderCard("冷淡均值", average.coldness_score)}
      </section>
    `;
  }

  protected attachEventListeners(): void {
    this.subscribe(EventType.StateChanged, () => this.render());
  }

  private renderCard(label: string, value: unknown): string {
    return `
      <div class="card">
        <span>${label}</span>
        <strong>${formatScore(value)}</strong>
      </div>
    `;
  }
}

customElements.define("summary-cards", SummaryCards);
