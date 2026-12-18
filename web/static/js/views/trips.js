// Trip planner (live calculation, review of changes, alternatives), saved trips and trip detail.

import { api } from "../api.js";
import { html, mount, icon, on, pkr, num, dateLabel, statusPill, budgetLine, toast, withBusy, confirmDialog } from "../ui.js";

const DEFAULT_FORM = { budget: "", travellers: 2, days: 3, nights: 2, departure_city: "Lahore", destination: "", destination_type: "Any",
  travel_category: "Standard", transport_preference: "Auto", accommodation_preference: "Auto" };

const P = { form: { ...DEFAULT_FORM }, calculated: false, result: null, baseline: null, error: "", seq: 0, timer: null };
let lastTab = "breakdown";
let applyHandler = null;                                   // what "Apply" does depends on the page showing the plan
let ctxRef = null;

export function resetTripState() { Object.assign(P, { form: { ...DEFAULT_FORM }, calculated: false, result: null, baseline: null, error: "" }); lastTab = "breakdown"; }

const digits = (v) => String(v ?? "").replace(/[^\d]/g, "");
const withCommas = (v) => (digits(v) ? Number(digits(v)).toLocaleString("en-US") : "");
const payload = (f) => ({ ...f, budget: digits(f.budget), destination: f.destination || null });
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

function download(url) { const a = document.createElement("a"); a.href = url; a.click(); }

// ====================================================================== shared plan display
function overviewKv(plan) {
  const f = plan.feasibility;
  return html`<div class="kv">
    <div><div class="label">Estimated total</div><div class="value num">${pkr(plan.total)}</div></div>
    <div><div class="label">Per person</div><div class="value num">${pkr(plan.cost_per_person)}</div></div>
    <div><div class="label">${f.over ? "Shortage" : "Remaining"}</div><div class="value num ${f.over ? "bad" : "ok"}">${pkr(f.over ? f.shortage : f.remaining)}</div></div></div>`;
}

function breakdownPane(plan) {
  return html`<div class="table-wrap"><table>
    <thead><tr><th>Item</th><th>How it is calculated</th><th class="right">Amount</th></tr></thead>
    <tbody>${plan.lines.map((l) => html`<tr><td><b>${l.label}</b></td><td class="muted">${l.detail}</td><td class="right num">${pkr(l.amount)}</td></tr>`)}</tbody>
    <tfoot><tr><td colspan="2">Total estimated cost</td><td class="right num">${pkr(plan.total)}</td></tr></tfoot></table></div>
    <p class="small muted">All costs are estimates in PKR for planning. They are not guaranteed market prices and can change with season and availability.</p>`;
}

function itineraryPane(plan) {
  return html`<ol class="itinerary">${plan.itinerary.map((line) => {
    const m = line.match(/^([^:]+):\s*(.*)$/);
    return html`<li>${m ? html`<b>${m[1]}</b><p>${m[2]}</p>` : html`<p>${line}</p>`}</li>`;
  })}</ol>`;
}

const describe = (s) => `${s.destination}, ${plural(s.travellers, "traveller")}, ${s.days}d/${s.nights}n, ${s.transport_mode} and ${s.accommodation_type}`;

function option(title, summary, key, best = false) {
  return html`<div class="option ${best ? "best" : ""}"><div><div class="title">${title}</div>
    <div class="meta num">${summary ? `${describe(summary)}: ${pkr(summary.total)}, ${pkr(summary.remaining)} left` : ""}</div></div>
    <button class="btn btn-secondary btn-sm" data-action="trip:apply" data-key="${key}">Apply</button></div>`;
}

