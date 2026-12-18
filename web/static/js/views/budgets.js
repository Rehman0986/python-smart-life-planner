// Monthly budgets: list, create, and the detail page with categories, expenses and PDF.

import { api } from "../api.js";
import { html, mount, icon, on, pkr, monthLabel, dateLabel, toast, withBusy, confirmDialog, openModal, closeModal,
  formData, showFormError, todayISO, currentMonth } from "../ui.js";

let B = null;            // the budget on screen
let filter = "";         // expense category filter
let ctxRef = null;

const base = () => `/api/budgets/${B.month}/${B.type}`;
const monthBounds = (month) => { const [y, m] = month.split("-").map(Number); return [`${month}-01`, `${month}-${String(new Date(y, m, 0).getDate()).padStart(2, "0")}`]; };

function statusFor(b) {
  if (b.overspent) return html`<span class="pill bad">Overspent</span>`;
  if (b.confirmed) return html`<span class="pill ok">Confirmed</span>`;
  return html`<span class="pill">Draft</span>`;
}
const usedPercent = (spent, total) => (total > 0 ? Math.min(100, (spent / total) * 100) : spent > 0 ? 100 : 0);

// ====================================================================== list
function createModal(types) {
  openModal(html`<h2>New monthly budget</h2><p class="lede">Choose the month, the type and how much you have available.</p>
    <form data-submit="budget:create" novalidate><div id="modal-error"></div>
      <div class="field"><span class="legend">Type</span><div class="segmented" role="radiogroup">
        ${types.map((t, i) => html`<label><input type="radio" name="type" value="${t.key}" ${i === 0 ? "checked" : ""}>${t.label}</label>`)}</div></div>
      <div class="row2"><div class="field"><label for="month">Month</label><input class="input" type="month" id="month" name="month" value="${currentMonth()}" required></div>
        <div class="field"><label for="total">Total available</label><div class="input-group"><span class="prefix">PKR</span>
          <input class="input num" id="total" name="total_available" inputmode="decimal" placeholder="100,000" required autofocus></div></div></div>
      <p class="hint">Default categories are added for the type you pick. You can rename or change them afterwards.</p>
      <div class="modal-actions"><button type="button" class="btn btn-secondary" data-action="modal:close">Cancel</button>
        <button class="btn btn-primary" type="submit" data-busy="Creating">Create budget</button></div></form>`, { label: "New budget" });
}

export async function budgetsView(ctx) {
  ctxRef = ctx;
  const [{ budgets, warnings }, meta] = await Promise.all([api.get("/api/budgets"), ctx.ensureMeta()]);
  if (ctx.isCurrent && !ctx.isCurrent()) return;
  mount(ctx.el, html`<div class="page-head"><div><h1>Budgets</h1><p class="muted">Plan each month, record what you spend and see what is left.</p></div>
    <div class="actions"><button class="btn btn-primary" data-action="budget:new">${icon("plus")}New budget</button></div></div>
    ${warnings.length ? html`<div class="callout warn">${icon("alert")}<span>${warnings.join(" ")}</span></div>` : ""}
    <section class="panel">${budgets.length ? budgets.map((b) => html`
      <a class="rowitem" href="#/budgets/${b.month}/${b.type}"><div><div class="title">${monthLabel(b.month)}</div><div class="small muted">${b.type_label} · ${b.expense_count} expense${b.expense_count === 1 ? "" : "s"}</div></div>
        <div><div class="meter ${b.overspent ? "bad" : usedPercent(b.total_actual, b.total_available) > 85 ? "warn" : ""}"><i data-w="${usedPercent(b.total_actual, b.total_available).toFixed(1)}"></i></div>
          <div class="small muted num">${pkr(b.total_actual)} spent of ${pkr(b.total_available)}</div></div>
        <div class="right"><div class="num ${b.remaining < 0 ? "delta-up" : ""}"><b>${pkr(b.remaining)}</b></div>${statusFor(b)}</div></a>`)
      : html`<div class="empty"><h3>No budgets yet</h3><p>Create your first monthly budget to start tracking planned and actual spending.</p>
        <button class="btn btn-primary" data-action="budget:new">${icon("plus")}New budget</button></div>`}</section>`);
  on("click", "budget:new", () => createModal(meta.budget_types));
  if (ctx.state.flags.newBudget) { ctx.state.flags.newBudget = false; createModal(meta.budget_types); }
}

