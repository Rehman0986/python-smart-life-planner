// UI helpers: safe HTML templates, icons, formatting, toasts, modals and delegated events.

const RAW = Symbol("raw");
const ESC = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

export const raw = (text) => ({ [RAW]: String(text) });
export const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => ESC[c]);

function part(value) {
  if (value == null || value === false) return "";
  if (Array.isArray(value)) return value.map(part).join("");
  if (typeof value === "object" && RAW in value) return value[RAW];
  return esc(value);                       // everything that is not marked raw is escaped (XSS-safe by default)
}

/** Tagged template: interpolated values are escaped unless they came from another html`` call. */
export function html(strings, ...values) {
  let out = strings[0];
  values.forEach((v, i) => { out += part(v) + strings[i + 1]; });
  return raw(out);
}

/** The page's CSP forbids inline style attributes, so sizes and colours travel in data-* and are applied here. */
export function applyStyles(root) {
  root.querySelectorAll("[data-w]").forEach((e) => { e.style.width = `${e.dataset.w}%`; });
  root.querySelectorAll("[data-l]").forEach((e) => { e.style.left = `${e.dataset.l}%`; });
  root.querySelectorAll("[data-bg]").forEach((e) => { e.style.backgroundColor = e.dataset.bg; });
}

export function mount(el, template) {
  el.innerHTML = template[RAW];
  applyStyles(el);
}

// ---------------------------------------------------------------- icons
const ICONS = {
  home: '<path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M9 22V12h6v10"/>',
  compass: '<circle cx="12" cy="12" r="10"/><path d="M16.24 7.76l-2.12 6.36-6.36 2.12 2.12-6.36z"/>',
  bookmark: '<path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/>',
  wallet: '<rect x="2" y="5" width="20" height="15" rx="2"/><path d="M2 10h20"/><path d="M16 15h2"/>',
  file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M16 13H8M16 17H8"/>',
  user: '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
  logout: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="M16 17l5-5-5-5M21 12H9"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  trash: '<path d="M3 6h18M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6M10 11v6M14 11v6M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/>',
  edit: '<path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4z"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/>',
  check: '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><path d="M22 4L12 14.01l-3-3"/>',
  alert: '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><path d="M12 9v4M12 17h.01"/>',
  info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
  eye: '<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>',
  eyeoff: '<path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24M1 1l22 22"/>',
  back: '<path d="M19 12H5M12 19l-7-7 7-7"/>',
  x: '<path d="M18 6L6 18M6 6l12 12"/>',
  refresh: '<path d="M23 4v6h-6M1 20v-6h6"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/>',
};
export const icon = (name, cls = "") => raw(`<svg class="icon ${cls}" viewBox="0 0 24 24" aria-hidden="true">${ICONS[name] || ""}</svg>`);

export const logoMark = raw('<svg viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" fill="#e3a21a"/><path d="M5 22 12 11l4 6 3-4 8 9z" fill="#0c2f25"/><rect x="5" y="24.5" width="22" height="2" rx="1" fill="#0c2f25"/></svg>');

// ---------------------------------------------------------------- formatting
const numberFormat = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 });
const moneyFormat = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export function pkr(amount, { decimals = false } = {}) {
  const n = Number(amount) || 0;
  const body = decimals || !Number.isInteger(n) ? moneyFormat.format(Math.abs(n)) : numberFormat.format(Math.abs(n));
  return `${n < 0 ? "-" : ""}PKR ${body}`;
}
export const num = (n) => numberFormat.format(Number(n) || 0);

export function monthLabel(month) {
  const [y, m] = String(month).split("-").map(Number);
  return new Date(y, m - 1, 1).toLocaleDateString("en-GB", { month: "long", year: "numeric" });
}
export function dateLabel(iso) {
  if (!iso) return "";
  const d = new Date(String(iso).length <= 10 ? `${iso}T00:00:00` : iso);
  return d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}
export function greeting() {
  const hour = new Date().getHours();
  return hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
}
export const todayISO = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};
export const currentMonth = () => todayISO().slice(0, 7);

export function statusPill(status) {
  const map = { "Within Budget": "ok", "Exactly Within Budget": "info", "Over Budget": "bad" };
  return html`<span class="pill ${map[status] || ""}">${status}</span>`;
}

// ---------------------------------------------------------------- event delegation
export const handlers = { click: {}, submit: {}, input: {}, change: {} };
export const on = (type, name, fn) => { handlers[type][name] = fn; };

for (const type of ["click", "submit", "input", "change"]) {
  document.addEventListener(type, (event) => {
    const attr = type === "click" ? "action" : type;
    const target = event.target.closest?.(`[data-${attr}]`);
    if (!target) return;
    const fn = handlers[type][target.dataset[attr]];
    if (!fn) return;
    if (type === "submit" || (type === "click" && target.tagName === "A" && target.dataset.action)) event.preventDefault();
    fn(target, event);
  });
}

