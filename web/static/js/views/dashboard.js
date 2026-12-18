// Dashboard: this month's budget, the latest trip and recent reports.

import { api } from "../api.js";
import { html, mount, icon, on, pkr, monthLabel, dateLabel, greeting, statusPill, currentMonth } from "../ui.js";

function monthPanel(d) {
  const label = monthLabel(d.month);
  if (!d.current_budgets.length) {
    return html`<section class="panel"><div class="panel-head"><h2>${label}</h2></div>
      <div class="empty"><h3>No budget for this month yet</h3><p>Set what you can spend, then record expenses as they happen.</p>
        <button class="btn btn-primary" data-action="dash:newbudget">${icon("plus")}Create ${label} budget</button></div></section>`;
  }
  return html`<section class="panel"><div class="panel-head"><h2>${label}</h2><a class="btn btn-ghost btn-sm" href="#/budgets">All budgets</a></div>
    ${d.current_budgets.map((b) => {
      const used = b.total_available ? Math.min(100, (b.total_actual / b.total_available) * 100) : 0;
      return html`<a class="rowitem" href="#/budgets/${b.month}/${b.type}">
        <div><div class="title">${b.type_label}</div><div class="small muted">${pkr(b.total_actual)} spent of ${pkr(b.total_available)}</div></div>
        <div><div class="meter ${b.overspent ? "bad" : used > 85 ? "warn" : ""}"><i data-w="${used.toFixed(1)}"></i></div></div>
        <div class="right"><div class="num ${b.remaining < 0 ? "delta-up" : ""}"><b>${pkr(b.remaining)}</b></div><div class="small muted">remaining</div></div></a>`;
    })}</section>`;
}

function tripPanel(d) {
  const t = d.recent_trips[0];
  if (!t) {
    return html`<section class="panel"><div class="panel-head"><h2>Latest trip</h2></div>
      <div class="empty"><h3>No saved trips yet</h3><p>Price a trip and see if it fits your budget.</p>
        <a class="btn btn-primary" href="#/trips/new">${icon("compass")}Plan a trip</a></div></section>`;
  }
  const used = Math.min(100, (t.total / t.request.budget) * 100);
  return html`<section class="panel"><div class="panel-head"><h2>Latest trip</h2><a class="btn btn-ghost btn-sm" href="#/trips">All trips</a></div>
    <a class="rowitem" href="#/trips/${t.plan_id}">
      <div><div class="title">${t.destination}</div><div class="small muted">${t.plan_id} · ${t.travellers} traveller${t.travellers === 1 ? "" : "s"} · ${t.days} day${t.days === 1 ? "" : "s"}</div></div>
      <div><div class="meter ${t.status === "Over Budget" ? "bad" : ""}"><i data-w="${used.toFixed(1)}"></i></div><div class="small muted num">${pkr(t.total)} of ${pkr(t.request.budget)}</div></div>
      <div>${statusPill(t.status)}</div></a></section>`;
}

function reportsPanel(d) {
  return html`<section class="panel"><div class="panel-head"><h2>Recent reports</h2><a class="btn btn-ghost btn-sm" href="#/reports">All reports</a></div>
    ${d.recent_reports.length ? d.recent_reports.map((r) => html`
      <div class="rowitem"><div><div class="title">${r.title}</div><div class="small muted">${dateLabel(r.created_at)}</div></div><div></div>
        <a class="btn btn-secondary btn-sm" href="/api/reports/${r.report_id}/download">${icon("download", "icon-sm")}PDF</a></div>`)
      : html`<div class="empty"><p>Reports appear here after you save a trip or confirm a budget.</p></div>`}</section>`;
}

export async function dashboardView(ctx) {
  const d = await api.get("/api/dashboard");
  if (ctx.isCurrent && !ctx.isCurrent()) return;
  const first = ctx.state.user.name.split(" ")[0];
  const { trips, budgets, reports } = d.counts;
  mount(ctx.el, html`
    <div class="page-head"><div><h1>${greeting()}, ${first}</h1>
      <p class="muted">${trips} saved trip${trips === 1 ? "" : "s"}, ${budgets} budget${budgets === 1 ? "" : "s"} and ${reports} report${reports === 1 ? "" : "s"}.</p></div>
      <div class="actions"><a class="btn btn-primary" href="#/trips/new">${icon("compass")}Plan a trip</a>
        <button class="btn btn-secondary" data-action="dash:newbudget">${icon("plus")}New budget</button></div></div>
    ${d.warnings.length ? html`<div class="callout warn">${icon("alert")}<span>${d.warnings.join(" ")}</span></div>` : ""}
    <div class="dash-grid"><div class="stack">${monthPanel(d)}${tripPanel(d)}</div><div class="stack">${reportsPanel(d)}</div></div>`);

  on("click", "dash:newbudget", () => { ctx.state.flags.newBudget = true; ctx.go("/budgets"); });
}
