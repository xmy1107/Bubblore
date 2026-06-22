import { BaseComponent } from "../core/base-component";
import { EventType } from "../types/events";
import { escapeHtml } from "../utils/format";

export class ErrorToast extends BaseComponent {
  private message = "";

  protected render(): void {
    this.root.innerHTML = `
      <style>
        :host {
          position: fixed;
          right: 18px;
          bottom: 18px;
          z-index: 10;
          pointer-events: none;
        }

        .toast {
          max-width: min(420px, calc(100vw - 36px));
          border: 1px solid #f0b4aa;
          border-radius: 8px;
          padding: 12px 14px;
          color: #9f2d20;
          background: #fff6f4;
          box-shadow: 0 12px 30px rgba(23, 32, 51, 0.16);
        }

        .toast[hidden] {
          display: none;
        }
      </style>
      <div class="toast" ${this.message ? "" : "hidden"}>${escapeHtml(this.message)}</div>
    `;
  }

  protected attachEventListeners(): void {
    this.subscribe<{ message?: string }>(EventType.ErrorOccurred, (event) => {
      this.message = event.payload.message || "请求失败";
      this.render();
      window.setTimeout(() => {
        this.message = "";
        this.render();
      }, 4000);
    });
  }
}

customElements.define("error-toast", ErrorToast);
