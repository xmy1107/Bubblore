import { BaseComponent } from "../core/base-component";
import { AnalysisService } from "../services/analysis-service";
import type { TrendMetric, TrendPoint } from "../types/api";
import { EventType } from "../types/events";
import { escapeHtml, formatScore } from "../utils/format";

const metricLabels: Record<TrendMetric, string> = {
  sweetness_score: "亲密度",
  care_score: "关心度",
  coldness_score: "冷淡度",
  user_a_emotion_score: "用户 A 情绪",
  user_b_emotion_score: "用户 B 情绪"
};

export class TrendChart extends BaseComponent {
  private readonly analysisService = new AnalysisService();

  protected render(): void {
    const overview = this.store.select((state) => state.overview);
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
          align-items: center;
          justify-content: space-between;
          gap: 12px;
          margin-bottom: 10px;
        }

        select {
          min-height: 34px;
          border: 1px solid #cdd8e8;
          border-radius: 6px;
          padding: 0 10px;
          background: #fff;
          font: inherit;
        }

        canvas {
          display: block;
          width: 100%;
          height: 280px;
        }

        .empty {
          border-radius: 8px;
          padding: 16px;
          color: #5c667a;
          background: #f9fbff;
        }
      </style>
      <section class="panel">
        <div class="head">
          <select data-metric>
            ${this.renderMetricOptions(overview.trendMetric)}
          </select>
        </div>
        ${overview.trendLoading ? `<div class="empty">加载趋势中...</div>` : `<canvas data-chart aria-label="趋势曲线"></canvas>`}
      </section>
    `;
    this.draw();
  }

  protected attachEventListeners(): void {
    this.subscribe(EventType.StateChanged, () => this.render());
    this.root.addEventListener("change", (event) => {
      const target = event.target;
      if (target instanceof HTMLSelectElement && target.matches("[data-metric]")) {
        void this.analysisService.loadTrend(target.value as TrendMetric);
      }
    });
  }

  private renderMetricOptions(selected: TrendMetric): string {
    return (Object.keys(metricLabels) as TrendMetric[])
      .map((metric) => `<option value="${metric}"${selected === metric ? " selected" : ""}>${metricLabels[metric]}</option>`)
      .join("");
  }

  private draw(): void {
    const canvas = this.root.querySelector<HTMLCanvasElement>("[data-chart]");
    if (!canvas) {
      return;
    }
    const trend = this.store.select((state) => state.overview.trend);
    const points = trend?.points ?? [];
    const ratio = window.devicePixelRatio || 1;
    const width = canvas.clientWidth || 720;
    const height = 280;
    canvas.width = Math.floor(width * ratio);
    canvas.height = Math.floor(height * ratio);
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      return;
    }
    ctx.scale(ratio, ratio);
    ctx.clearRect(0, 0, width, height);
    this.drawGrid(ctx, width, height);

    if (!points.length) {
      ctx.fillStyle = "#5c667a";
      ctx.font = "13px sans-serif";
      ctx.fillText("暂无趋势数据", 24, height / 2);
      return;
    }

    const plotted = this.plotPoints(points, width, height);
    ctx.strokeStyle = trend?.metric === "coldness_score" ? "#d94a38" : "#2f80ed";
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    plotted.forEach((point, index) => {
      if (index === 0) {
        ctx.moveTo(point.x, point.y);
      } else {
        ctx.lineTo(point.x, point.y);
      }
    });
    ctx.stroke();

    ctx.fillStyle = ctx.strokeStyle;
    for (const point of plotted) {
      ctx.beginPath();
      ctx.arc(point.x, point.y, 3, 0, Math.PI * 2);
      ctx.fill();
    }

    const last = plotted[plotted.length - 1];
    ctx.fillStyle = "#172033";
    ctx.font = "12px sans-serif";
    ctx.fillText(`${escapeHtml(metricLabels[trend?.metric ?? "sweetness_score"])} ${formatScore(last.source.value)}`, 24, 18);
  }

  private drawGrid(ctx: CanvasRenderingContext2D, width: number, height: number): void {
    const pad = { left: 36, right: 16, top: 24, bottom: 28 };
    ctx.strokeStyle = "#e4ebf5";
    ctx.lineWidth = 1;
    ctx.fillStyle = "#7b8497";
    ctx.font = "11px sans-serif";
    for (let index = 0; index <= 4; index += 1) {
      const value = 100 - index * 25;
      const y = pad.top + ((height - pad.top - pad.bottom) * index) / 4;
      ctx.beginPath();
      ctx.moveTo(pad.left, y);
      ctx.lineTo(width - pad.right, y);
      ctx.stroke();
      ctx.fillText(String(value), 6, y + 4);
    }
  }

  private plotPoints(points: TrendPoint[], width: number, height: number): Array<{ x: number; y: number; source: TrendPoint }> {
    const pad = { left: 36, right: 16, top: 24, bottom: 28 };
    const xs = points.map((point) => Number(point.x)).filter(Number.isFinite);
    const minX = Math.min(...xs);
    const maxX = Math.max(...xs);
    const span = Math.max(1, maxX - minX);
    const innerWidth = width - pad.left - pad.right;
    const innerHeight = height - pad.top - pad.bottom;
    return points.map((point) => ({
      x: pad.left + ((Number(point.x) - minX) / span) * innerWidth,
      y: pad.top + innerHeight - (Math.max(0, Math.min(100, Number(point.value) || 0)) / 100) * innerHeight,
      source: point
    }));
  }
}

customElements.define("trend-chart", TrendChart);
