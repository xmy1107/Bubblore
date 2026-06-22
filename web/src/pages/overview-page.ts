import { BaseComponent } from "../core/base-component";
import { AnalysisService } from "../services/analysis-service";
import { SummaryService } from "../services/summary-service";
import "../components/finding-list";
import "../components/session-detail";
import "../components/session-list";
import "../components/summary-cards";
import "../components/trend-chart";

export class OverviewPage extends BaseComponent {
  private readonly summaryService = new SummaryService();
  private readonly analysisService = new AnalysisService();
  private bootstrapped = false;

  protected render(): void {
    this.root.innerHTML = `
      <style>
        :host {
          display: block;
        }

        .layout {
          display: grid;
          grid-template-columns: minmax(340px, 420px) minmax(0, 1fr);
          gap: 16px;
          align-items: start;
        }

        .main {
          display: grid;
          gap: 16px;
          min-width: 0;
        }

        .upper {
          display: grid;
          grid-template-columns: minmax(0, 1.25fr) minmax(320px, 0.75fr);
          gap: 16px;
        }

        @media (max-width: 980px) {
          .layout,
          .upper {
            grid-template-columns: 1fr;
          }
        }
      </style>
      <summary-cards></summary-cards>
      <section class="layout">
        <session-list></session-list>
        <div class="main">
          <div class="upper">
            <trend-chart></trend-chart>
            <finding-list></finding-list>
          </div>
          <session-detail></session-detail>
        </div>
      </section>
    `;
  }

  connectedCallback(): void {
    super.connectedCallback();
    if (!this.bootstrapped) {
      this.bootstrapped = true;
      void this.summaryService.loadSummary();
      void this.analysisService.loadFindings();
      void this.analysisService.loadTrend();
    }
  }
}

customElements.define("overview-page", OverviewPage);