// ---------------------------------------------------------------- toast + modal
export function toast(message, kind = "ok") {
  const box = document.createElement("div");
  box.className = `toast ${kind === "error" ? "error" : ""}`;
  mount(box, html`${icon(kind === "error" ? "alert" : "check")}<span>${message}</span>`);
  const holder = document.getElementById("toasts");
  while (holder.children.length >= 3) holder.firstChild.remove();
  holder.append(box);
  setTimeout(() => box.remove(), kind === "error" ? 6000 : 3600);
}

let activeModal = null;
export function openModal(content, { label = "Dialog" } = {}) {
  closeModal();
  const root = document.getElementById("modal-root");
  const overlay = document.createElement("div");
  overlay.className = "overlay";
  overlay.innerHTML = `<div class="modal" role="dialog" aria-modal="true" aria-label="${esc(label)}"></div>`;
  const box = overlay.firstChild;
  mount(box, content);
  root.append(overlay);
  const previous = document.activeElement;
  const onKey = (e) => { if (e.key === "Escape") closeModal(); };
  overlay.addEventListener("mousedown", (e) => { if (e.target === overlay) closeModal(); });
  document.addEventListener("keydown", onKey);
  activeModal = { overlay, box, onKey, previous };
  (box.querySelector("[autofocus], input, select, button") || box).focus();
  return box;
}
export function closeModal() {
  if (!activeModal) return;
  document.removeEventListener("keydown", activeModal.onKey);
  activeModal.overlay.remove();
  activeModal.previous?.focus?.();
  activeModal = null;
}
on("click", "modal:close", closeModal);

export function confirmDialog({ title, message, confirmLabel = "Confirm", danger = false }) {
  return new Promise((resolve) => {
    openModal(html`
      <h2>${title}</h2><p class="lede">${message}</p>
      <div class="modal-actions">
        <button class="btn btn-secondary" data-action="confirm:no">Cancel</button>
        <button class="btn ${danger ? "btn-danger" : "btn-primary"}" data-action="confirm:yes" autofocus>${confirmLabel}</button>
      </div>`, { label: title });
    const done = (value) => { closeModal(); resolve(value); };
    on("click", "confirm:no", () => done(false));
    on("click", "confirm:yes", () => done(true));
  });
}

/** Disable a button and show a spinner while an async job runs. */
export async function withBusy(button, job) {
  if (!button) return job();
  const original = button.innerHTML;
  button.disabled = true;
  button.innerHTML = `<span class="spinner"></span>${button.dataset.busy ? ` ${esc(button.dataset.busy)}` : ""}`;
  try { return await job(); }
  finally { button.disabled = false; button.innerHTML = original; }
}

export const formData = (form) => Object.fromEntries(new FormData(form).entries());
export const showFormError = (box, message) => {
  mount(box, message ? html`<div class="form-error" role="alert">${icon("alert")}<span>${message}</span></div>` : html``);
};

/** The budget line: stacked cost segments against a tick that marks the budget. The one signature visual of the app. */
export const SEGMENT_COLORS = { transportation: "#0e5a43", accommodation: "#2b6f8f", food: "#e3a21a", activities: "#72a98a", miscellaneous: "#8d9a93", emergency: "#c3ccc6" };
export function budgetLine({ lines, total, budget }) {
  const scale = Math.max(total, budget) || 1;
  const fill = (total / scale) * 100;
  const tick = (budget / scale) * 100;
  const over = total > budget;
  return html`
    <div class="bline" role="img" aria-label="Estimated cost ${pkr(total)} against a budget of ${pkr(budget)}">
      <div class="bline-bar">
        <div class="bline-fill" data-w="${fill.toFixed(2)}">
          ${lines.filter((l) => l.amount > 0).map((l) => html`<span class="bline-seg" data-w="${((l.amount / total) * 100).toFixed(3)}" data-bg="${SEGMENT_COLORS[l.key] || "#8d9a93"}"></span>`)}
        </div>
        ${over ? html`<div class="bline-over" data-l="${tick.toFixed(2)}" data-w="${(100 - tick).toFixed(2)}"></div>` : ""}
        <div class="bline-tick ${tick > 88 ? "edge" : ""}" data-l="${tick.toFixed(2)}"><span>Budget ${pkr(budget)}</span></div>
      </div>
      <div class="legend-row">${lines.filter((l) => l.amount > 0).map((l) => html`<span><i data-bg="${SEGMENT_COLORS[l.key] || "#8d9a93"}"></i>${l.label} ${pkr(l.amount)}</span>`)}</div>
    </div>`;
}