on("submit", "budget:create", async (form) => {
  const box = document.getElementById("modal-error");
  showFormError(box, "");
  const d = formData(form);
  await withBusy(form.querySelector("button[type=submit]"), async () => {
    try {
      const { budget } = await api.post("/api/budgets", { type: d.type, month: d.month, total_available: d.total_available });
      closeModal(); toast(`${monthLabel(budget.month)} budget created.`);
      ctxRef.go(`/budgets/${budget.month}/${budget.type}`);
    } catch (error) { showFormError(box, error.message); }
  });
});

// ====================================================================== detail
function summary() {
  const used = usedPercent(B.total_actual, B.total_available);
  return html`<section class="panel budget-summary"><div class="kv">
      <div><div class="label">Available</div><div class="value num">${pkr(B.total_available)}</div></div>
      <div><div class="label">Planned</div><div class="value num">${pkr(B.total_planned)}</div></div>
      <div><div class="label">Spent</div><div class="value num">${pkr(B.total_actual)}</div></div>
      <div><div class="label">Remaining</div><div class="value num ${B.remaining < 0 ? "bad" : "ok"}">${pkr(B.remaining)}</div></div>
      <div><div class="label">Saved</div><div class="value num">${B.savings_percentage}%</div></div></div>
    <div class="meter ${B.overspent ? "bad" : used > 85 ? "warn" : ""}" role="progressbar" aria-label="Share of the available amount spent" aria-valuenow="${Math.round(used)}" aria-valuemin="0" aria-valuemax="100"><i data-w="${used.toFixed(1)}"></i></div></section>`;
}

function alerts() {
  const out = [];
  if (B.overspent) out.push(html`<div class="callout bad">${icon("alert")}<span>Spending is ${pkr(-B.remaining)} more than the amount available this month.</span></div>`);
  const over = B.categories.filter((c) => c.overspent);
  if (over.length) out.push(html`<div class="callout warn">${icon("alert")}<span>Over the planned amount: ${over.map((c) => `${c.name} by ${pkr(c.actual - c.planned)}`).join(", ")}.</span></div>`);
  if (B.unallocated > 0) out.push(html`<div class="callout info">${icon("info")}<span>${pkr(B.unallocated)} is not planned for any category yet.</span></div>`);
  return out;
}

function categoriesPanel() {
  return html`<section class="panel"><div class="panel-head"><h2>Categories</h2><button class="btn btn-secondary btn-sm" data-action="cat:add">${icon("plus", "icon-sm")}Add category</button></div>
    <div class="table-wrap"><table><thead><tr><th>Category</th><th class="right">Planned</th><th class="right">Spent</th><th class="right">Difference</th><th>Progress</th><th><span class="sr-only">Actions</span></th></tr></thead><tbody>
    ${B.categories.map((c) => {
      const pct = usedPercent(c.actual, c.planned);
      return html`<tr><td><span class="cat-name">${c.name}</span> ${c.is_savings ? html`<span class="pill info">Savings</span>` : ""}</td>
        <td class="right num">${pkr(c.planned)}</td><td class="right num">${pkr(c.actual)}</td>
        <td class="right num ${c.overspent ? "delta-up" : ""}">${c.overspent ? (c.planned === 0 ? "Not planned" : `Over by ${pkr(c.actual - c.planned)}`) : `${pkr(c.difference)} left`}</td>
        <td class="cat-meter"><div class="meter ${c.overspent ? "bad" : pct > 85 ? "warn" : ""}"><i data-w="${pct.toFixed(1)}"></i></div></td>
        <td><div class="row-actions"><button class="icon-btn" data-action="cat:edit" data-name="${c.name}" aria-label="Edit ${c.name}">${icon("edit")}</button>
          <button class="icon-btn danger" data-action="cat:delete" data-name="${c.name}" aria-label="Remove ${c.name}">${icon("trash")}</button></div></td></tr>`;
    })}</tbody></table></div></section>`;
}