function alternativesPane(opt) {
  const sections = [];
  if (opt.notes?.length) sections.push(html`<div class="callout info">${icon("info")}<span>${opt.notes.join(" ")}</span></div>`);
  if (opt.ranked?.length) {
    sections.push(html`<h3>Best matches to your original request</h3><div class="options">
      ${opt.ranked.slice(0, 3).map((a, i) => option(a.description, a.plan, `rank:${i}`, i === 0))}</div>`);
  }
  const rows = [];
  if (opt.budget_increase) rows.push(html`<div class="option"><div><div class="title">Increase the budget</div>
    <div class="meta num">You need at least ${pkr(opt.budget_increase.minimum_required)}, which is ${pkr(opt.budget_increase.additional_needed)} more.</div></div>
    <button class="btn btn-secondary btn-sm" data-action="trip:apply" data-key="inc">Apply</button></div>`);
  rows.push(opt.traveller_plan ? option(`Reduce travellers to ${opt.max_travellers}`, opt.traveller_plan, "trav")
    : html`<div class="option"><div><div class="title">Reduce travellers</div><div class="meta">The budget does not cover even one traveller.</div></div></div>`);
  rows.push(opt.duration_options?.length ? option(`Shorten the trip to ${plural(opt.duration_options[0].days, "day")} and ${plural(opt.duration_options[0].nights, "night")}`, opt.duration_options[0].plan, "dur:0")
    : html`<div class="option"><div><div class="title">Shorten the trip</div><div class="meta">Even 1 day with no night is not affordable.</div></div></div>`);
  sections.push(html`<h3>Ways to make it fit</h3><div class="options">${rows}</div>`);
  if (opt.destination_options?.length) sections.push(html`<h3>Other destinations that fit</h3><div class="options">
    ${opt.destination_options.slice(0, 4).map((p, i) => option(p.destination, p, `dest:${i}`))}</div>`);
  if (opt.preference_options?.length) sections.push(html`<h3>Change transport or stay</h3><div class="options">
    ${opt.preference_options.slice(0, 3).map((p, i) => option(`${p.transport_mode} with ${p.accommodation_type}`, p, `pref:${i}`))}</div>`);
  return html`<div class="stack">${sections}</div>`;
}

export function planView(plan, optimization, { actions = "" } = {}) {
  const f = plan.feasibility, r = plan.request;
  const tabs = [["breakdown", "Cost breakdown"], ["itinerary", "Itinerary"], ...(optimization ? [["alternatives", "How to make it fit"]] : [])];
  const active = tabs.some(([id]) => id === lastTab) ? lastTab : "breakdown";
  const panes = { breakdown: breakdownPane(plan), itinerary: itineraryPane(plan), alternatives: optimization ? alternativesPane(optimization) : "" };
  return html`<section class="panel planview">
    <div class="result-title"><div><h2>${plan.destination}</h2>
      <p class="muted">${plan.region} · ${plan.category} · from ${r.departure_city}</p></div>
      <div>${statusPill(f.status)}${plan.plan_id ? html` <span class="pill info">${plan.plan_id}</span>` : ""}</div></div>
    <p class="small muted num">${plural(r.travellers, "traveller")} · ${plural(r.days, "day")} / ${plural(r.nights, "night")} · ${plan.transport_mode} · ${plan.accommodation_type}, ${plural(plan.rooms, "room")}</p>
    <div class="callout ${f.over ? "bad" : ""}">${icon(f.over ? "alert" : "check")}<span>${plan.explanation}</span></div>
    <div>${budgetLine({ lines: plan.lines, total: plan.total, budget: f.budget })}</div>
    <div>${overviewKv(plan)}</div>
    <div class="tabs" role="tablist">${tabs.map(([id, label]) => html`<button class="tab" role="tab" data-action="trip:tab" data-tab="${id}" aria-selected="${String(id === active)}">${label}</button>`)}</div>
    ${tabs.map(([id]) => html`<div class="pane ${id === active ? "" : "hidden"}" data-pane="${id}" role="tabpanel">${panes[id]}</div>`)}
    ${actions}</section>`;
}

on("click", "trip:tab", (btn) => {
  lastTab = btn.dataset.tab;
  const root = btn.closest(".planview");
  root.querySelectorAll(".tab").forEach((t) => t.setAttribute("aria-selected", String(t === btn)));
  root.querySelectorAll(".pane").forEach((p) => p.classList.toggle("hidden", p.dataset.pane !== lastTab));
});
on("click", "trip:apply", (btn) => applyHandler?.(btn.dataset.key));

function requestFromKey(key, plan, opt) {
  const [kind, i] = key.split(":");
  const index = Number(i);
  return {
    inc: () => ({ ...plan.request, budget: opt.budget_increase.minimum_required }),
    trav: () => opt.traveller_plan.request,
    dur: () => opt.duration_options[index].plan.request,
    dest: () => opt.destination_options[index].request,
    pref: () => opt.preference_options[index].request,
    rank: () => opt.ranked[index].plan.request,
  }[kind]();
}

