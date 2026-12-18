// Account: profile, password and developer details.

import { api } from "../api.js";
import { html, mount, icon, on, toast, withBusy, formData, showFormError, dateLabel } from "../ui.js";

export async function accountView(ctx) {
  const { developer } = await api.get("/api/developer").catch(() => ({ developer: null }));
  if (ctx.isCurrent && !ctx.isCurrent()) return;
  const u = ctx.state.user;
  mount(ctx.el, html`<div class="page-head"><div><h1>Account</h1><p class="muted">Member since ${dateLabel(u.created_at)}.</p></div>
    <div class="actions"><button class="btn btn-secondary" data-action="auth:logout">${icon("logout")}Sign out</button></div></div>
    <div class="dash-grid"><div class="stack">
      <section class="panel"><div class="panel-head"><h2>Profile</h2></div>
        <form data-submit="account:profile" novalidate><div id="profile-error"></div>
          <div class="field"><label for="p-name">Full name</label><input class="input" id="p-name" name="name" maxlength="60" value="${u.name}" required></div>
          <div class="field"><label for="p-email">Email</label><input class="input" id="p-email" value="${u.email}" disabled><span class="hint">Your email is your sign-in name and cannot be changed here.</span></div>
          <button class="btn btn-primary" type="submit" data-busy="Saving">Save profile</button></form></section>
      <section class="panel"><div class="panel-head"><h2>Change password</h2></div>
        <form data-submit="account:password" novalidate><div id="password-error"></div>
          <div class="field"><label for="cur">Current password</label><input class="input" id="cur" name="current_password" type="password" autocomplete="current-password" required></div>
          <div class="field"><label for="new">New password</label><input class="input" id="new" name="new_password" type="password" autocomplete="new-password" required>
            <span class="hint">At least 8 characters, with a letter and a number or symbol.</span></div>
          <button class="btn btn-primary" type="submit" data-busy="Updating">Update password</button></form></section></div>
      <div class="stack"><section class="panel"><div class="panel-head"><h2>About this app</h2></div>
        <p class="muted">Every PDF report carries the developer details below in its footer. Trip costs are estimates for planning, not market prices.</p>
        ${developer ? html`<dl class="devinfo small"><dt class="muted">Developer</dt><dd>${developer.developer_name}</dd>
          <dt class="muted">GitHub</dt><dd>@${developer.github_username}</dd><dt class="muted">Email</dt><dd>${developer.email}</dd></dl>` : html`<p class="small muted">Developer details are not configured. Edit config/developer.json.</p>`}
      </section></div></div>`);

  on("submit", "account:profile", (form) => withBusy(form.querySelector("button[type=submit]"), async () => {
    const box = document.getElementById("profile-error");
    showFormError(box, "");
    try {
      const { user } = await api.patch("/api/auth/profile", formData(form));
      ctx.state.user = user; toast("Profile saved.");
      document.querySelector(".who b").textContent = user.name;
      document.querySelector(".avatar").textContent = user.name.trim().charAt(0).toUpperCase();
    } catch (error) { showFormError(box, error.message); }
  }));

  on("submit", "account:password", (form) => withBusy(form.querySelector("button[type=submit]"), async () => {
    const box = document.getElementById("password-error");
    showFormError(box, "");
    try { await api.post("/api/auth/password", formData(form)); form.reset(); toast("Password updated."); }
    catch (error) { showFormError(box, error.message); }
  }));
}