function expensesPanel() {
  const list = B.expenses.filter((e) => !filter || e.category === filter);
  return html`<section class="panel"><div class="panel-head"><h2>Expenses</h2><div class="actions">
      <label class="sr-only" for="exp-filter">Filter by category</label>
      <select class="select" id="exp-filter" data-change="exp:filter"><option value="">All categories</option>
        ${B.categories.map((c) => html`<option value="${c.name}" ${c.name === filter ? "selected" : ""}>${c.name}</option>`)}</select>
      <button class="btn btn-primary btn-sm" data-action="exp:add">${icon("plus", "icon-sm")}Add expense</button></div></div>
    ${list.length ? html`<div class="table-wrap"><table><thead><tr><th>Date</th><th>Description</th><th>Category</th><th class="right">Amount</th><th><span class="sr-only">Actions</span></th></tr></thead><tbody>
      ${list.map((e) => html`<tr><td class="num">${dateLabel(e.date)}</td><td>${e.description} <span class="small muted">${e.id}</span></td><td>${e.category}</td><td class="right num">${pkr(e.amount, { decimals: true })}</td>
        <td><div class="row-actions"><button class="icon-btn" data-action="exp:edit" data-id="${e.id}" aria-label="Edit ${e.description}">${icon("edit")}</button>
          <button class="icon-btn danger" data-action="exp:delete" data-id="${e.id}" aria-label="Delete ${e.description}">${icon("trash")}</button></div></td></tr>`)}</tbody></table></div>`
      : html`<div class="empty"><h3>${filter ? "No expenses in this category" : "No expenses recorded"}</h3><p>Add what you spend as it happens so planned and actual stay comparable.</p></div>`}</section>`;
}

function draw() {
  mount(ctxRef.el, html`<p class="crumb"><a href="#/budgets">${icon("back", "icon-sm")} Budgets</a></p>
    <div class="page-head"><div><h1>${monthLabel(B.month)}</h1><p class="muted">${B.type_label} · ${statusFor(B)}${B.confirmed ? ` · confirmed ${dateLabel(B.confirmed_at)}` : ""}</p></div>
      <div class="actions">
        ${B.confirmed ? html`<button class="btn btn-secondary" data-action="budget:pdf" data-busy="Finding PDF">${icon("download")}Download PDF</button>`
          : html`<button class="btn btn-primary" data-action="budget:confirm" data-busy="Creating PDF">${icon("check")}Confirm and create PDF</button>`}
        <button class="btn btn-danger" data-action="budget:delete">${icon("trash")}Delete</button></div></div>
    ${alerts()}${summary()}<div class="stack">${categoriesPanel()}${expensesPanel()}</div>`);
}

export async function budgetDetailView(ctx) {
  ctxRef = ctx; filter = "";
  const [month, type] = ctx.params;
  ({ budget: B } = await api.get(`/api/budgets/${month}/${type}`));
  if (ctx.isCurrent && !ctx.isCurrent()) return;
  draw();
}

// ---- helpers that keep the screen in sync with what the server returns
async function mutate(job, { modal = false, success } = {}) {
  const box = modal ? document.getElementById("modal-error") : null;
  try {
    const res = await job();
    B = res.budget || B;
    if (modal) closeModal();
    if (success) toast(success);
    draw();
    return res;
  } catch (error) {
    if (box) showFormError(box, error.message); else toast(error.message, "error");
    return null;
  }
}

function categoryModal(existing) {
  openModal(html`<h2>${existing ? "Edit category" : "Add category"}</h2>
    <p class="lede">${existing ? "Rename it or change how much you plan to spend." : "Add a category and, if you like, a planned amount."}</p>
    <form data-submit="cat:save" data-old="${existing?.name || ""}" novalidate><div id="modal-error"></div>
      <div class="field"><label for="cat-name">Name</label><input class="input" id="cat-name" name="name" maxlength="40" value="${existing?.name || ""}" required autofocus></div>
      <div class="field"><label for="cat-planned">Planned amount</label><div class="input-group"><span class="prefix">PKR</span>
        <input class="input num" id="cat-planned" name="planned" inputmode="decimal" value="${existing ? existing.planned : ""}" placeholder="0"></div>
        <span class="hint">${pkr(B.unallocated + (existing ? existing.planned : 0))} is still unplanned.</span></div>
      <div class="modal-actions"><button type="button" class="btn btn-secondary" data-action="modal:close">Cancel</button>
        <button class="btn btn-primary" type="submit" data-busy="Saving">${existing ? "Save changes" : "Add category"}</button></div></form>`, { label: "Category" });
}

