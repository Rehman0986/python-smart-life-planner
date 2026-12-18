// App entry: session bootstrap, hash router, signed-in shell.

import { api, setCsrf, setUnauthorizedHandler } from "./api.js";
import { html, mount, icon, logoMark, on, toast, closeModal, confirmDialog } from "./ui.js";
import { loginView, registerView } from "./views/auth.js";
import { dashboardView } from "./views/dashboard.js";
import { newTripView, savedTripsView, tripDetailView, resetTripState } from "./views/trips.js";
import { budgetsView, budgetDetailView } from "./views/budgets.js";
import { reportsView } from "./views/reports.js";
import { accountView } from "./views/account.js";

export const state = { user: null, meta: null, flags: {}, prefill: null };

const NAV = [
  { id: "dashboard", href: "#/", label: "Dashboard", icon: "home" },
  { id: "plan", href: "#/trips/new", label: "Plan trip", icon: "compass" },
  { id: "trips", href: "#/trips", label: "Trips", icon: "bookmark" },
  { id: "budgets", href: "#/budgets", label: "Budgets", icon: "wallet" },
  { id: "reports", href: "#/reports", label: "Reports", icon: "file" },
  { id: "account", href: "#/account", label: "Account", icon: "user" },
];

const ROUTES = [
  { re: /^\/login$/, view: loginView, public: true, title: "Sign in" },
  { re: /^\/register$/, view: registerView, public: true, title: "Create account" },
  { re: /^\/$/, view: dashboardView, nav: "dashboard", title: "Dashboard" },
  { re: /^\/trips\/new$/, view: newTripView, nav: "plan", title: "Plan a trip" },
  { re: /^\/trips$/, view: savedTripsView, nav: "trips", title: "Saved trips" },
  { re: /^\/trips\/(TRIP-\d+)$/, view: tripDetailView, nav: "trips", title: "Trip" },
  { re: /^\/budgets$/, view: budgetsView, nav: "budgets", title: "Budgets" },
  { re: /^\/budgets\/(\d{4}-\d{2})\/([a-z_]+)$/, view: budgetDetailView, nav: "budgets", title: "Budget" },
  { re: /^\/reports$/, view: reportsView, nav: "reports", title: "Reports" },
  { re: /^\/account$/, view: accountView, nav: "account", title: "Account" },
];

const app = document.getElementById("app");
let renderId = 0;
let shellReady = false;

export const go = (path) => { if (location.hash === `#${path}`) route(); else location.hash = path; };

async function ensureMeta() {
  if (!state.meta) state.meta = await api.get("/api/meta");
  return state.meta;
}

async function signOut() {
  await api.post("/api/auth/logout").catch(() => {});
  state.user = null; state.meta = null; state.prefill = null; state.flags = {}; shellReady = false;
  resetTripState();
  go("/login");
}
on("click", "auth:logout", signOut);

function buildShell() {
  const initial = (state.user.name || "?").trim().charAt(0).toUpperCase();
  mount(app, html`
    <div class="shell">
      <aside class="sidebar">
        <a class="brand" href="#/">${logoMark}<span>Smart Life<br>Planner</span></a>
        <nav class="nav" aria-label="Main">
          ${NAV.map((n) => html`<a href="${n.href}" data-nav="${n.id}">${icon(n.icon)}<span>${n.label}</span></a>`)}
        </nav>
        <div class="sidebar-foot">
          <div class="avatar" aria-hidden="true">${initial}</div>
          <div class="who"><b>${state.user.name}</b><span>${state.user.email}</span></div>
          <button data-action="auth:logout" aria-label="Sign out" title="Sign out">${icon("logout")}</button>
        </div>
      </aside>
      <div>
        <div class="mobilebar"><a class="brand" href="#/">${logoMark}<span>Smart Life Planner</span></a>
          <button data-action="auth:logout" aria-label="Sign out">${icon("logout")}</button></div>
        <main id="main" class="main" tabindex="-1"></main>
      </div>
    </div>`);
  shellReady = true;
}

function setNav(active) {
  app.querySelectorAll("[data-nav]").forEach((a) => {
    if (a.dataset.nav === active) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
}

function errorPanel(error) {
  return html`<div class="panel empty"><h3>We could not load this page</h3><p>${error.message || "Something went wrong."}</p>
    <button class="btn btn-secondary" data-action="app:reload">Try again</button></div>`;
}
on("click", "app:reload", () => route());

async function route() {
  const path = location.hash.slice(1) || "/";
  const found = ROUTES.map((r) => ({ r, m: path.match(r.re) })).find((x) => x.m);
  if (!found) return go("/");
  const { r, m } = found;
  closeModal();
  if (!r.public && !state.user) return go("/login");
  if (r.public && state.user) return go("/");
  const id = ++renderId;
  document.title = `${r.title} · Smart Life Planner`;

  if (r.public) {
    shellReady = false;
    const ctx = { el: app, params: m.slice(1), state, go, ensureMeta, onAuthed };
    return r.view(ctx);
  }
  if (!shellReady) buildShell();
  setNav(r.nav);
  const main = document.getElementById("main");
  const holder = document.createElement("div");           // a fresh node per navigation: a slow, stale view cannot overwrite a newer one
  main.replaceChildren(holder);
  mount(holder, html`<div class="loading-screen"><span class="spinner dark"></span></div>`);
  window.scrollTo(0, 0);
  try {
    const ctx = { el: holder, params: m.slice(1), state, go, ensureMeta, isCurrent: () => id === renderId };
    await r.view(ctx);
  } catch (error) {
    if (id === renderId) mount(holder, errorPanel(error));
  }
  if (id === renderId) main.focus({ preventScroll: true });
}

function onAuthed(user) {
  state.user = user; state.meta = null;
  go("/");
  toast(`Welcome, ${user.name.split(" ")[0]}.`);
}

setUnauthorizedHandler(() => {
  if (!state.user) return;
  state.user = null; shellReady = false;
  toast("Your session ended. Please sign in again.", "error");
  go("/login");
});

(async function boot() {
  try {
    const session = await fetch("/api/auth/session", { credentials: "same-origin" }).then((r) => r.json());
    setCsrf(session.csrf);
    state.user = session.user;
  } catch {
    mount(app, html`<div class="loading-screen"><div class="empty"><h3>Cannot reach the server</h3><p>Start it with <code>python run_web.py</code> and reload this page.</p></div></div>`);
    return;
  }
  window.addEventListener("hashchange", route);
  route();
})();
