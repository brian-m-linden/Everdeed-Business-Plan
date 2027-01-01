frappe.pages["ai-setup"].on_page_load = function (wrapper) {
  const page = frappe.ui.make_app_page({ parent: wrapper, title: "AI Setup", single_column: true });
  page.set_title("AI Setup");
  const root = $(page.main).addClass("bp-ai-setup-page");
  const e = (value) => frappe.utils.escape_html(String(value ?? ""));
  const providerLabels = {
    openai: "OpenAI", anthropic: "Anthropic", gemini: "Google Gemini", azure: "Microsoft Azure OpenAI",
    mistral: "Mistral AI", openrouter: "OpenRouter", anythingllm: "AnythingLLM",
    compatible: "Self-hosted OpenAI-compatible", ollama: "Ollama",
  };
  const providerCodes = Object.fromEntries(Object.entries(providerLabels).map(([code, label]) => [label, code]));
  let currentData = null;
  const call = async (method, args = {}) => (await frappe.call({method: "business_plans.service." + method, args, freeze: true})).message;
  const load = async () => {
    try { render(await call("ai_setup_data")); }
    catch (error) { root.html(`<section class="bp-ai-setup"><div class="bp-ai-setup-card"><h2>AI settings need attention</h2><p>${e(error.message || "Ask a site administrator to review the AI configuration.")}</p></div></section>`); }
  };
  const connectionDialog = (existing = null) => {
    const providerOptions = Object.values(providerLabels);
    const existingIds = new Set((currentData?.connections || []).map((connection) => connection.id));
    let suggestedId = "everdeed-primary";
    for (let suffix = 2; existingIds.has(suggestedId); suffix += 1) suggestedId = `everdeed-provider-${suffix}`;
    const dialog = new frappe.ui.Dialog({
      title: existing ? "Update provider connection" : "Connect an AI provider",
      size: "large",
      fields: [
        {fieldname: "connection_id", label: "Connection name", fieldtype: "Data", reqd: 1, default: existing?.id || suggestedId, description: "A short name used inside this site."},
        {fieldname: "provider_type", label: "Provider", fieldtype: "Select", options: providerOptions.join("\n"), reqd: 1, default: providerLabels[existing?.type] || providerLabels.openai},
        {fieldname: "model", label: "Model name", fieldtype: "Data", default: existing?.model || "", depends_on: "eval:!['Microsoft Azure OpenAI','AnythingLLM'].includes(doc.provider_type)", description: "Copy the model identifier shown by your provider."},
        {fieldname: "endpoint", label: "Server URL", fieldtype: "Data", default: existing?.endpoint || "", depends_on: "eval:['Microsoft Azure OpenAI','AnythingLLM','Self-hosted OpenAI-compatible','Ollama'].includes(doc.provider_type)", description: "Custom server origins must be approved by the site operator."},
        {fieldname: "deployment", label: "Azure deployment name", fieldtype: "Data", default: existing?.deployment || "", depends_on: "eval:doc.provider_type=='Microsoft Azure OpenAI'"},
        {fieldname: "api_version", label: "Azure API version", fieldtype: "Data", default: existing?.api_version || "", depends_on: "eval:doc.provider_type=='Microsoft Azure OpenAI'"},
        {fieldname: "workspace_slug", label: "AnythingLLM workspace slug", fieldtype: "Data", default: existing?.workspace_slug || "", depends_on: "eval:doc.provider_type=='AnythingLLM'"},
        {fieldname: "api_key", label: existing?.has_credential ? "Replace API key (leave blank to keep current key)" : "API key", fieldtype: "Password", description: "Stored encrypted by Frappe. It is never shown again after saving."},
        {fieldname: "data_residency", label: "Reported processing location", fieldtype: "Select", options: "Not confirmed\nOn-site / self-hosted\nCanada (provider-operated)\nOutside Canada\nMultiple / varies", default: existing?.data_residency || "Not confirmed"},
        {fieldname: "retention_notice", label: "Provider retention and training", fieldtype: "Small Text", default: existing?.retention_notice || "Not confirmed", description: "Record what you have confirmed, or leave this as not confirmed."},
        {fieldname: "provider_terms_url", label: "Provider privacy information URL", fieldtype: "Data", default: existing?.provider_terms_url || ""},
        {fieldname: "operator_managed", label: "This destination is operated by our deployment team", fieldtype: "Check", default: existing?.operator_managed || 0},
        {fieldname: "make_default", label: "Use this as the default connection", fieldtype: "Check", default: existing ? existing.id === currentData?.default_provider : !currentData?.default_provider},
      ],
      primary_action_label: existing ? "Save connection" : "Connect provider",
      primary_action: async (values) => {
        try {
          values.provider_type = providerCodes[values.provider_type] || values.provider_type;
          const saved = await call("save_onboarding_ai", {values: JSON.stringify(values)});
          dialog.hide();
          frappe.show_alert({message: saved.is_default ? "Provider connection saved as the default." : "Provider connection saved.", indicator: "green"});
          await load();
        } catch (error) {
          frappe.msgprint({title: "Connection not saved", message: e(error.message || "Check the provider details and try again."), indicator: "orange"});
        }
      },
    });
    dialog.show();
  };
  const render = (data) => {
    currentData = data;
    const connected = data.connections || [];
    const defaultChoices = connected.map((c) => `<option value="${e(c.id)}" ${c.id === data.default_provider ? "selected" : ""}>${e(c.id)} · ${e(providerLabels[c.type] || c.type)} · ${e(c.model || "configured")}</option>`).join("");
    const routes = data.features.map((feature) => `<label class="bp-ai-route"><span>${e(feature.label)}</span><select data-ai-route="${e(feature.key)}"><option value="">Use default connection</option>${connected.map((c) => `<option value="${e(c.id)}" ${data.routes?.[feature.key]?.provider === c.id ? "selected" : ""}>${e(c.id)} · ${e(providerLabels[c.type] || c.type)}</option>`).join("")}</select></label>`).join("");
    const cards = connected.map((c) => `<article class="bp-ai-connection"><div><strong>${e(c.id)}</strong><span>${e(providerLabels[c.type] || c.type)}${c.model ? " · " + e(c.model) : ""}</span><small>${c.has_credential ? "Credential saved" : "No credential recorded"} · Processing location: ${e(c.data_residency || "Not confirmed")}</small></div><div><button type="button" class="btn btn-default btn-xs" data-ai-test="${e(c.id)}">Test connection</button><button type="button" class="btn btn-default btn-xs" data-ai-edit="${e(c.id)}">Edit</button></div></article>`).join("");
    if (!data.editable) {
      root.html(`<section class="bp-ai-setup"><header><div class="bp-kicker">SITE-MANAGED SETTINGS</div><h2>AI is managed by your site operator.</h2><p>Your administrator controls providers and credentials. This page shows the current settings without allowing local changes.</p></header><div class="bp-ai-setup-card"><p><strong>AI status:</strong> ${data.enabled ? "On" : "Off"}</p><p><strong>Default connection:</strong> ${e(data.default_provider || "Not configured")}</p>${cards || "<p>No provider connections were reported.</p>"}</div></section>`);
      return;
    }
    root.html(`<section class="bp-ai-setup"><header><div class="bp-kicker">OPTIONAL ASSISTANCE</div><h2>Set up AI in a few clear steps.</h2><p>Choose where requests go, test the connection, and decide which planning features use it. Your business information is still shared only when a feature tells you what it will send and you confirm.</p></header><section class="bp-ai-setup-card"><div class="bp-ai-toggle"><div><strong>AI assistance</strong><p>Turn this off at any time. Manual planning remains available.</p></div><label><input type="checkbox" data-ai-enabled ${data.enabled ? "checked" : ""}> Enable AI</label></div><div class="bp-ai-settings-grid"><label>Default connection<select data-ai-default><option value="">Choose a saved connection</option>${defaultChoices}</select></label><label>Request timeout in seconds<input type="number" min="1" max="300" data-ai-timeout value="${e(data.timeout_seconds)}"></label><label>Maximum response length<input type="number" min="64" max="32768" data-ai-tokens value="${e(data.max_tokens)}"></label></div><button type="button" class="btn btn-primary" data-ai-save>Save AI settings</button></section><section class="bp-ai-setup-card"><div class="bp-ai-section-heading"><div><h3>Provider connections</h3><p>Credentials are stored encrypted and never displayed after saving.</p></div><button type="button" class="btn btn-default" data-ai-add>Add a provider</button></div>${cards || '<div class="bp-ai-empty">No provider yet. Add one when you’re ready to use AI.</div>'}</section><details class="bp-ai-setup-card"><summary>Choose a different connection for specific features</summary><p>Most teams can use the default connection everywhere. Make a feature-specific choice only when you have a reason.</p><div class="bp-ai-routes">${routes}</div><button type="button" class="btn btn-default" data-ai-save>Save feature choices</button></details><details class="bp-ai-setup-card"><summary>Provider information and data handling</summary>${connected.map((c) => `<div class="bp-ai-privacy"><strong>${e(c.id)}</strong><p>${e(c.retention_notice || "Provider retention information is not confirmed.")}</p>${c.provider_terms_url ? `<a href="${e(c.provider_terms_url)}" target="_blank" rel="noopener">Review provider privacy information</a>` : ""}</div>`).join("") || '<p>No provider information to show yet.</p>'}</details><p class="bp-ai-footnote">Connection tests send a generic message only. They do not send a business plan, forecast or founder information.</p></section>`);
    root.find("[data-ai-add]").on("click", () => connectionDialog());
    root.find("[data-ai-edit]").on("click", function () { connectionDialog(connected.find((c) => c.id === this.dataset.aiEdit)); });
    root.find("[data-ai-test]").on("click", async function () {
      const id = this.dataset.aiTest;
      try {
        const result = await call("probe", {connection: id});
        frappe.msgprint({title: result?.error ? "Connection needs attention" : "Connection is ready", message: e(result?.error || result), indicator: result?.error ? "orange" : "green"});
      } catch (error) { frappe.msgprint({title: "Connection test failed", message: e(error.message || "Check the connection and try again."), indicator: "orange"}); }
    });
    root.find("[data-ai-save]").on("click", async function () {
      const routes = {};
      root.find("[data-ai-route]").each(function () { routes[this.dataset.aiRoute] = this.value; });
      try {
        await call("save_ai_preferences", {values: JSON.stringify({enabled: root.find("[data-ai-enabled]").is(":checked"), default_provider: root.find("[data-ai-default]").val(), timeout_seconds: root.find("[data-ai-timeout]").val(), max_tokens: root.find("[data-ai-tokens]").val(), routes})});
        frappe.show_alert({message: "AI settings saved.", indicator: "green"});
        await load();
      } catch (error) { frappe.msgprint({title: "Settings not saved", message: e(error.message || "Review the choices and try again."), indicator: "orange"}); }
    });
  };
  load();
};