function expenseModal(existing) {
  const [min, max] = monthBounds(B.month);
  const today = todayISO();
  const date = existing?.date || (today >= min && today <= max ? today : min);
  openModal(html`<h2>${existing ? "Edit expense" : "Add expense"}</h2>
    <form data-submit="exp:save" data-id="${existing?.id || ""}" novalidate><div id="modal-error"></div>
      <div class="field"><label for="exp-cat">Category</label><select class="select" id="exp-cat" name="category">
        ${B.categories.map((c) => html`<option value="${c.name}" ${(existing?.category || filter) === c.name ? "selected" : ""}>${c.name}</option>`)}</select></div>
      <div class="field"><label for="exp-desc">Description</label><input class="input" id="exp-desc" name="description" maxlength="100" value="${existing?.description || ""}" required autofocus></div>
      <div class="row2"><div class="field"><label for="exp-amount">Amount</label><div class="input-group"><span class="prefix">PKR</span>
          <input class="input num" id="exp-amount" name="amount" inputmode="decimal" value="${existing ? existing.amount : ""}" required></div></div>
        <div class="field"><label for="exp-date">Date</label><input class="input" id="exp-date" type="date" name="date" min="${min}" max="${max}" value="${date}" required></div></div>
      <div class="modal-actions"><button type="button" class="btn btn-secondary" data-action="modal:close">Cancel</button>
        <button class="btn btn-primary" type="submit" data-busy="Saving">${existing ? "Save changes" : "Add expense"}</button></div></form>`, { label: "Expense" });
}

on("click", "cat:add", () => categoryModal(null));
on("click", "cat:edit", (b) => categoryModal(B.categories.find((c) => c.name === b.dataset.name)));
on("submit", "cat:save", (form) => withBusy(form.querySelector("button[type=submit]"), async () => {
  const d = formData(form), old = form.dataset.old;
  await mutate(() => old
    ? api.patch(`${base()}/categories?name=${encodeURIComponent(old)}`, { planned: d.planned || 0, ...(d.name.trim() !== old ? { new_name: d.name } : {}) })
    : api.post(`${base()}/categories`, { name: d.name, planned: d.planned || 0 }), { modal: true, success: old ? "Category updated." : "Category added." });
}));
on("click", "cat:delete", async (b) => {
  const name = b.dataset.name;
  if (await confirmDialog({ title: `Remove ${name}?`, message: "A category with expenses cannot be removed. Move or delete its expenses first.", confirmLabel: "Remove", danger: true }))
    mutate(() => api.del(`${base()}/categories?name=${encodeURIComponent(name)}`), { success: "Category removed." });
});

on("click", "exp:add", () => expenseModal(null));
on("click", "exp:edit", (b) => expenseModal(B.expenses.find((e) => e.id === b.dataset.id)));
on("submit", "exp:save", (form) => withBusy(form.querySelector("button[type=submit]"), async () => {
  const d = formData(form), id = form.dataset.id;
  await mutate(() => id ? api.patch(`${base()}/expenses/${id}`, d) : api.post(`${base()}/expenses`, d), { modal: true, success: id ? "Expense updated." : "Expense added." });
}));
on("click", "exp:delete", async (b) => {
  const e = B.expenses.find((x) => x.id === b.dataset.id);
  if (await confirmDialog({ title: "Delete this expense?", message: `${e.description} (${pkr(e.amount, { decimals: true })}) will be removed.`, confirmLabel: "Delete", danger: true }))
    mutate(() => api.del(`${base()}/expenses/${e.id}`), { success: "Expense deleted." });
});
on("change", "exp:filter", (select) => { filter = select.value; draw(); document.getElementById("exp-filter")?.focus(); });

on("click", "budget:confirm", async (btn) => {
  const ok = await confirmDialog({ title: `Confirm ${monthLabel(B.month)}?`, confirmLabel: "Confirm and create PDF",
    message: "This creates the PDF report. If you change anything later, the budget goes back to draft and needs confirming again." });
  if (!ok) return;
  await withBusy(btn, async () => {
    const res = await mutate(() => api.post(`${base()}/confirm`), { success: "Budget confirmed. PDF report created." });
    if (res) { const a = document.createElement("a"); a.href = `/api/reports/${res.report.report_id}/download`; a.click(); }
  });
});
on("click", "budget:pdf", async (btn) => {
  await withBusy(btn, async () => {
    try {
      const { reports } = await api.get("/api/reports");
      const match = reports.find((r) => r.kind === "budget" && r.title.endsWith(B.month) && r.exists);
      if (!match) return toast("No PDF found for this month. Edit and confirm the budget again to create one.", "error");
      const a = document.createElement("a"); a.href = `/api/reports/${match.report_id}/download`; a.click();
    } catch (error) { toast(error.message, "error"); }
  });
});
on("click", "budget:delete", async () => {
  if (!(await confirmDialog({ title: `Delete ${monthLabel(B.month)}?`, danger: true, confirmLabel: "Delete budget",
    message: `The ${B.type_label} budget and its ${B.expense_count} expense(s) will be removed. Reports you already created are kept.` }))) return;
  try { await api.del(base()); toast("Budget deleted."); ctxRef.go("/budgets"); } catch (error) { toast(error.message, "error"); }
});