async function createPdf(planId, button) {
  await withBusy(button, async () => {
    try {
      const { report } = await api.post(`/api/trips/${planId}/pdf`);
      toast("PDF report created.");
      download(`/api/reports/${report.report_id}/download`);
    } catch (error) { toast(error.message, "error"); }
  });
}
on("click", "trip:pdf", (btn) => createPdf(btn.dataset.id, btn));
on("click", "trips:pdf", (btn) => createPdf(btn.dataset.id, btn));

// ====================================================================== planner page
function fieldSelect(id, label, options, value) {
  return html`<div class="field"><label for="${id}">${label}</label><select class="select" id="${id}" name="${id}">
    ${options.map((o) => html`<option value="${o}" ${o === value ? "selected" : ""}>${o}</option>`)}</select></div>`;
}

function formPanel(meta) {
  const f = P.form;
  const groups = {};
  meta.destinations.forEach((d) => { (groups[d.category] ||= []).push(d); });
  return html`<form class="panel planner-form" id="trip-form" data-submit="trip:calc" data-input="trip:changed" data-change="trip:changed" novalidate>
    <fieldset><legend>Budget and group</legend>
      <div class="field"><label for="budget">Available budget</label><div class="input-group"><span class="prefix">PKR</span>
        <input class="input num" id="budget" name="budget" inputmode="numeric" autocomplete="off" placeholder="150,000" value="${withCommas(f.budget)}"></div></div>
      <div class="row2">
        <div class="field"><label for="travellers">Travellers</label><div class="stepper">
          <button type="button" data-action="trip:step" data-field="travellers" data-delta="-1" aria-label="One fewer traveller">−</button>
          <input class="input num" id="travellers" name="travellers" inputmode="numeric" value="${f.travellers}">
          <button type="button" data-action="trip:step" data-field="travellers" data-delta="1" aria-label="One more traveller">+</button></div></div>
        ${fieldSelect("departure_city", "Leaving from", meta.departure_cities, f.departure_city)}
      </div></fieldset>
    <fieldset><legend>Duration</legend><div class="row2">
      <div class="field"><label for="days">Days</label><input class="input num" id="days" name="days" inputmode="numeric" value="${f.days}"></div>
      <div class="field"><label for="nights">Nights</label><input class="input num" id="nights" name="nights" inputmode="numeric" value="${f.nights}"><span class="hint">0 to the number of days</span></div>
    </div></fieldset>
    <fieldset><legend>Preferences</legend>
      <div class="field"><span class="legend">Travel category</span><div class="segmented" role="radiogroup">
        ${meta.travel_categories.map((c) => html`<label><input type="radio" name="travel_category" value="${c}" ${c === f.travel_category ? "checked" : ""}>${c}</label>`)}</div></div>
      <div class="row2">${fieldSelect("transport_preference", "Transport", meta.transport_preferences, f.transport_preference)}
        ${fieldSelect("accommodation_preference", "Stay", meta.accommodation_preferences, f.accommodation_preference)}</div>
      ${fieldSelect("destination_type", "Destination type", meta.destination_types, f.destination_type)}</fieldset>
    <fieldset><legend>Destination</legend>
      <div class="field"><label for="destination" class="sr-only">Destination</label><select class="select" id="destination" name="destination">
        <option value="">Suggest destinations for me</option>
        ${Object.entries(groups).map(([cat, list]) => html`<optgroup label="${cat}">${list.map((d) => html`<option value="${d.name}" ${d.name === f.destination ? "selected" : ""}>${d.name}</option>`)}</optgroup>`)}
      </select><span class="hint" id="dest-hint"></span></div></fieldset>
    <div id="trip-error"></div>
    <button class="btn btn-primary btn-lg btn-block" type="submit" data-busy="Calculating">${icon("compass")}Calculate cost</button>
  </form>`;
}

