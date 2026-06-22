import { getApiClient } from "../core/api-client";
import { BaseComponent } from "../core/base-component";
import { SessionService } from "../services/session-service";
import { EventType } from "../types/events";
import type { HealthResponse } from "../types/api";
import "./error-toast";
import "../pages/agent-page";
import "../pages/config-page";
import "../pages/overview-page";
import "../pages/pk-page";
import "../pages/query-page";
import "../pages/trait-graph-page";

export class AppShell extends BaseComponent {
  private status = "初始化中";
  private readonly sessionService = new SessionService();
  private bootstrapped = false;
  private renderedPage = "";

  protected render(): void {
    this.root.innerHTML = `
      <style>
        :host {
          display: block;
          min-height: 100vh;
          color: #172033;
          background: #f5f7fb;
          font-family:
            Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont,
            "Segoe UI", sans-serif;
        }

        .shell {
          max-width: 1320px;
          margin: 0 auto;
          padding: 28px 24px;
        }

        .top { display: flex; justify-content: flex-end; margin-bottom: 12px; }

        .nav {
          display: flex;
          gap: 8px;
          flex-wrap: wrap;
          margin-bottom: 18px;
        }

        .nav button {
          display: inline-flex;
          align-items: center;
          gap: 6px;
          min-height: 36px;
          border: 1px solid #cdd8e8;
          border-radius: 6px;
          padding: 0 12px;
          color: #172033;
          background: #fff;
          font: inherit;
          cursor: pointer;
          transition: border-color 0.15s ease, background 0.15s ease, color 0.15s ease;
          white-space: nowrap;
        }

        .nav svg {
          width: 16px;
          height: 16px;
        }

        .nav button:hover {
          border-color: #2f80ed;
          background: #f5f9ff;
        }

        .nav button:focus-visible,
        .status:focus-visible {
          outline: 2px solid #2f80ed;
          outline-offset: 2px;
        }

        .nav button.is-active {
          border-color: #2f80ed;
          color: #fff;
          background: #2f80ed;
        }

        .status {
          display: inline-flex;
          align-items: center;
          gap: 8px;
          border: 1px solid #c8d3e4;
          border-radius: 999px;
          padding: 8px 12px;
          color: #24324a;
          background: #f9fbff;
          font-size: 14px;
        }

        .dot {
          width: 8px;
          height: 8px;
          border-radius: 50%;
          background: #2f80ed;
        }

        @media (max-width: 640px) {
          .shell {
            padding: 18px 14px;
          }

          .nav {
            overflow-x: auto;
            flex-wrap: nowrap;
            padding-bottom: 4px;
          }

          .status {
            width: fit-content;
            margin-top: 4px;
          }
        }
      </style>
      <main class="shell">
        <header class="top">
          <div class="status" aria-live="polite">
            <span class="dot"></span>
            <span data-status>${this.status}</span>
          </div>
        </header>
        <nav class="nav" aria-label="重构入口导航">
          ${this.renderNavButton("overview", "总览")}
          ${this.renderNavButton("map", "特质事件")}
          ${this.renderNavButton("query", "语义查询")}
          ${this.renderNavButton("pk", "PK 对抗")}
          ${this.renderNavButton("agent", "Agent")}
          ${this.renderNavButton("config", "配置")}
        </nav>
        ${this.renderPage()}
        <error-toast></error-toast>
      </main>
    `;
  }

  protected attachEventListeners(): void {
    this.subscribe(EventType.StateChanged, () => {
      const currentPage = this.store.select((state) => state.currentPage);
      if (currentPage !== this.renderedPage) {
        this.render();
      }
    });
    this.root.addEventListener("click", (event) => {
      const target = event.target;
      if (target instanceof Element) {
        const button = target.closest<HTMLButtonElement>("[data-page]");
        if (button) {
          this.store.setPage(button.dataset.page || "overview", "app-shell");
        }
      }
    });
  }

  connectedCallback(): void {
    super.connectedCallback();
    void this.checkHealth();
    if (!this.bootstrapped) {
      this.bootstrapped = true;
      void this.sessionService.loadSessions();
    }
  }

  private async checkHealth(): Promise<void> {
    try {
      const health = await getApiClient().get<HealthResponse>("/health");
      this.status = health.status === "ok" ? "API 已连接，基础设施可用" : "API 返回异常状态";
      this.updateStatus();
    } catch {
      this.status = "未连接后端，前端基础设施仍可独立构建";
      this.updateStatus();
    }
  }

  private renderNavButton(page: string, label: string): string {
    const current = this.store.select((state) => state.currentPage);
    const active = current === page || (page === "agent" && current === "personality");
    const icon =
      page === "config"
        ? `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Z"/><path d="M19.4 15a1.7 1.7 0 0 0 .34 1.87l.05.05a2 2 0 0 1-2.83 2.83l-.05-.05a1.7 1.7 0 0 0-1.87-.34 1.7 1.7 0 0 0-1.03 1.56V21a2 2 0 0 1-4 0v-.08a1.7 1.7 0 0 0-1.03-1.56 1.7 1.7 0 0 0-1.87.34l-.05.05a2 2 0 0 1-2.83-2.83l.05-.05A1.7 1.7 0 0 0 4.6 15a1.7 1.7 0 0 0-1.56-1.03H3a2 2 0 0 1 0-4h.04A1.7 1.7 0 0 0 4.6 8.94a1.7 1.7 0 0 0-.34-1.87l-.05-.05a2 2 0 0 1 2.83-2.83l.05.05c.49.49 1.22.64 1.87.34A1.7 1.7 0 0 0 10 3.02V3a2 2 0 0 1 4 0v.02c0 .7.41 1.33 1.03 1.56.65.3 1.38.15 1.87-.34l.05-.05a2 2 0 0 1 2.83 2.83l-.05.05c-.49.49-.64 1.22-.34 1.87.23.62.86 1.03 1.56 1.03H21a2 2 0 0 1 0 4h-.05c-.7 0-1.33.41-1.55 1.03Z"/></svg>`
        : "";
    return `<button type="button" class="${active ? "is-active" : ""}" data-page="${page}">${icon}${label}</button>`;
  }

  private renderPage(): string {
    const current = this.store.select((state) => state.currentPage);
    this.renderedPage = current;
    if (current === "config") return `<config-page></config-page>`;
    if (current === "map") return `<trait-graph-page></trait-graph-page>`;
    if (current === "query") return `<query-page></query-page>`;
    if (current === "pk") return `<pk-page></pk-page>`;
    if (current === "personality" || current === "agent") return `<agent-page></agent-page>`;
    return `<overview-page></overview-page>`;
  }

  private updateStatus(): void {
    const status = this.root.querySelector<HTMLElement>("[data-status]");
    if (status) {
      status.textContent = this.status;
    }
  }
}

customElements.define("app-shell", AppShell);
