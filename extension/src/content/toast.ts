// A small notice in the corner of the page, inside a Shadow DOM
// so the site's styles can't break it. Shadow AI palette.

let host: HTMLDivElement | null = null;
let box: HTMLDivElement | null = null;
let hideTimer: number | undefined;

export function showToast(message: string, ms = 6000) {
  if (!host) {
    host = document.createElement("div");
    const root = host.attachShadow({ mode: "closed" });
    root.innerHTML = `
      <style>
        .toast { position: fixed; right: 16px; bottom: 16px;
          max-width: min(420px, calc(100vw - 32px));
          background: #140810; color: #FFF0F8; font: 14px/1.45 system-ui, sans-serif;
          padding: 12px 14px; border-radius: 12px;
          border: 1px solid #4A1D3A; border-left: 4px solid #FF3EB5;
          box-shadow: 0 8px 28px rgba(255,62,181,.18);
          z-index: 2147483647; opacity: 0; transform: translateY(8px);
          transition: opacity .2s, transform .2s; pointer-events: none; }
        .toast.show { opacity: 1; transform: none; }
        b { display: block; margin-bottom: 2px; color: #FF3EB5; }
        span { color: #F5CFE6; }
      </style>
      <div class="toast" role="status" aria-live="polite"><b>Shadow AI Guard</b><span></span></div>`;
    box = root.querySelector<HTMLDivElement>(".toast");
  }
  if (!host.isConnected) document.documentElement.appendChild(host);
  box!.querySelector("span")!.textContent = message;
  box!.classList.add("show");
  clearTimeout(hideTimer);
  hideTimer = window.setTimeout(() => box!.classList.remove("show"), ms);
}