function destinationHint() {
  const sel = document.getElementById("destination"), hint = document.getElementById("dest-hint");
  if (!sel || !hint) return;
  const d = ctxRef.state.meta.destinations.find((x) => x.name === sel.value);
  hint.textContent = d ? `${d.highlights.slice(0, 4).join(", ")}. Stays: ${d.accommodation_types.join(", ")}.` : "Leave it open to see what your budget can afford.";
}

function readForm() {
  const f = Object.fromEntries(new FormData(document.getElementById("trip-form")).entries());
  return { ...DEFAULT_FORM, ...f };
}

function writeForm(values) {
  P.form = { ...P.form, ...values, destination: values.destination || "" };
  const form = document.getElementById("trip-form");
  if (!form) return;
  for (const [name, value] of Object.entries(P.form)) {
    const field = form.elements[name];
    if (!field) continue;
    if (field instanceof RadioNodeList) field.value = value; else field.value = name === "budget" ? withCommas(value) : value;
  }
  destinationHint();
}

function differs(a, b) {
  const key = (p) => JSON.stringify([p.request, p.destination, p.transport_mode, p.accommodation_type, p.total]);
  return key(a) !== key(b);
}

function reviewBlock() {
  const before = P.baseline, after = P.result?.plan;
  if (!before || !after || after.is_confirmed || !differs(before, after)) return "";
  const delta = after.total - before.total;
  const row = (label, a, b) => html`<tr><td>${label}</td><td class="num">${a}</td><td class="num">${b}</td></tr>`;
  return html`<section class="review"><h3>Review your changes to ${before.plan_id}</h3>
    <p class="small muted">Your saved plan stays as it is until you save these changes. Saving creates a new plan.</p>
    <div class="table-wrap"><table><thead><tr><th></th><th>Saved</th><th>Now</th></tr></thead><tbody>
      ${row("Destination", before.destination, after.destination)}
      ${row("Travellers", before.request.travellers, after.request.travellers)}
      ${row("Duration", `${before.request.days}d / ${before.request.nights}n`, `${after.request.days}d / ${after.request.nights}n`)}
      ${row("Budget", pkr(before.request.budget), pkr(after.request.budget))}
      ${row("Total cost", pkr(before.total), html`${pkr(after.total)} <span class="${delta > 0 ? "delta-up" : "delta-down"}">(${delta > 0 ? "+" : ""}${num(delta)})</span>`)}
      ${row("Per person", pkr(before.cost_per_person), pkr(after.cost_per_person))}
      ${row("Status", before.feasibility.status, after.feasibility.status)}</tbody></table></div>
    <div class="action-bar" id="review-actions"><button class="btn btn-primary" data-action="trip:save" data-busy="Saving">Save these changes</button>
      <button class="btn btn-secondary" data-action="trip:discard">Discard changes</button></div></section>`;
}

function recommendations(res) {
  if (res.mode === "recommendations") {
    return html`<section class="panel"><h2>Destinations you can afford</h2><p class="muted">Cheapest first. Pick one to see the full plan.</p>
      <div class="options">${res.recommendations.map((p) => html`<div class="option"><div><div class="title">${p.destination}</div>
        <div class="meta">${p.region} · ${p.category} · ${p.transport_mode}, ${p.accommodation_type}</div></div>
        <div class="right"><div class="num"><b>${pkr(p.total)}</b></div><div class="small muted num">${pkr(p.remaining)} left</div></div>
        <button class="btn btn-primary btn-sm" data-action="trip:choose" data-name="${p.destination}">Choose</button></div>`)}</div></section>`;
  }
  return html`<section class="panel"><div class="callout bad">${icon("alert")}<span>No destination fits this budget with these travellers, days and preferences.</span></div>
    <h3>Closest options</h3><div class="options">${res.cheapest.map((p) => html`<div class="option"><div><div class="title">${p.destination}</div>
      <div class="meta num">Needs ${pkr(p.total)}, which is ${pkr(p.shortage)} more than your budget.</div></div>
      <button class="btn btn-secondary btn-sm" data-action="trip:choose" data-name="${p.destination}">See plan</button></div>`)}</div>
    <p class="small muted">Try a higher budget, fewer travellers or fewer days.</p></section>`;
}

