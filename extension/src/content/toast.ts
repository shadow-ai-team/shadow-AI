// A small notice in the corner of the page, inside a Shadow DOM
// so the site's styles can't break it.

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
          background: #1a1a1a; color: #fff; font: 14px/1.45 system-ui, sans-serif;
          padding: 12px 14px; border-radius: 10px; box-shadow: 0 6px 24px rgba(0,0,0,.35);
          z-index: 2147483647; opacity: 0; transform: translateY(8px);
          transition: opacity .2s, transform .2s; pointer-events: none; }
        .toast.show { opacity: 1; transform: none; }
        b { display: block; margin-bottom: 2px; }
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