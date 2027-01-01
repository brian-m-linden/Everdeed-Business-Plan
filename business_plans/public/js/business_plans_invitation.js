frappe.pages["business-plans-invitation"].on_page_load = function (wrapper) {
  const page = frappe.ui.make_app_page({ parent: wrapper, title: "Business plan invitation", single_column: true });
  const root = $(page.main).addClass("bp-invitation-page");
  const escape = (value) => frappe.utils.escape_html(String(value ?? ""));
  const token = new URLSearchParams(window.location.search).get("token") || "";
  root.html('<div class="bp-invitation-card"><p>Checking your invitation…</p></div>');
  if (!token) {
    root.html('<div class="bp-invitation-card"><h2>Invitation link unavailable</h2><p>Open the full link from the invitation email, or ask the business owner to send another invitation.</p></div>');
    return;
  }
  frappe.call({method: "business_plans.invitations.invitation_details", args: {token}}).then((response) => {
    const invite = response.message;
    root.html(`<div class="bp-invitation-card"><div class="bp-kicker">EVERDEED BUSINESS PLANS</div><h2>You’ve been invited to contribute.</h2><p><strong>${escape(invite.inviter)}</strong> invited <strong>${escape(invite.email)}</strong> to help with <strong>${escape(invite.business)}</strong>.</p><div class="bp-invitation-role"><span>Your role</span><strong>${escape(invite.role)}</strong><small>Invitation expires ${escape(invite.expires_on)}.</small></div>${invite.already_signed_in ? '<button type="button" class="btn btn-primary" data-accept-invitation>Accept invitation</button><p class="text-muted">Acceptance will add this business to your planning workspace.</p>' : '<p>Sign in with the invited email address to accept. If you need an account on this site, contact the site administrator.</p><a class="btn btn-default" href="/login?redirect-to=' + encodeURIComponent(window.location.pathname + window.location.search) + '">Sign in</a>'}</div>`);
    root.find("[data-accept-invitation]").on("click", async () => {
      const button = root.find("[data-accept-invitation]").prop("disabled", true);
      try {
        const result = await frappe.call({method: "business_plans.invitations.accept_invitation", type: "POST", args: {token}, freeze: true}).then((r) => r.message);
        root.html(`<div class="bp-invitation-card"><div class="bp-kicker">YOU’RE CONNECTED</div><h2>Invitation accepted.</h2><p>You now have ${escape(result.role || invite.role)} access to <strong>${escape(result.business)}</strong>.</p><a class="btn btn-primary" href="/app/planning-desk">Open Planning Desk</a></div>`);
      } catch (error) {
        button.prop("disabled", false);
        frappe.msgprint({title: "Could not accept invitation", message: escape(error.message || "Check that you are signed in with the invited email address."), indicator: "orange"});
      }
    });
  }).catch((error) => {
    root.html(`<div class="bp-invitation-card"><h2>This invitation needs attention.</h2><p>${escape(error.message || "The invitation may have expired or been cancelled.")}</p></div>`);
  });
};