function renderResult() {
  const box = document.getElementById("trip-result");
  if (!box) return;
  const res = P.result;
  if (!res) {
    mount(box, html`<section class="panel placeholder"><h2>Your estimate appears here</h2>
      <p>Enter your budget, group and dates, then choose Calculate cost. Leave the destination open and we will show what you can afford.</p></section>`);
    return;
  }
  if (res.mode !== "plan") return mount(box, recommendations(res));
  const plan = res.plan;
  const actions = plan.is_confirmed
    ? html`<div class="action-bar"><button class="btn btn-primary" data-action="trip:pdf" data-id="${plan.plan_id}" data-busy="Creating PDF">${icon("download")}Create PDF report</button>
        <a class="btn btn-secondary" href="#/trips">View saved trips</a></div>`
    : html`<div class="action-bar"><button class="btn btn-primary" data-action="trip:save" data-busy="Saving">${icon("check")}Save this plan</button>
        <span class="small muted">Saving keeps the plan and unlocks the PDF report.</span></div>`;
  mount(box, html`${reviewBlock()}${planView(plan, res.optimization, { actions })}`);
}

async function calculate() {
  const form = document.getElementById("trip-form");
  if (!form) return;
  P.form = readForm();
  const id = ++P.seq;
  const button = form.querySelector("button[type=submit]");
  button.disabled = true;
  if (!P.result) mount(document.getElementById("trip-result"), html`<section class="panel"><div class="skeleton"></div><div class="skeleton"></div><div class="skeleton"></div></section>`);
  try {
    const res = await api.post("/api/trips/plan", payload(P.form));
    if (id !== P.seq) return;
    P.result = res; P.error = ""; P.calculated = true;
  } catch (error) { if (id !== P.seq) return; P.error = error.message; }
  finally { if (id === P.seq) button.disabled = false; }
  mount(document.getElementById("trip-error"), P.error ? html`<div class="form-error" role="alert">${icon("alert")}<span>${P.error}</span></div>` : html``);
  renderResult();
}

async function save(button) {
  const plan = P.result?.plan;
  if (!plan) return;
  if (plan.feasibility.over) {
    const ok = await confirmDialog({ title: "Save an over-budget plan?", confirmLabel: "Save anyway",
      message: `This plan is ${pkr(plan.feasibility.shortage)} over your budget. You can save it now and adjust it later.` });
    if (!ok) return;
  }
  await withBusy(button, async () => {
    try {
      const res = await api.post("/api/trips/confirm", payload(P.form));
      P.baseline = res.plan;
      P.result = { mode: "plan", plan: res.plan, optimization: P.result.optimization };
      toast(res.already_saved ? "This exact plan was already saved." : `Saved as ${res.plan.plan_id}.`);
    } catch (error) { toast(error.message, "error"); }
  });
  renderResult();
}

export async function newTripView(ctx) {
  ctxRef = ctx;
  const meta = await ctx.ensureMeta();
  if (ctx.isCurrent && !ctx.isCurrent()) return;
  const prefill = ctx.state.prefill;
  if (prefill) { P.form = { ...DEFAULT_FORM, ...prefill, destination: prefill.destination || "" }; P.result = null; P.baseline = null; P.calculated = false; ctx.state.prefill = null; }
  mount(ctx.el, html`<div class="page-head"><div><h1>Plan a trip</h1>
    <p class="muted">Price a trip within Pakistan. Change anything and the estimate updates.</p></div></div>
    <div class="planner">${formPanel(meta)}<div id="trip-result" class="stack"></div></div>`);
  destinationHint();
  renderResult();
  if (prefill) calculate();

  applyHandler = (key) => {
    const plan = P.result.plan;
    writeForm(requestFromKey(key, plan, P.result.optimization));
    calculate();
    window.scrollTo({ top: 0, behavior: "smooth" });
  };
}

