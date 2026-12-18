// Sign in and create account, shown full page (no app shell).

import { api, setCsrf } from "../api.js";
import { html, mount, icon, logoMark, on, withBusy, formData, showFormError, budgetLine, pkr } from "../ui.js";

// A real plan from the cost engine (Lahore to Murree, 4 travellers, 4 days, 3 nights, Standard).
const EXAMPLE = {
  total: 137170, budget: 150000, perPerson: 34293,
  lines: [
    { key: "transportation", label: "Transport", amount: 11500 }, { key: "accommodation", label: "Stay", amount: 54000 },
    { key: "food", label: "Food", amount: 40000 }, { key: "activities", label: "Activities", amount: 12800 },
    { key: "miscellaneous", label: "Extras", amount: 6400 }, { key: "emergency", label: "Emergency", amount: 12470 },
  ],
};

function layout(inner, mode) {
  return html`
  <div class="auth">
    <section class="auth-side" aria-label="About Smart Life Planner">
      <a class="brand" href="#/login">${logoMark}<span>Smart Life Planner</span></a>
      <div>
        <h1>Know what a trip will cost before you book it.</h1>
        <p class="lede">Price trips across Pakistan, see exactly what to change when you are over budget, and keep your monthly spending in one place.</p>
      </div>
      <div class="demo">
        <div class="top"><b>Murree, 4 travellers, 4 days</b><span class="pill ok">Within Budget</span></div>
        <div class="small muted">Example plan from Lahore, Standard category</div>
        ${budgetLine({ lines: EXAMPLE.lines, total: EXAMPLE.total, budget: EXAMPLE.budget })}
        <div class="foot"><span><b class="num">${pkr(EXAMPLE.budget - EXAMPLE.total)}</b> left</span><span class="muted num">${pkr(EXAMPLE.perPerson)} per person</span></div>
      </div>
      <ul class="auth-points">
        <li>${icon("check")}<span>Every alternative is recalculated and checked against your budget.</span></li>
        <li>${icon("check")}<span>Save a plan, then download it as a PDF report.</span></li>
        <li>${icon("check")}<span>Planned against actual spending for every month.</span></li>
      </ul>
    </section>
    <section class="auth-main">
      <div class="auth-card">
        <a class="brand auth-top" href="#/login">${logoMark}<span>Smart Life Planner</span></a>
        ${inner}
      </div>
    </section>
  </div>`;
}

const passwordField = (id, label, autocomplete) => html`
  <div class="field"><label for="${id}">${label}</label>
    <div class="input-group">
      <input class="input" id="${id}" name="${id}" type="password" autocomplete="${autocomplete}" required>
      <button type="button" class="btn btn-ghost btn-sm suffix-btn" data-action="auth:toggle" data-for="${id}" aria-label="Show password">${icon("eye")}</button>
    </div></div>`;

on("click", "auth:toggle", (btn) => {
  const input = document.getElementById(btn.dataset.for);
  const show = input.type === "password";
  input.type = show ? "text" : "password";
  mount(btn, icon(show ? "eyeoff" : "eye"));
  btn.setAttribute("aria-label", show ? "Hide password" : "Show password");
});

export function loginView(ctx) {
  mount(ctx.el, layout(html`
    <h2>Sign in</h2><p class="muted">Welcome back. Pick up where you left off.</p>
    <form data-submit="auth:login" novalidate>
      <div id="auth-error"></div>
      <div class="field"><label for="email">Email</label><input class="input" id="email" name="email" type="email" autocomplete="email" required autofocus></div>
      ${passwordField("password", "Password", "current-password")}
      <div class="field"><label class="check"><input type="checkbox" name="remember" checked> Keep me signed in on this device</label></div>
      <button class="btn btn-primary btn-lg btn-block" type="submit" data-busy="Signing in">Sign in</button>
    </form>
    <p class="auth-foot muted">New here? <a href="#/register">Create an account</a></p>`));

  on("submit", "auth:login", async (form) => {
    const box = document.getElementById("auth-error");
    showFormError(box, "");
    const data = formData(form);
    if (!data.email || !data.password) return showFormError(box, "Enter your email and password.");
    await withBusy(form.querySelector("button[type=submit]"), async () => {
      try {
        const res = await api.post("/api/auth/login", { email: data.email, password: data.password, remember: !!data.remember });
        setCsrf(res.csrf);
        ctx.onAuthed(res.user);
      } catch (error) { showFormError(box, error.message); }
    });
  });
}

const RULES = [
  { id: "len", text: "At least 8 characters", test: (p) => p.length >= 8 },
  { id: "mix", text: "A letter and a number or symbol", test: (p) => /[A-Za-z]/.test(p) && /[^A-Za-z]/.test(p) },
];

export function registerView(ctx) {
  mount(ctx.el, layout(html`
    <h2>Create your account</h2><p class="muted">Your trips, budgets and reports stay private to you.</p>
    <form data-submit="auth:register" data-input="auth:rules" novalidate>
      <div id="auth-error"></div>
      <div class="field"><label for="name">Full name</label><input class="input" id="name" name="name" autocomplete="name" maxlength="60" required autofocus></div>
      <div class="field"><label for="email">Email</label><input class="input" id="email" name="email" type="email" autocomplete="email" required></div>
      ${passwordField("password", "Password", "new-password")}
      <ul class="rules" id="rules" aria-live="polite">${RULES.map((r) => html`<li id="rule-${r.id}">${r.text}</li>`)}</ul>
      ${passwordField("confirm", "Confirm password", "new-password")}
      <button class="btn btn-primary btn-lg btn-block" type="submit" data-busy="Creating account">Create account</button>
    </form>
    <p class="auth-foot muted">Already have an account? <a href="#/login">Sign in</a></p>`));

  on("input", "auth:rules", (form) => {
    const value = form.elements.password.value;
    RULES.forEach((r) => document.getElementById(`rule-${r.id}`).classList.toggle("met", r.test(value)));
  });

  on("submit", "auth:register", async (form) => {
    const box = document.getElementById("auth-error");
    showFormError(box, "");
    const d = formData(form);
    if (!d.name?.trim() || !d.email?.trim()) return showFormError(box, "Enter your name and email.");
    if (!RULES.every((r) => r.test(d.password))) return showFormError(box, "Choose a password that meets both rules below the field.");
    if (d.password !== d.confirm) return showFormError(box, "The two passwords do not match.");
    await withBusy(form.querySelector("button[type=submit]"), async () => {
      try {
        const res = await api.post("/api/auth/register", { name: d.name, email: d.email, password: d.password });
        setCsrf(res.csrf);
        ctx.onAuthed(res.user);
      } catch (error) { showFormError(box, error.message); }
    });
  });
}
