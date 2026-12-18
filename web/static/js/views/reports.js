// All PDF reports the signed-in user has created.

import { api } from "../api.js";
import { html, mount, icon, dateLabel } from "../ui.js";

export async function reportsView(ctx) {
  const { reports, warnings } = await api.get("/api/reports");
  if (ctx.isCurrent && !ctx.isCurrent()) return;
  mount(ctx.el, html`<div class="page-head"><div><h1>Reports</h1><p class="muted">PDF reports for confirmed trips and budgets, newest first.</p></div></div>
    ${warnings.length ? html`<div class="callout warn">${icon("alert")}<span>${warnings.join(" ")}</span></div>` : ""}
    <section class="panel">${reports.length ? html`<div class="table-wrap"><table>
      <thead><tr><th>Report</th><th>Type</th><th>Created</th><th class="right"><span class="sr-only">Actions</span></th></tr></thead><tbody>
      ${reports.map((r) => html`<tr><td><b>${r.title}</b><div class="small muted num">${r.report_id}</div></td>
        <td><span class="pill ${r.kind === "trip" ? "info" : "ok"}">${r.kind === "trip" ? "Trip plan" : "Monthly budget"}</span></td>
        <td class="num">${dateLabel(r.created_at)}</td>
        <td class="right">${r.exists ? html`<a class="btn btn-ghost btn-sm" href="/api/reports/${r.report_id}/download?inline=1" target="_blank" rel="noopener">Open</a>
          <a class="btn btn-secondary btn-sm" href="/api/reports/${r.report_id}/download">${icon("download", "icon-sm")}Download</a>` : html`<span class="pill bad">File missing</span>`}</td></tr>`)}
      </tbody></table></div>`
      : html`<div class="empty"><h3>No reports yet</h3><p>Save a trip plan or confirm a monthly budget and its PDF will be listed here.</p>
        <a class="btn btn-primary" href="#/trips/new">Plan a trip</a></div>`}</section>`);
}