on("submit", "trip:calc", () => { clearTimeout(P.timer); calculate(); });
on("click", "trip:save", (btn) => save(btn));
on("click", "trip:discard", () => { if (P.baseline) { writeForm(P.baseline.request); calculate(); } });
on("click", "trip:choose", (btn) => { writeForm({ ...P.form, destination: btn.dataset.name }); calculate(); });
on("click", "trip:step", (btn) => {
  const input = document.getElementById(btn.dataset.field);
  const max = ctxRef.state.meta.limits[btn.dataset.field] || 50;
  input.value = Math.min(max, Math.max(1, (parseInt(input.value, 10) || 1) + Number(btn.dataset.delta)));
  input.dispatchEvent(new Event("input", { bubbles: true }));
});
on("input", "trip:changed", (form, event) => {
  const field = event.target;
  if (field.name === "budget") {                           // keep thousands separators while typing
    const caretDigits = digits(field.value.slice(0, field.selectionStart)).length;
    field.value = withCommas(field.value);
    let seen = 0, pos = 0;
    while (pos < field.value.length && seen < caretDigits) { if (/\d/.test(field.value[pos])) seen += 1; pos += 1; }
    field.setSelectionRange(pos, pos);
  }
  if (field.name === "days") {
    const nights = form.elements.nights;
    const days = parseInt(field.value, 10);
    if (days && parseInt(nights.value, 10) > days) nights.value = days;
  }
  if (field.name === "destination") destinationHint();
  if (P.calculated) { clearTimeout(P.timer); P.timer = setTimeout(calculate, 550); }
});
on("change", "trip:changed", (form, event) => {
  if (event.target.tagName === "SELECT" || event.target.type === "radio") { if (P.calculated) { clearTimeout(P.timer); P.timer = setTimeout(calculate, 150); } }
  if (event.target.name === "destination") destinationHint();
});

// ====================================================================== saved trips
export async function savedTripsView(ctx) {
  const { trips, warnings } = await api.get("/api/trips");
  if (ctx.isCurrent && !ctx.isCurrent()) return;
  mount(ctx.el, html`<div class="page-head"><div><h1>Saved trips</h1><p class="muted">Every plan you have confirmed, newest first.</p></div>
    <div class="actions"><a class="btn btn-primary" href="#/trips/new">${icon("plus")}Plan a trip</a></div></div>
    ${warnings.length ? html`<div class="callout warn">${icon("alert")}<span>${warnings.join(" ")}</span></div>` : ""}
    <section class="panel">${trips.length ? trips.map((t) => html`
      <div class="rowitem"><div><a class="title" href="#/trips/${t.plan_id}">${t.destination}</a>
        <div class="small muted num">${t.plan_id} · ${plural(t.travellers, "traveller")} · ${t.days}d / ${t.nights}n · saved ${dateLabel(t.confirmed_at)}</div></div>
        <div><div class="num"><b>${pkr(t.total)}</b> <span class="muted small">of ${pkr(t.request.budget)}</span></div>${statusPill(t.status)}</div>
        <div class="row-actions"><a class="btn btn-ghost btn-sm" href="#/trips/${t.plan_id}">View</a>
          <button class="btn btn-secondary btn-sm" data-action="trips:pdf" data-id="${t.plan_id}" data-busy="">${icon("download", "icon-sm")}PDF</button></div></div>`)
      : html`<div class="empty"><h3>No saved trips yet</h3><p>Price a trip and choose Save this plan to keep it here.</p><a class="btn btn-primary" href="#/trips/new">Plan a trip</a></div>`}</section>`);
}

export async function tripDetailView(ctx) {
  const [planId] = ctx.params;
  const { plan, optimization } = await api.get(`/api/trips/${planId}`);
  if (ctx.isCurrent && !ctx.isCurrent()) return;
  lastTab = "breakdown";
  const actions = html`<div class="action-bar"><button class="btn btn-primary" data-action="trip:pdf" data-id="${plan.plan_id}" data-busy="Creating PDF">${icon("download")}Create PDF report</button>
    <button class="btn btn-secondary" data-action="trip:similar">${icon("refresh")}Plan a similar trip</button>
    <span class="small muted">Saved ${dateLabel(plan.confirmed_at)}</span></div>`;
  mount(ctx.el, html`<p class="crumb"><a href="#/trips">${icon("back", "icon-sm")} Saved trips</a></p>
    <div class="page-head"><div><h1>${plan.destination}</h1><p class="muted">${plan.plan_id}</p></div></div>${planView(plan, optimization, { actions })}`);
  const prefill = (request) => { ctx.state.prefill = request; ctx.go("/trips/new"); };
  applyHandler = (key) => prefill(requestFromKey(key, plan, optimization));
  on("click", "trip:similar", () => prefill(plan.request));
}
