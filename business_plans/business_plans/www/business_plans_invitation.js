frappe.ready(() => {
  const root = document.getElementById("everdeed-business-invitation");
  const e = (value) => frappe.utils.escape_html(String(value ?? ""));
  const token = new URLSearchParams(window.location.search).get("token") || "";
  const showError = (message) => {
    root.innerHTML = `<div class="bp-kicker">EVERDEED BUSINESS PLANS</div><h2>This invitation needs attention.</h2><p>${e(message)}</p><p>Ask the business owner to send a new invitation if this link has expired or been cancelled.</p>`;
  };
  if (!token) {
    showError("The invitation link is incomplete.");
    return;
  }
  frappe.call({method: "business_plans.invitations.invitation_details", args: {token}}).then(({message: invite}) => {
    const redirect = window.location.pathname + window.location.search;
    const loginUrl = "/login?redirect-to=" + encodeURIComponent(redirect);
    const guest = frappe.session.user === "Guest";
    root.innerHTML = `<div class="bp-kicker">EVERDEED BUSINESS PLANS</div><h2>You’ve been invited to contribute.</h2><p><strong>${e(invite.inviter)}</strong> invited <strong>${e(invite.email)}</strong> to help with <strong>${e(invite.business)}</strong>.</p><div class="bp-invitation-role"><span>Your role</span><strong>${e(invite.role)}</strong><small>Invitation expires ${e(invite.expires_on)}.</small></div>${guest ? `<p>Sign in with the invited email address, or create an account if this site allows sign-up. If you already use this site, sign in with that account.</p><a class="btn btn-primary" href="${e(loginUrl)}">Sign in or create an account</a>` : `<p>Accepting creates the site access needed to open this workspace and adds you to this business. Your business role above controls your access to its planning records.</p><button type="button" class="btn btn-primary" data-accept>Accept invitation</button>`}`;
    root.querySelector("[data-accept]")?.addEventListener("click", async (event) => {
      const button = event.currentTarget;
      button.disabled = true;
      try {
        const result = await frappe.call({method: "business_plans.invitations.accept_invitation", type: "POST", args: {token}, freeze: true}).then((r) => r.message);
        root.innerHTML = `<div class="bp-kicker">YOU’RE CONNECTED</div><h2>Invitation accepted.</h2><p>You now have ${e(invite.role)} access to <strong>${e(result.business)}</strong>.</p><a class="btn btn-primary" href="/app/planning-desk">Open Planning Desk</a>`;
      } catch (error) {
        button.disabled = false;
        frappe.msgprint({title: "Could not accept invitation", message: e(error.message || "Sign in with the invited email address and try again."), indicator: "orange"});
      }
    });
  }).catch((error) => showError(error.message || "The invitation may have expired or been cancelled."));
});
