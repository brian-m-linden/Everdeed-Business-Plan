(() => {
  const e = (x) => frappe.utils.escape_html(String(x ?? ""));
  const pretty = (x) =>
    e(
      String(x)
        .replaceAll("_", " ")
        .replace(/^./, (s) => s.toUpperCase()),
    );
  const val = (x) =>
    x == null
      ? "—"
      : typeof x === "object"
        ? e(JSON.stringify(x))
        : x !== "" && Number.isFinite(Number(x))
          ? Number(x).toLocaleString(undefined, { maximumFractionDigits: 2 })
          : e(x);
  const api = async (method, args = {}) =>
    (
      await frappe.call({
        method: "business_plans.planning." + method,
        args,
        freeze: true,
      })
    ).message;
  const field = (
    name,
    label,
    type = "Data",
    options,
    initial,
    required = false,
  ) => ({
    fieldname: name,
    label,
    fieldtype: type,
    options,
    default: initial,
    reqd: +required,
  });
  const pick = (k, label, list, initial) =>
    field(k, label, "Select", list.join("\n"), initial ?? list[0], true);
  const ask = (title, fields, fn, action = "Continue") =>
    frappe.prompt(fields, fn, title, action);
  const details = (x) =>
    '<pre style="max-height:46vh;white-space:pre-wrap">' +
    e(JSON.stringify(x, null, 2)) +
    "</pre>";
  const acknowledgeAIData = async (info, action) => {
    const acknowledgements =
      (frappe.business_plans_ai_ack ??= new Set());
    if (acknowledgements.has(info.policy_signature)) return action();
    const fields = (info.selected_fields || []).map(e).join(", ") || "none";
    const location = info.data_residency || "Not confirmed";
    const retention = info.retention_notice || "Not confirmed";
    const content = [
      "your instructions and selected plan fields: " + fields,
      info.feature === "Assumptions" ? "financial assumption drivers" : "",
      info.include_finance ? "financial summary, scenarios and variances" : "",
    ]
      .filter(Boolean)
      .map(e)
      .join("<br>");
    frappe.confirm(
      '<p><strong>This request sends the following information to the configured AI destination:</strong><br>' +
        content +
        "</p><p><strong>Provider:</strong> " +
        e(info.provider) +
        " · " +
        e(info.connection) +
        " · " +
        e(info.model) +
        "<br><strong>Destination:</strong> " +
        e(info.destination) +
        "<br><strong>Administrator-reported processing location:</strong> " +
        e(location) +
        (location === "Not confirmed" ? " (may be outside Canada)" : "") +
        "<br><strong>Provider retention notice:</strong> " +
        e(retention) +
        "<br><strong>Operator-managed destination:</strong> " +
        (info.operator_managed ? "Yes" : "No / not confirmed") +
        (info.provider_terms_url
          ? "<br><strong>Provider terms:</strong> " + e(info.provider_terms_url)
          : "") +
        "</p><p>Location and retention details are supplied by the administrator and are not verified by this app. Continue?</p>",
      async () => {
        acknowledgements.add(info.policy_signature);
        await action();
      },
    );
  };
  const table = (rows, keys = Object.keys(rows[0] || {})) =>
    rows.length
      ? '<div class="bp-scroll"><table><thead><tr>' +
        keys.map((k) => "<th>" + pretty(k) + "</th>").join("") +
        "</tr></thead><tbody>" +
        rows
          .map(
            (r) =>
              "<tr>" +
              keys.map((k) => "<td>" + val(r[k]) + "</td>").join("") +
              "</tr>",
          )
          .join("") +
        "</tbody></table></div>"
      : '<p class="text-muted">No entries yet.</p>';
  const button = (name, text, primary = false) =>
    '<button type="button" class="btn btn-sm ' +
    (primary ? "btn-primary" : "btn-default") +
    '" data-bp="' +
    e(name) +
    '">' +
    e(text) +
    "</button>";
  const select = (id, options, selected) =>
    '<select class="form-control" style="width:auto;max-width:100%" data-pick="' +
    id +
    '">' +
    options
      .map(
        ([k, title]) =>
          '<option value="' +
          e(k) +
          '" ' +
          (k === selected ? "selected" : "") +
          ">" +
          e(title) +
          "</option>",
      )
      .join("") +
    "</select>";
  const style = `<style>.bp{padding:8px 0 32px}.bp .bar{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:12px 0}.bp .stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:10px;margin:22px 0}.bp .stat{border-top:3px solid #14776d;padding:14px;background:var(--subtle-fg);border-radius:5px}.bp .stat strong{display:block;font-size:20px;margin-top:5px;font-variant-numeric:tabular-nums}.bp .warn{border-color:#c46039}.bp .bp-scroll{max-height:55vh;overflow:auto;margin:12px 0 20px}.bp table{font-variant-numeric:tabular-nums;font-size:13px;width:100%;white-space:nowrap;border-collapse:separate;border-spacing:0}.bp td,.bp th{padding:8px 12px;text-align:right;border-bottom:1px solid var(--border-color)}.bp th{position:sticky;top:0;background:var(--subtle-fg);z-index:2}.bp td:first-child,.bp th:first-child{text-align:left;position:sticky;left:0;background:var(--card-bg);z-index:1}.bp th:first-child{z-index:3}.bp input{width:105px;text-align:right;border:1px solid var(--border-color);border-radius:4px;background:var(--control-bg);padding:5px}.bp h4{margin-top:24px}.bp details{padding:9px;border-bottom:1px solid var(--border-color)}.bp summary{cursor:pointer}.bp .tabs{border-bottom:1px solid var(--border-color);padding-bottom:10px}</style>`;
  const kinds =
    "revenue direct expenses payroll purchases consumption capex disposal proceeds draw repayment credit_draw credit_payment contribution distribution interest tax depreciation".split(
      " ",
    );

  function ratios(r, prior, budget) {
    const pct = (a, b, factor = 100) =>
      b == null || +b === 0 ? null : (factor * a) / b;
    return {
      period: r.period,
      sales: r.revenue,
      growth_pct: prior ? pct(r.revenue - prior.revenue, prior.revenue) : null,
      budget_pct: pct(r.revenue, budget?.revenue),
      gross_pct: r.margin,
      net_pct: pct(r.net_income, r.revenue),
      cash: r.cash,
      runway_months:
        +r.operating_cf < 0 ? Math.max(0, -r.cash / r.operating_cf) : null,
      receivable_days: pct(r.receivables, r.revenue, 30),
      payable_days: pct(r.payables, +r.purchases + +r.direct + +r.expenses, 30),
      inventory_days: pct(r.inventory, r.consumption, 30),
    };
  }
  async function desk(frm) {
    frm.disable_save();
    const root = frm.fields_dict.workbench.$wrapper;
    root.closest(".page-container").addClass("everdeed-planning-desk");
    frm.page.wrapper.find(".form-sidebar, .form-footer").hide();
    if (frm.dashboard?.wrapper) frm.dashboard.wrapper.hide();
    const emptySetupDraft = () => ({
      mode: "new", name: "", stage: "Startup", option: "Blank Lean", framework: "Lean",
      ai_choice: "No", ai_configured: false, ai_connection_id: "everdeed-primary", ai_provider_type: "openai",
      ai_model: "", ai_endpoint: "", ai_deployment: "", ai_api_version: "", ai_workspace_slug: "",
      ai_data_residency: "Not confirmed", ai_retention_notice: "Not confirmed", ai_provider_terms_url: "", ai_operator_managed: false,
      industry: "", jurisdiction: "Canada", region: "Nova Scotia", municipality: "",
      currency: "CAD", start: frappe.datetime.get_today().slice(0, 7), fiscal: "1", illustrative: false,
      time_certainty: "Unknown", time_hours: "", time_constraints: "", time_next_step: "",
      money_certainty: "Unknown", capital_available: "", capital_protected: "", capital_notes: "", money_next_step: "",
      funding_certainty: "Unknown", funding_when: "", funding_amount: "", funding_purpose: "", funding_next_step: "",
      priorities: "", priorities_next_step: "", unknowns: "", unknowns_next_step: "",
    });
      let cat = await api("catalog"),
      homeData,
      setupDraft = {...emptySetupDraft(), ...(cat.setup?.draft || {})},
      setupStep = cat.setup?.current_step || 1,
      id = frm.bp_id || cat.setup?.selected_business || cat.businesses[0]?.id,
      state,
      founderContext,
      capacityBoard,
      tab = cat.setup?.required ? "Setup" : "Home",
      model;
    const founderApi = async (method, args = {}) =>
      (await frappe.call({ method: "business_plans.founder_context." + method, args, freeze: true })).message;
    const coordinationApi = async (method, args = {}) =>
      (await frappe.call({ method: "business_plans.coordination." + method, args, freeze: true })).message;
    let actions = {};
    const bind = (name, label, fn, primary = false) => {
      actions[name] = fn;
      return button(name, label, primary);
    };
    const reload = async (revision) => {
      homeData = await api("home");
      cat = homeData.catalog;
      if (homeData.setup?.required) {
        const savedDraft = homeData.setup.draft || setupDraft;
        setupDraft = {...emptySetupDraft(), ...savedDraft};
        if (homeData.setup.outdated && !Object.keys(homeData.setup.draft || {}).length && homeData.setup.selected_business) {
          setupDraft.mode = "existing";
          setupDraft.existing_business = homeData.setup.selected_business;
        }
        setupStep = homeData.setup.current_step || setupStep;
        if (setupStep === 3) await loadAiSetup();
        tab = "Setup";
      } else if (tab === "Setup") {
        tab = "Home";
      }
      if (!id || !cat.businesses.some((business) => business.id === id)) {
        id = frm.bp_id = homeData.setup?.selected_business || cat.businesses[0]?.id;
      }
      const b = cat.businesses.find((b) => b.id === id);
      state =
        b && !b.legacy
          ? await api("view", { business_id: id, revision })
          : null;
      founderContext = b && !b.legacy
        ? await founderApi("get_context", { business_id: id })
        : null;
      capacityBoard = null;
      if (founderContext?.complete) {
        try { capacityBoard = await coordinationApi("board", { business_id:id }); }
        catch (_) { capacityBoard = null; }
      }
      model = state?.model;
      draw();
    };
    const change = async (action, args = {}, refresh = true) => {
      const result = await api("change", {
        business_id: id,
        action,
        arguments: JSON.stringify({ ...args, active: state.active }),
      });
      if (refresh) await reload();
      return result;
    };
    const beginSetup = async () => {
      setupStep = (homeData?.setup?.required || Object.keys(homeData?.setup?.draft || {}).length) ? homeData.setup.current_step || 1 : 1;
      setupDraft = {...emptySetupDraft(), ...(homeData?.setup?.draft || {})};
      if (homeData?.setup?.outdated && !Object.keys(homeData.setup.draft || {}).length && homeData.setup.selected_business) {
        setupDraft.mode = "existing";
        setupDraft.existing_business = homeData.setup.selected_business;
      }
      if (setupStep === 3) await loadAiSetup();
      tab = "Setup";
      draw();
    };
    const startFreshPlan = () => {
      setupDraft = emptySetupDraft();
      setupStep = 1;
      tab = "Setup";
      draw();
    };
    let aiSecret = "";
    let aiSetupInfo = null;
    const setupField = (name, label, type = "text", choices = [], hint = "") => {
      const value = setupDraft[name] ?? "";
      const help = hint ? `<small>${e(hint)}</small>` : "";
      const control = type === "select"
        ? `<select data-setup-field="${e(name)}">${choices.map(([v, text]) => `<option value="${e(v)}" ${String(value) === String(v) ? "selected" : ""}>${e(text)}</option>`).join("")}</select>`
        : type === "textarea"
          ? `<textarea data-setup-field="${e(name)}" rows="3">${e(value)}</textarea>`
          : type === "checkbox"
            ? `<span class="bp-setup-check"><input type="checkbox" data-setup-field="${e(name)}" ${value ? "checked" : ""}><span>${name === "illustrative" ? "Keep the template’s illustrative assumptions as a starting point" : "Confirm this setting"}</span></span>`
            : type === "password"
              ? `<input type="password" data-setup-secret="${e(name)}" autocomplete="new-password" value="${e(aiSecret)}">`
              : `<input type="${e(type)}" data-setup-field="${e(name)}" value="${e(value)}">`;
      return `<label class="${type === "checkbox" ? "bp-setup-field bp-setup-field-check" : "bp-setup-field"}"><span>${e(label)}</span>${control}${help}</label>`;
    };
    const selectedIndustryValues = () => {
      if (Array.isArray(setupDraft.industries)) return setupDraft.industries.filter((value) => typeof value === "string" && value.trim()).map((value) => value.trim());
      return String(setupDraft.industry || "").split(",").map((value) => value.trim()).filter(Boolean);
    };
    const setupIndustryPicker = () => {
      const values = selectedIndustryValues();
      const options = cat.industries || [];
      return `<div class="bp-setup-field bp-industry-field" data-industry-picker><span>Industry models or your own description</span><div class="bp-industry-picker"><div class="bp-industry-selected">${values.map((value) => `<span class="bp-industry-chip" data-industry-value="${e(value)}">${e(value)}<button type="button" aria-label="Remove ${e(value)}" data-industry-remove="${e(value)}">×</button></span>`).join("")}</div><input type="search" data-industry-search autocomplete="off" placeholder="Search and select industry models"><div class="bp-industry-options" data-industry-options hidden>${options.map((value) => `<button type="button" data-industry-option="${e(value)}">${e(value)}</button>`).join("")}<button type="button" data-industry-add hidden></button></div></div><small>Choose more than one model, or add your own wording. Custom industries use neutral starting assumptions.</small></div>`;
    };
    const setupCapture = () => {
      const secret = root.find("[data-setup-secret]");
      if (secret.length) aiSecret = secret.val() || "";
      root.find("[data-setup-field]").each(function () {
        const key = this.dataset.setupField;
        setupDraft[key] = this.type === "checkbox" ? this.checked : this.value;
      });
      if (root.find("[data-industry-picker]").length) {
        setupDraft.industries = root.find(".bp-industry-chip").map(function () { return this.dataset.industryValue; }).get();
        setupDraft.industry = setupDraft.industries.join(", ");
      }
    };
    const setupOptions = (list) => list.map((item) => [item, item]);
    const loadAiSetup = async () => {
      try {
        aiSetupInfo = await frappe.call({method: "business_plans.service.onboarding_ai_status"}).then((r) => r.message);
        setupDraft.ai_setup_mode = aiSetupInfo?.mode || "unknown";
        setupDraft.ai_admin_required = !!aiSetupInfo?.needs_administrator;
        if ((aiSetupInfo?.can_configure || (aiSetupInfo?.mode === "managed" && typeof aiSetupInfo.enabled === "boolean")) && aiSetupInfo?.enabled) {
          setupDraft.ai_configured = true;
          setupDraft.ai_connection_id = aiSetupInfo.default_provider || setupDraft.ai_connection_id;
        } else if (aiSetupInfo?.can_configure) {
          setupDraft.ai_configured = false;
        }
      } catch (_) {
        aiSetupInfo = {mode: "unavailable", can_configure: false, needs_administrator: true};
      }
    };
    const saveAndTestAi = async () => {
      setupCapture();
      const values = {
        connection_id: setupDraft.ai_connection_id,
        provider_type: setupDraft.ai_provider_type,
        model: setupDraft.ai_model,
        endpoint: setupDraft.ai_endpoint,
        deployment: setupDraft.ai_deployment,
        api_version: setupDraft.ai_api_version,
        workspace_slug: setupDraft.ai_workspace_slug,
        data_residency: setupDraft.ai_data_residency,
        retention_notice: setupDraft.ai_retention_notice,
        provider_terms_url: setupDraft.ai_provider_terms_url,
        operator_managed: setupDraft.ai_operator_managed,
        api_key: aiSecret,
      };
      let saved;
      try {
        saved = await frappe.call({method: "business_plans.service.save_onboarding_ai", args: {values: JSON.stringify(values)}, freeze: true}).then((r) => r.message);
      } catch (error) {
        frappe.msgprint({title: "AI connection not saved", message: e(error.message || "Check the provider settings and try again."), indicator: "orange"});
        return;
      }
      setupDraft.ai_configured = true;
      setupDraft.ai_connection_id = saved.connection;
      aiSecret = "";
      await loadAiSetup();
      try {
        const tested = await frappe.call({method: "business_plans.service.probe", args: {connection: saved.connection}, freeze: true}).then((r) => r.message);
        if (tested?.error) frappe.msgprint({title: "Connection saved; test needs attention", message: e(tested.error), indicator: "orange"});
        else frappe.msgprint({title: "AI connection ready", message: "The provider connection was saved and its generic connection test succeeded. Business information has not been sent.", indicator: "green"});
      } catch (error) {
        frappe.msgprint({title: "Connection saved; test did not finish", message: e(error.message || "The provider connection is saved. You can test it from AI Setup."), indicator: "orange"});
      }
      draw();
    };
    const aiProviderSetup = () => {
      if (!aiSetupInfo) return `<p class="bp-setup-copy">Checking the site’s AI configuration…</p>`;
      if (aiSetupInfo.mode === "managed") {
        const managed = (aiSetupInfo.providers || []).map((item) => `<li>${e(item.id)} · ${e(item.type)} · ${e(item.model || "configured model")} · ${e(item.data_residency || "Location not confirmed")}</li>`).join("");
        return `<div class="bp-setup-ai-note"><strong>AI is managed by your site operator.</strong><p>${aiSetupInfo.enabled ? "The site reports that AI is enabled." : "AI is not currently enabled for this site."} You can continue setup; an administrator controls provider choice and credentials.</p>${managed ? `<ul>${managed}</ul>` : ""}${aiSetupInfo.error ? `<p>${e(aiSetupInfo.error)}</p>` : ""}</div>`;
      }
      if (!aiSetupInfo.can_configure) {
        return `<div class="bp-setup-ai-note"><strong>A site administrator needs to configure the provider.</strong><p>You can continue planning manually while they set up AI in Business Plans → Settings → AI Setup. Your answer and setup progress are saved; no provider credentials are collected here.</p></div>`;
      }
      if (setupDraft.ai_configured) {
        return `<div class="bp-setup-ai-ready"><strong>AI connection is configured</strong><span>${e(setupDraft.ai_connection_id || aiSetupInfo.default_provider || "Configured connection")}</span><p>Connection details and credentials stay in the site’s protected AI settings. You can finish setup now or add another provider from AI Setup later.</p></div>`;
      }
      const provider = setupDraft.ai_provider_type || "openai";
      const endpoint = ["azure", "anythingllm", "compatible", "ollama"].includes(provider);
      const model = !["azure", "anythingllm"].includes(provider);
      const credentialsOptional = ["compatible", "ollama"].includes(provider);
      const providerLabels = [["openai", "OpenAI"], ["anthropic", "Anthropic"], ["gemini", "Google Gemini"], ["azure", "Microsoft Azure OpenAI"], ["mistral", "Mistral AI"], ["openrouter", "OpenRouter"], ["anythingllm", "AnythingLLM"], ["compatible", "Self-hosted OpenAI-compatible"], ["ollama", "Ollama"]];
      return `<p class="bp-setup-copy">Choose where AI requests should go. The provider is not used until you save and test this connection. Business information is only sent later when a feature shows you what it will share and you confirm.</p><div class="bp-setup-grid">${setupField("ai_connection_id", "Connection name", "text", [], "A short label, for example everdeed-primary.")}${setupField("ai_provider_type", "Provider", "select", providerLabels)}${model ? setupField("ai_model", "Model", "text", [], "Model names stay configurable; use the identifier from your provider.") : ""}${provider === "azure" ? `${setupField("ai_endpoint", "Azure endpoint", "url")}${setupField("ai_deployment", "Deployment name")}${setupField("ai_api_version", "API version")}` : endpoint ? setupField("ai_endpoint", "Server URL", "url", [], "Custom and self-hosted endpoint origins must be approved by the site operator.") : ""}${provider === "anythingllm" ? setupField("ai_workspace_slug", "Workspace slug") : ""}${setupField("ai_api_key", credentialsOptional ? "API key (optional for this provider)" : "API key", "password", [], "The key is encrypted in Frappe’s Password field and never stored in the setup draft.")}${setupField("ai_data_residency", "Reported processing location", "select", setupOptions(["Not confirmed", "On-site / self-hosted", "Canada (provider-operated)", "Outside Canada", "Multiple / varies"]))}${setupField("ai_retention_notice", "Provider retention and training notice", "textarea", [], "Enter what you have confirmed, or leave Not confirmed.")}${setupField("ai_provider_terms_url", "Provider privacy or retention terms URL", "url")}${setupField("ai_operator_managed", "This destination is operated by our deployment team", "checkbox")}</div><p class="bp-setup-copy">Custom and internal endpoints are accepted only when their exact origin is approved in site configuration. The connection test sends a generic test message, not your business information.</p>${bind("setup_ai_save", "Save and test connection", saveAndTestAi, true)}`;
    };
    const setupPage = () => {
      if (homeData?.setup?.available === false) {
        return `<section class="bp-setup"><div class="bp-setup-head"><div><div class="bp-kicker">SITE UPDATE IN PROGRESS</div><h2>Setup will be ready shortly.</h2><p>Your planning data is not affected. The site administrator needs to finish the Frappe migration before setup can be saved.</p></div></div><div class="bp-setup-body"><div class="bp-setup-ai-note"><strong>Next step for your site administrator</strong><p>Run <code>bench --site SITE migrate</code>, confirm it finishes successfully, then reload EverDeed Business Plans.</p></div></div></section>`;
      }
      const saved = homeData?.setup?.status === "In Progress" || homeData?.setup?.outdated || Object.keys(homeData?.setup?.draft || {}).length > 0;
      const existing = (cat.businesses || []).filter((x) => ["Owner", "Planner"].includes(x.role));
      const copyable = existing.filter((x) => x.role === "Owner");
      let body = "";
      if (setupStep === 1) {
        body = `<div class="bp-setup-welcome"><span class="bp-home-empty-mark" aria-hidden="true">e</span><div><div class="bp-kicker">A WORKSPACE BUILT AROUND REAL LIFE</div><h3>Welcome to EverDeed Business Plans.</h3><p>We help you make the next win more attainable. Start with the business you want to build, the resources you can safely commit, and the parts of life this work must respect.</p><p>This brief setup is required because a plan that ignores your time, available capital, funding timing and protected priorities can create pressure instead of helping you move forward. Your answers stay private by default and can be revised as circumstances change.</p></div></div>`;
      } else if (setupStep === 2) {
        body = `<div class="bp-setup-ai-choice"><div class="bp-kicker">OPTIONAL ASSISTANCE</div><h3>Are you using AI?</h3><p>AI can help draft and review planning material. You remain in control, and each feature explains what information it will share before it sends a request.</p><div class="bp-setup-grid">${setupField("ai_choice", "Would you like to set up AI now?", "select", [["No", "No, continue without setting up AI"], ["Yes", "Yes, set up an AI provider"]])}</div><small>You can enable or change AI providers later in Business Plans → Settings → AI Setup. Manual planning always remains available.</small></div>`;
      } else if (setupStep === 3) {
        body = aiProviderSetup();
      } else if (setupStep === 4) {
        body = `<div class="bp-setup-grid">${setupField("mode", "How would you like to begin?", "select", [["new", "Create a new plan"], ...(existing.length ? [["existing", "Continue with an existing plan"]] : []), ...(copyable.length ? [["copy", "Create a new plan from an existing one"]] : [])])}${setupDraft.mode === "existing" ? setupField("existing_business", "Choose your existing plan", "select", existing.map((x) => [x.id, x.name])) : ""}${setupDraft.mode === "copy" ? setupField("copy_from", "Start from this plan", "select", copyable.map((x) => [x.id, x.name])) : ""}${setupDraft.mode !== "existing" ? `${setupField("name", "What should we call this business?", "text", [], "You can change the name later.")}${setupField("stage", "Where is the business today?", "select", [["Startup", "Starting or pre-revenue"], ["Established", "Already operating"]])}${setupField("option", "Starting framework", "select", setupOptions(cat.options || []))}${setupField("framework", "Plan structure", "select", [["Traditional", "Traditional"], ["Lean", "Lean"]])}${setupIndustryPicker()}${setupField("jurisdiction", "Primary jurisdiction", "select", [["Canada", "Canada"], ["United States", "United States"], ["Neutral", "Jurisdiction-neutral / other"]])}${setupDraft.jurisdiction === "Canada" ? setupField("region", "Province or territory", "select", setupOptions(["Alberta", "British Columbia", "Manitoba", "New Brunswick", "Newfoundland and Labrador", "Northwest Territories", "Nova Scotia", "Nunavut", "Ontario", "Prince Edward Island", "Quebec", "Saskatchewan", "Yukon"])) : setupField("region", "State, province or region")}${setupField("municipality", "Municipality or community")}${setupField("currency", "Planning currency", "select", setupOptions(cat.currencies || ["CAD"]))}${setupField("start", "First forecast month", "month")}${setupField("fiscal", "Fiscal year starts in", "select", Array.from({length: 12}, (_, i) => [String(i + 1), new Date(2000, i, 1).toLocaleString(undefined, {month: "long"})]))}${setupField("illustrative", "Illustrative financial assumptions", "checkbox")}` : ""}</div>`;
      } else if (setupStep === 5) {
        body = `<p class="bp-setup-copy">These are planning inputs, not a test of commitment. Estimates are welcome. If you do not know an answer, choose Unknown and add a practical way to learn it.</p><div class="bp-setup-grid">${setupField("time_certainty", "How certain are your available hours?", "select", setupOptions(["Known", "Estimate", "Unknown"]))}${setupDraft.time_certainty !== "Unknown" ? setupField("time_hours", "Hours available each week", "number") : setupField("time_next_step", "How will you find out?", "textarea")}${setupField("time_constraints", "What must this work fit around?", "textarea", [], "Include employment, care, health, family and other protected commitments.")}${setupField("money_certainty", "How certain are your available business funds?", "select", setupOptions(["Known", "Estimate", "Unknown"]))}${setupDraft.money_certainty !== "Unknown" ? `${setupField("capital_available", "Capital available to the business", "number")}${setupField("capital_protected", "Capital that must stay protected", "number")}` : setupField("money_next_step", "How will you find out?", "textarea")}${setupField("capital_notes", "What do those amounts include or exclude?", "textarea")}</div>`;
      } else if (setupStep === 6) {
        body = `<p class="bp-setup-copy">This is where the plan respects the person building it. Funding is a possibility until it is confirmed; personal priorities remain boundaries you control.</p><div class="bp-setup-grid">${setupField("funding_certainty", "How certain is your funding or income timing?", "select", setupOptions(["Known", "Estimate", "Unknown"]))}${setupDraft.funding_certainty !== "Unknown" ? `${setupField("funding_when", "When might funds or business income be needed?", "text")}${setupField("funding_amount", "Amount needed", "number")}${setupField("funding_purpose", "What would it support?", "textarea")}` : setupField("funding_next_step", "How will you research the timing and amount?", "textarea")}${setupField("priorities", "What parts of your life must this business always respect?", "textarea", [], "These boundaries are private by default and are not included in plans or reports.")}${setupField("priorities_next_step", "How would you like to revisit those boundaries?", "textarea")}${setupField("unknowns", "What is still unclear about this opportunity or your circumstances?", "textarea")}${setupField("unknowns_next_step", "One practical step to investigate the unknowns", "textarea")}</div>`;
      } else {
        const mode = setupDraft.mode || "new";
        const chosen = (mode === "existing" ? existing.find((x) => x.id === setupDraft.existing_business) : mode === "copy" ? copyable.find((x) => x.id === setupDraft.copy_from) : null);
        const name = mode === "existing" ? chosen?.name || "Existing plan" : setupDraft.name || "Your business";
        body = `<div class="bp-setup-review"><div><small>BUSINESS</small><strong>${e(name)}</strong><span>${e(mode === "existing" ? "Continue with this plan" : mode === "copy" ? `Independent copy of ${chosen?.name || "an existing plan"}` : `${setupDraft.stage} · ${setupDraft.jurisdiction} · ${setupDraft.currency}`)}</span></div><div><small>AI</small><strong>${e(setupDraft.ai_choice === "Yes" ? ((aiSetupInfo?.mode || setupDraft.ai_setup_mode) === "managed" ? "Managed by site" : setupDraft.ai_configured ? "Configured" : setupDraft.ai_admin_required ? "Administrator setup needed" : "Selected · setup pending") : "No provider setup requested")}</strong><span>AI requests show provider and information disclosure for your review. Manual planning remains available.</span></div><div><small>PLAN</small><strong>${e(setupDraft.option || "Existing plan")}</strong><span>${e(setupDraft.framework || "Current framework")} · ${e(setupDraft.industry || "Industry model to be selected later")}</span></div><div><small>FOUNDER CAPACITY</small><strong>${e(setupDraft.time_certainty || "Unknown")} · ${e(setupDraft.money_certainty || "Unknown")}</strong><span>Available time, working capital and protected boundaries stay attached to this business privately.</span></div><div><small>FUNDING AND PRIORITIES</small><strong>${e(setupDraft.funding_certainty || "Unknown")}</strong><span>Timing, personal priorities and remaining unknowns will become reviewable win requirements.</span></div></div><p class="bp-setup-copy">Your plan and private founder context are saved to this site. They are not shared with a provider or support organization by completing setup.</p>`;
      }
      const labels = ["Welcome", "AI choice", "AI setup", "Your business", "Time and capital", "Funding and life", "Review and begin"];
      const description = ["Start with the person, the opportunity and the resources the work needs to fit around.", "AI is optional. Choose whether you want to configure a provider now.", "Connect a provider using the site’s protected AI configuration.", "Choose a starting plan and establish its basic planning context.", "Keep first steps inside your available time and safe capital.", "Make space for funding timing, protected priorities and open questions.", "Review the basics. They remain editable as you learn."][setupStep - 1];
      return `<section class="bp-setup"><div class="bp-setup-head"><div><div class="bp-kicker">${saved ? "PICK UP WHERE YOU LEFT OFF" : "A GOOD PLAN STARTS WITH REAL LIFE"}</div><h2>${labels[setupStep - 1]}</h2><p>${description}</p></div><span class="bp-setup-progress">STEP ${setupStep} OF 7</span></div><div class="bp-setup-steps">${labels.map((label, index) => { const skipped = index === 2 && setupDraft.ai_choice !== "Yes"; return `<div class="${index + 1 === setupStep ? "active" : index + 1 < setupStep ? skipped ? "skipped" : "done" : ""}"><span>${String(index + 1).padStart(2, "0")}</span>${e(skipped ? "AI setup · skipped" : label)}</div>`; }).join("")}</div><div class="bp-setup-body">${body}</div><div class="bp-setup-nav">${setupStep > 1 ? bind("setup_back", "Back", () => advanceSetup(-1)) : `<span class="bp-setup-why">This setup is required because planning without your time, capital limits and protected priorities can create pressure that a plan should help you avoid.</span>`}<div>${setupStep < 7 ? bind("setup_next", "Continue", () => advanceSetup(1), true) : bind("setup_finish", "Create my plan", finishSetup, true)}</div></div></section>`;
    };
    const advanceSetup = async (direction) => {
      setupCapture();
      const mode = setupDraft.mode || "new";
      if (direction > 0 && setupStep === 2 && !["Yes", "No"].includes(setupDraft.ai_choice)) return frappe.msgprint("Choose whether you want to use AI.");
      if (direction > 0 && setupStep === 3 && aiSetupInfo?.can_configure && !setupDraft.ai_configured) return frappe.msgprint("Save and test the AI provider connection, or choose No on the previous step to continue without AI.");
      if (direction > 0 && setupStep === 4) {
        if (mode === "new" && !String(setupDraft.name || "").trim()) return frappe.msgprint("Add a business name to continue.");
        if (mode === "existing" && !setupDraft.existing_business) return frappe.msgprint("Choose the existing plan to continue.");
        if (mode === "copy" && !setupDraft.copy_from) return frappe.msgprint("Choose the plan to use as a starting point.");
        if (mode !== "existing" && !/^\d{4}-\d{2}$/.test(setupDraft.start || "")) return frappe.msgprint("Choose the first forecast month.");
      }
      if (direction > 0 && setupStep === 5) {
        if (!String(setupDraft.time_constraints || "").trim()) return frappe.msgprint("Record what your available time needs to fit around.");
        if (setupDraft.time_certainty === "Unknown" && !String(setupDraft.time_next_step || "").trim()) return frappe.msgprint("Add a next step for finding out your available time.");
        if (setupDraft.time_certainty !== "Unknown" && (setupDraft.time_hours === "" || setupDraft.time_hours == null)) return frappe.msgprint("Enter your available weekly hours, or choose Unknown.");
        if (setupDraft.money_certainty === "Unknown" && !String(setupDraft.money_next_step || "").trim()) return frappe.msgprint("Add a next step for finding out your available capital.");
        if (setupDraft.money_certainty !== "Unknown" && (setupDraft.capital_available === "" || setupDraft.capital_available == null || setupDraft.capital_protected === "" || setupDraft.capital_protected == null)) return frappe.msgprint("Enter available and protected capital amounts, including zero where appropriate, or choose Unknown.");
        if (setupDraft.money_certainty !== "Unknown" && Number(setupDraft.capital_protected) > Number(setupDraft.capital_available)) return frappe.msgprint("Protected capital cannot exceed the amount recorded as available to the business.");
      }
      if (direction > 0 && setupStep === 6) {
        if (setupDraft.funding_certainty === "Unknown" && !String(setupDraft.funding_next_step || "").trim()) return frappe.msgprint("Add a practical next step for researching funding or income timing.");
        if (setupDraft.funding_certainty !== "Unknown" && (!String(setupDraft.funding_when || "").trim() || setupDraft.funding_amount === "" || setupDraft.funding_amount == null || !String(setupDraft.funding_purpose || "").trim())) return frappe.msgprint("Add the expected timing, amount and purpose, or choose Unknown.");
        if (!String(setupDraft.priorities || "").trim()) return frappe.msgprint("Record the personal priorities this business needs to respect.");
        if (!String(setupDraft.unknowns || "").trim() || !String(setupDraft.unknowns_next_step || "").trim()) return frappe.msgprint("Record what remains unknown and one step to investigate it.");
      }
      if (setupStep < 7) await api("save_setup_progress", {current_step: setupStep, payload: JSON.stringify(setupDraft)});
      if (direction > 0 && setupStep === 2 && setupDraft.ai_choice === "No") setupStep = 4;
      else if (direction < 0 && setupStep === 4 && setupDraft.ai_choice === "No") setupStep = 2;
      else setupStep = Math.max(1, Math.min(7, setupStep + direction));
      if (setupStep === 3 && !aiSetupInfo) await loadAiSetup();
      draw();
    };
    const finishSetup = async () => {
      setupCapture();
      const plan = {
        name: setupDraft.name,
        stage: setupDraft.stage || "Startup",
        option: setupDraft.option || "Blank Lean",
        framework: setupDraft.framework || "Lean",
        industry: setupDraft.industry || "",
        jurisdiction: setupDraft.jurisdiction || "Neutral",
        region: setupDraft.region || "",
        municipality: setupDraft.municipality || "",
        currency: setupDraft.currency || "CAD",
        start: setupDraft.start,
        fiscal: Number(setupDraft.fiscal || 1),
        illustrative: setupDraft.illustrative ? 1 : 0,
      };
      if (setupDraft.mode === "copy") plan.copy_from = setupDraft.copy_from;
      const values = {
        plan,
        existing_business: setupDraft.mode === "existing" ? setupDraft.existing_business : "",
        founder_intake: {answers: {
          time: {certainty: setupDraft.time_certainty, hours_per_week: setupDraft.time_hours, constraints: setupDraft.time_constraints, next_step: setupDraft.time_next_step},
          money: {certainty: setupDraft.money_certainty, currency: plan.currency, available_capital: setupDraft.capital_available, protected_capital: setupDraft.capital_protected, notes: setupDraft.capital_notes, next_step: setupDraft.money_next_step},
          funding: {certainty: setupDraft.funding_certainty, needed_by: setupDraft.funding_when, amount: setupDraft.funding_amount, purpose: setupDraft.funding_purpose, next_step: setupDraft.funding_next_step},
          priorities: {protected: setupDraft.priorities, next_step: setupDraft.priorities_next_step},
          unknowns: {items: setupDraft.unknowns, next_step: setupDraft.unknowns_next_step},
        }},
      };
      try {
        const result = await api("complete_setup", {values: JSON.stringify(values)});
        id = frm.bp_id = result.business_id;
        setupDraft = {};
        tab = "Home";
        await reload();
        frappe.show_alert({message: "Your planning workspace is ready. Your first route fits the boundaries you recorded.", indicator: "green"});
      } catch (error) {
        frappe.msgprint({title: "A little more detail is needed", message: e(error.message || "Check the required setup answers and try again."), indicator: "orange"});
      }
    };
    function edit(index) {
      const r = model.lines[index] || {};
      const fields = [
        field("label", "Line name", "Data", null, r.label, true),
        pick("kind", "Flow", kinds, r.kind),
        pick(
          "basis",
          "Basis",
          ["amount", "units", "subscription", "hours", "salary", "hourly"],
          r.basis,
        ),
        pick(
          "frequency",
          "Frequency",
          ["monthly", "once", "weekly", "biweekly", "semimonthly", "annual"],
          r.frequency,
        ),
      ];
      for (const [k, label] of Object.entries({
        amount: "Amount or unit rate",
        quantity: "Quantity / headcount",
        hours: "Hours per payment",
        burden: "Benefits and employer costs %",
        percent: "Revenue % instead of unit rate (optional)",
        growth: "Monthly growth %",
        day: "Day of month",
        second_day: "Second payroll day",
        delay: "Settlement delay in months",
        settle_day: "Settlement day",
        life: "Asset life in months",
        sale: "Sale price",
      }))
        fields.push(
          field(
            k,
            label,
            "Data",
            null,
            r[k] ?? (k === "quantity" ? 1 : k === "amount" ? 0 : ""),
          ),
        );
      for (const k of ["start", "end"])
        fields.push(field(k, pretty(k), "Date", null, r[k]));
      fields.push(
        field(
          "dispose",
          "Asset disposal month YYYY-MM",
          "Data",
          null,
          r.dispose,
        ),
        field(
          "season",
          "January to December multipliers, comma separated",
          "Data",
          null,
          r.season?.join(","),
        ),
      );
      ask(
        "Financial driver",
        fields,
        (v) => {
          for (const k of Object.keys(v))
            if (v[k] === "" || v[k] == null) delete v[k];
          if (v.season) v.season = v.season.split(",").map((x) => x.trim());
          v.overrides = r.overrides || {};
          model.lines[index] = v;
          draw();
        },
        "Update draft",
      );
    }
    function modelEditor() {
      const months = state.result.months.filter((r) => r.kind === "Forecast");
      return (
        (model.predictions
          ? bind("unpredict", "Return to revenue drivers", () => {
              delete model.predictions;
              draw();
            })
          : "") +
        '<p>Edit drivers or enter monthly totals below. Clear a cell to restore calculated values. Save a revision before leaving this tab.</p><div class="bar">' +
        bind("settings", "Opening & rates", () =>
          ask(
            "Opening balances and assumptions",
            [
              "cash",
              "equity",
              "receivables",
              "payables",
              "inventory",
              "assets",
              "debt",
              "credit",
              "receivables_due",
              "payables_due",
              "reserve",
              "horizon",
              "limit",
              "collection",
              "payment",
              "rate",
              "credit_rate",
              "tax_rate",
              "tax_delay",
              "tax_day",
            ].map((k, i) =>
              field(
                k,
                pretty(k) +
                  (k === "rate"
                    ? " · annual debt %"
                    : k === "limit"
                      ? " · credit facility"
                      : ""),
                k.endsWith("_due") ? "Date" : "Data",
                null,
                (i < 10 ? model.opening : model)[k] ??
                  (k.endsWith("_due") ? "" : k === "tax_day" ? 31 : 0),
              ),
            ),
            (v) => {
              Object.keys(v).forEach((k) => {
                const obj = [
                  "cash",
                  "equity",
                  "receivables",
                  "payables",
                  "inventory",
                  "assets",
                  "debt",
                  "credit",
                  "receivables_due",
                  "payables_due",
                ].includes(k)
                  ? model.opening
                  : model;
                if (v[k] !== "" && v[k] != null) obj[k] = v[k];
              });
              draw();
            },
          ),
        ) +
        bind("add", "Add driver", () => edit(model.lines.length)) +
        bind(
          "save",
          "Save revision",
          () =>
            ask(
              "Recalculate forecast",
              [
                field(
                  "reason",
                  "Reason",
                  "Data",
                  null,
                  "Updated drivers",
                  true,
                ),
              ],
              (v) => change("save", { ...v, model }),
            ),
          true,
        ) +
        bind("clone", "Save as scenario", () =>
          ask(
            "Create scenario",
            [
              field("label", "Name", "Data", null, "", true),
              field(
                "reason",
                "Reason",
                "Data",
                null,
                "Alternative assumptions",
                true,
              ),
            ],
            (v) => change("scenario", { ...v, model }),
          ),
        ) +
        '</div><div class="bp-scroll"><table><thead><tr><th>Driver</th>' +
        months.map((r) => "<th>" + e(r.period) + "</th>").join("") +
        "</tr></thead><tbody>" +
        model.lines
          .map(
            (r, i) =>
              "<tr><td>" +
              bind("edit" + i, r.label, () => edit(i)) +
              bind("remove" + i, "×", () => {
                model.lines.splice(i, 1);
                draw();
              }) +
              "</td>" +
              months
                .map((m) => {
                  const calc = state.result.detail
                    .filter((d) => d.period === m.period && d.line === r.label)
                    .reduce((sum, d) => sum + Number(d.amount), 0);
                  return (
                    '<td><input aria-label="' +
                    e(r.label + " " + m.period) +
                    '" data-line="' +
                    i +
                    '" data-month="' +
                    m.period +
                    '" value="' +
                    e(r.overrides?.[m.period]) +
                    '" placeholder="' +
                    e(calc) +
                    '"></td>'
                  );
                })
                .join("") +
              "</tr>",
          )
          .join("") +
        "</tbody></table></div><h4>Calculation detail · saved revision</h4>" +
        table(state.result.detail)
      );
    }
    function actuals() {
      const p = state.result.months.find((r) => r.kind === "Forecast").period;
      const preview = async (csv, mapping = {}, source = "Manual") => {
        const args = { csv, mapping, source };
        const info = await change("preview", args, false);
        frappe.confirm(
          details(info) +
            "Import these rows and replace any marked for replacement?",
          () => change("import", { ...args, replace: true }),
        );
      };
      let buttons =
        bind("manual", "Enter month", () =>
          ask(
            "Actuals · unused flows default to zero",
            [
              field("period", "Month", "Data", null, p, true),
              ...kinds.map((k) =>
                field(
                  k,
                  pretty(k),
                  "Data",
                  null,
                  "",
                  ["revenue", "expenses", "direct", "payroll"].includes(k),
                ),
              ),
            ],
            (v) => {
              const keys = Object.keys(v).filter(
                (k) => v[k] != null && v[k] !== "",
              );
              preview(keys.join(",") + "\n" + keys.map((k) => v[k]).join(","));
            },
          ),
        ) +
        bind("csv", "Import CSV", () => {
          const file = document.createElement("input");
          file.type = "file";
          file.accept = ".csv";
          file.onchange = async () => {
            const csv = await file.files[0].text();
            const cols = csv
              .replace(/^\uFEFF/, "")
              .split(/\r?\n/)[0]
              .split(",")
              .map((k) => k.replace(/^"|"$/g, ""));
            const opts = ["ignore", "period", ...kinds];
            ask(
              "Map CSV columns",
              cols.map((k, i) =>
                pick("col" + i, k, opts, opts.includes(k) ? k : "ignore"),
              ),
              (v) =>
                preview(
                  csv,
                  Object.fromEntries(cols.map((k, i) => [k, v["col" + i]])),
                  file.files[0].name,
                ),
              "Preview",
            );
          };
          file.click();
        });
      if (cat.erpnext_available)
        buttons += bind("erpnext_actuals", "Sync ERPNext actuals", syncErpnextActuals);
      if (state.legacy?.length)
        buttons += bind("legacy", "Map legacy figures", () =>
          ask(
            "Explicitly map each saved amount",
            state.legacy.flatMap((r, i) => [
              pick("flow" + i, r.metric + " · " + r.amount + " " + r.currency, [
                "ignore",
                ...kinds,
              ]),
              field(
                "month" + i,
                "Month for " + r.period,
                "Data",
                null,
                r.period,
              ),
            ]),
            (v) => {
              const mapped = {};
              state.legacy.forEach((r, i) => {
                const k = v["flow" + i],
                  month = v["month" + i];
                if (k === "ignore") return;
                if (r.currency !== model.currency)
                  frappe.throw("Currency mismatch");
                const row = (mapped[month] ??= {});
                if (k in row) frappe.throw("Duplicate mapping");
                row[k] = r.amount;
              });
              const keys = [
                ...new Set(Object.values(mapped).flatMap(Object.keys)),
              ];
              preview(
                [
                  "period," + keys.join(","),
                  ...Object.entries(mapped).map(([p, r]) =>
                    [p, ...keys.map((k) => r[k])].join(","),
                  ),
                ].join("\n"),
                {},
                "Legacy",
              );
            },
          ),
        );
      for (const kind of ["Budget", "Close", "Reopen"])
        buttons += bind(
          kind,
          kind === "Budget" ? "Freeze budget" : kind + " month",
          () =>
            ask(
              kind,
              [
                field(
                  "period",
                  "Month (YYYY-MM)",
                  "Data",
                  null,
                  kind === "Reopen" ? state.closed.at(-1) : p,
                  true,
                ),
                field("reason", "Reason", "Data", null, "", kind === "Reopen"),
              ],
              (v) => change("request", { ...v, kind }),
            ),
        );
      return (
        '<div class="bar">' +
        buttons +
        "</div><p>Closed through " +
        e(state.closed.at(-1) || "—") +
        "</p><h4>Variance by closed period</h4>" +
        Object.entries(state.decisions)
          .map(
            ([p, items]) =>
              "<details><summary>" +
              e(p) +
              "</summary>" +
              table(
                Object.entries(items).flatMap(([metric, x]) =>
                  Object.entries(x).map(([against, r]) => ({
                    metric,
                    against,
                    ...r,
                    material:
                      r.percent == null
                        ? null
                        : Math.abs(r.percent) >= 10
                          ? "Yes"
                          : "No",
                  })),
                ),
              ) +
              "</details>",
          )
          .join("") +
        "<h4>Actual revisions</h4>" +
        table(
          state.records["Financial Actual"].map((r) => ({
            month: r.record_key,
            ...r.details,
            author: r.author_id,
          })),
        ) +
      "<h4>Import history</h4>" +
      table(
        state.records["Actuals Import"].map((r) => ({
          source: r.record_key,
          imported_by: r.author_id,
          date: r.creation,
          ...r.details.source_details,
          periods: Object.keys(r.details.rows || {}).length,
        })),
      ) +
        "<h4>Budgets</h4>" +
        state.records["Planning Budget"]
          .map(
            (r) =>
              "<details><summary>" +
              e(r.record_key + " · " + r.stage) +
              "</summary>" +
              table(r.details.months) +
              "</details>",
          )
          .join("")
      );
    }

    async function syncErpnextActuals() {
      const result = await api("erpnext_accounting_companies", {
        business_id: id,
      });
      if (!result.available || !result.companies.length) {
        frappe.msgprint(
          __("ERPNext Companies are not available to your account on this site."),
        );
        return;
      }
      const lastPeriod = frappe.datetime
        .add_months(frappe.datetime.get_today().slice(0, 7) + "-01", -1)
        .slice(0, 7);
      const periodDialog = new frappe.ui.Dialog({
        title: __("Connect ERPNext actuals"),
        fields: [
          {
            fieldname: "company",
            label: __("ERPNext Company"),
            fieldtype: "Select",
            options: result.companies
              .map((x) => x.name)
              .join("\n"),
            default: result.companies[0].name,
            reqd: 1,
          },
          field("from_period", __("From month (YYYY-MM)"), "Data", null, model.start, true),
          field("to_period", __("Through month (YYYY-MM)"), "Data", null, lastPeriod, true),
        ],
        primary_action_label: __("Map ledger accounts"),
        primary_action: async (values) => {
          const options = await api("erpnext_accounting_options", {
            business_id: id,
            company: values.company,
          });
          periodDialog.hide();
          const flows = ["ignore", ...kinds];
          const conflictNotice = options.auto_sync_conflicts?.length
            ? "<p><strong>Historical ledger changes need review:</strong> " +
              e(options.auto_sync_conflicts.join(", ")) +
              "</p>"
            : "";
          const scheduleNotice = options.auto_sync && options.auto_sync_last_checked
            ? "<p>Daily sync checked through " +
              e(options.auto_sync_last_checked) +
              ".</p>"
            : "";
          const authorizationNotice = options.auto_sync_authorization_required
            ? "<p><strong>Daily sync needs renewed authorization.</strong> Run a new preview and sync while signed in as a current business planner with ERPNext ledger access.</p>"
            : "";
          const mapHTML =
            '<div class="bp-scroll"><table><thead><tr><th>ERPNext account</th><th>Planning flow</th></tr></thead><tbody>' +
            options.accounts
              .map(
                (account, index) =>
                  "<tr><td>" +
                  e(account.account_name + " · " + account.name) +
                  "</td><td><select class=\"form-control\" data-account=\"" +
                  e(account.name) +
                  "\">" +
                  flows
                    .map(
                      (flow) =>
                        '<option value="' +
                        flow +
                        '" ' +
                        ((options.mappings[account.name] || "ignore") === flow
                          ? "selected"
                          : "") +
                        ">" +
                        e(pretty(flow)) +
                        "</option>",
                    )
                    .join("") +
                  "</select></td></tr>",
              )
              .join("") +
            "</tbody></table></div>";
          const dialog = new frappe.ui.Dialog({
            title: __("Map ERPNext accounts to planning actuals"),
            size: "extra-large",
            fields: [
              field("from_period", __("From month (YYYY-MM)"), "Data", null, values.from_period, true),
              field("to_period", __("Through month (YYYY-MM)"), "Data", null, values.to_period, true),
              {
                fieldname: "auto_sync",
                label: __("Enable daily sync for future complete months"),
                fieldtype: "Check",
                default: options.auto_sync ? 1 : 0,
              },
              {
                fieldname: "account_mapping",
                fieldtype: "HTML",
                options:
                  conflictNotice +
                  scheduleNotice +
                  authorizationNotice +
                  "<p>Map each non-group account once. Only posted General Ledger rows for complete months are included. Unmapped accounts are excluded. Daily sync adds new actual periods and never replaces existing actuals automatically.</p>" +
                  mapHTML,
              },
            ],
            primary_action_label: __("Preview actuals"),
            primary_action: async (periods) => {
              const mapping = Object.fromEntries(
                dialog.$wrapper
                  .find("select[data-account]")
                  .toArray()
                  .map((element) => [
                    element.dataset.account,
                    element.value,
                  ]),
              );
              const preview = await api("erpnext_accounting_preview", {
                business_id: id,
                company: values.company,
                from_period: periods.from_period,
                to_period: periods.to_period,
                mapping: JSON.stringify(mapping),
                auto_sync: periods.auto_sync ? 1 : 0,
              });
              dialog.hide();
              frappe.confirm(
                details({
                  company: preview.source.company,
                  currency: preview.source.currency,
                  ledger_rows: preview.source.ledger_rows,
                  vouchers: preview.source.vouchers,
                  ledger_digest: preview.source.ledger_digest,
                  status: preview.status,
                  totals: preview.totals,
                  rows: preview.rows,
                }) +
                  __("Import this preview? Existing actuals marked Replace will be revised."),
                async () => {
                  await api("erpnext_accounting_sync", {
                    business_id: id,
                    token: preview.token,
                    replace: 1,
                  });
                  frappe.show_alert({
                    message: __("ERPNext actuals imported."),
                    indicator: "green",
                  });
                  await reload();
                },
              );
            },
          });
          dialog.show();
        },
      });
      periodDialog.show();
    }
    function reviews() {
      const types = [
        "Planning Review",
        "Planning Action",
        "Business Milestone",
        "Planning KPI",
      ];
      return (
        bind(
          "review",
          "Record review or commitment",
          () =>
            ask(
              "Management follow-up",
              [
                pick("type", "Item", types),
                pick("cadence", "Cadence", [
                  "Monthly",
                  "Weekly",
                  "Quarterly",
                  "Annual",
                ]),
                field("label", "Title", "Data", null, "", true),
                field(
                  "period",
                  "Review month",
                  "Data",
                  null,
                  state.closed.at(-1),
                ),
                field(
                  "decision",
                  "Cause, decision and expected impact",
                  "Small Text",
                ),
                field(
                  "owner",
                  "Responsible user",
                  "Data",
                  null,
                  frappe.session.user,
                  true,
                ),
                field(
                  "due",
                  "Due date",
                  "Date",
                  null,
                  frappe.datetime.get_today(),
                  true,
                ),
                field("target", "Target"),
                field("actual", "Result"),
              ],
              (v) => change("review", v),
            ),
          true,
        ) +
        types
          .map(
            (type) =>
              "<h4>" +
              type +
              "</h4>" +
              state.records[type]
                .map(
                  (r) =>
                    "<details><summary>" +
                    e(
                      r.record_key +
                        " · " +
                        r.stage +
                        " · " +
                        (r.details.due || ""),
                    ) +
                    "</summary>" +
                    details(r.details) +
                    (r.stage === "Done"
                      ? ""
                      : bind(r.name, "Resolve", () =>
                          ask(
                            "Resolution",
                            [
                              field(
                                "resolution",
                                "Evidence and outcome",
                                "Small Text",
                                null,
                                "",
                                true,
                              ),
                            ],
                            (v) =>
                              change("complete", { type, id: r.name, ...v }),
                          ),
                        )) +
                    "</details>",
                )
                .join(""),
          )
          .join("")
      );
    }
    async function convertToErpnextProject() {
      const options = await api("project_options", { business_id: id });
      if (!options.available) {
        frappe.msgprint(__("ERPNext Projects are not available on this site."));
        return;
      }
      if (!options.items.length) {
        frappe.msgprint(
          __(
            "Add an open Planning Action or Business Milestone before creating an ERPNext Project.",
          ),
        );
        return;
      }
      const items = options.items;
      const preview = items
        .map(
          (item) =>
            "<li><strong>" +
            e(item.title) +
            "</strong> · " +
            e(item.doctype) +
            (item.due ? " · due " + e(item.due) : "") +
            (item.description ? "<br>" + e(item.description) : "") +
            "</li>",
        )
        .join("");
      const fields = [
        {
          fieldname: "mode",
          label: __("Project type"),
          fieldtype: "Select",
          options: "Ongoing\nInitiative",
          default: "Ongoing",
          reqd: 1,
        },
        {
          fieldname: "title",
          label: __("Project title"),
          fieldtype: "Data",
          default: b.name + " — Business Plan",
          reqd: 1,
        },
        {
          fieldname: "start_date",
          label: __("Expected start date"),
          fieldtype: "Date",
          default: frappe.datetime.get_today(),
        },
        {
          fieldname: "end_date",
          label: __("Expected end date (required for an initiative)"),
          fieldtype: "Date",
          depends_on: "eval:doc.mode == 'Initiative'",
        },
        {
          fieldname: "company",
          label: options.company_required
            ? __("ERPNext Company")
            : __("ERPNext Company (optional)"),
          fieldtype: "Link",
          options: "Company",
          reqd: options.company_required ? 1 : 0,
        },
        {
          fieldname: "source_preview",
          fieldtype: "HTML",
          options:
            "<p>Review the planning items to create as ERPNext Tasks. " +
            "Their current due dates and notes will be carried over.</p><ul>" +
            preview +
            "</ul>",
        },
        ...items.map((item, i) => ({
          fieldname: "source_" + i,
          label: e(item.title) + " · " + e(item.doctype),
          fieldtype: "Check",
          default: 1,
        })),
      ];
      const dialog = new frappe.ui.Dialog({
        title: __("Create ERPNext Project"),
        fields,
        primary_action_label: __("Create Project and Tasks"),
        primary_action: async (values) => {
          const selected = items
            .filter((item, i) => values["source_" + i])
            .map((item) => item.id);
          if (!selected.length) {
            frappe.msgprint(__("Select at least one planning item."));
            return;
          }
          const result = await api("create_erpnext_project", {
            business_id: id,
            values: JSON.stringify({
              ...values,
              items: selected,
              active_revision: options.active_revision,
            }),
          });
          dialog.hide();
          frappe.show_alert({
            message: result.existing
              ? __("This plan is already linked to that ERPNext Project.")
              : __("ERPNext Project and Tasks created."),
            indicator: "green",
          });
          frappe.set_route("Form", "Project", result.project);
        },
      });
      dialog.show();
    }
    const founderPoints = ["Time", "Money", "Funding", "Personal priorities", "Unknowns"];
    const founderStyle = `<style>.bp-founder{max-width:1120px;padding:20px 0 40px;color:#263e38}.bp-founder h2{font-size:28px;letter-spacing:-.025em;margin:3px 0 7px}.bp-founder h3{margin:24px 0 8px}.bp-founder-hero{display:flex;align-items:center;justify-content:space-between;gap:18px;padding:23px 25px;border:1px solid #d9e8df;border-radius:18px;background:linear-gradient(120deg,#edf7f1,#f7f4e9)}.bp-founder-hero p{margin:0;color:#62766d}.bp-founder-kicker{text-transform:uppercase;font-size:11px;letter-spacing:.09em;font-weight:700;color:#548272}.bp-founder-flow{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:18px 0}.bp-founder-node{display:flex;align-items:center;gap:8px;padding:9px 12px;background:#fff;border:1px solid #dce8df;border-radius:12px}.bp-founder-node span,.bp-founder-index{display:grid;place-items:center;width:24px;height:24px;border-radius:50%;background:#e7f2eb;color:#316653;font-size:12px;font-weight:700}.bp-founder-flow>b{color:#9aafa4}.bp-founder-context{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:9px;margin:16px 0}.bp-founder-context>div{min-width:0;background:#f7faf7;border:1px solid #e0eae2;border-radius:11px;padding:12px}.bp-founder-context strong,.bp-founder-context span{display:block}.bp-founder-context strong{font-size:11px;text-transform:uppercase;letter-spacing:.05em;color:#688076;margin-bottom:5px}.bp-founder-context span{white-space:pre-wrap;overflow-wrap:anywhere}.bp-founder-requirement{border:1px solid #dce8df;border-radius:13px;padding:12px 15px;margin:9px 0;background:#fff}.bp-founder-requirement>summary{display:flex;align-items:center;gap:10px;cursor:pointer;list-style:none}.bp-founder-requirement>summary::-webkit-details-marker{display:none}.bp-founder-requirement>summary strong,.bp-founder-requirement>summary small{display:block}.bp-founder-requirement>summary small{color:#71847b;margin-top:3px}.bp-founder-task{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;border-top:1px solid #edf1ed;padding:12px 0}.bp-founder-task p{margin:5px 0}.bp-founder-task.is-archived{opacity:.65}.bp-founder-status{display:inline-block;margin-left:8px;padding:3px 8px;border-radius:20px;background:#edf5ef;color:#42735e;font-size:11px}.bp-founder-actions{display:flex;gap:6px;flex-wrap:wrap;flex-shrink:0}.bp-founder-history{margin-top:24px}.bp-founder-event{border:1px solid #dce8df;border-radius:11px;padding:11px;margin:8px 0}.bp-founder-event summary{cursor:pointer}.bp-founder-event pre{white-space:pre-wrap;overflow-wrap:anywhere}@media(max-width:700px){.bp-founder-hero{align-items:flex-start;flex-direction:column}.bp-founder-task{flex-direction:column}.bp-founder-actions{width:100%}}</style>`;
    const founderAnswers = () => founderContext?.answers || {};
    const intake = () => {
      const a = founderAnswers(), t = a.time || {}, m = a.money || {}, f = a.funding || {}, p = a.priorities || {}, u = a.unknowns || {};
      const section = (label) => ({ fieldtype: "Section Break", label });
      const certainty = (key, label, current) => pick(key, label, ["Known", "Estimate", "Unknown"], current || "Unknown");
      const fields = [
        section("Time · How much time can this business realistically use?"),
        certainty("time_certainty", "How certain are you?", t.certainty),
        field("time_hours", "Available hours each week · leave blank if unknown", "Float", null, t.hours_per_week),
        field("time_constraints", "Schedule constraints or things this work needs to fit around", "Small Text", null, t.constraints, true),
        field("time_next_step", "If unknown, how will you find out?", "Small Text", null, t.next_step),
        section("Money · What capital is available, and what needs protection?"),
        certainty("money_certainty", "How certain are you?", m.certainty),
        field("currency", "Currency", "Data", null, m.currency || state.currency || "CAD", true),
        field("capital_available", "Capital available to the business · leave blank if unknown", "Currency", null, m.available_capital),
        field("capital_protected", "Amount that must remain protected · leave blank if unknown", "Currency", null, m.protected_capital),
        field("capital_notes", "What does this estimate include or leave out?", "Small Text", null, m.notes),
        field("money_next_step", "If unknown, how will you find out?", "Small Text", null, m.next_step),
        section("Funding or income · When might the business need more money?"),
        certainty("funding_certainty", "How certain are you?", f.certainty),
        field("funding_when", "Date or milestone when funding or business income may be needed", "Data", null, f.needed_by),
        field("funding_amount", "Amount · leave blank if unknown", "Currency", null, f.amount),
        field("funding_purpose", "What would the money support?", "Small Text", null, f.purpose),
        field("funding_next_step", "If unknown, how will you find out?", "Small Text", null, f.next_step),
        section("Personal priorities · What must the business respect?"),
        field("priorities", "Responsibilities, income, health, time, or other boundaries to protect", "Small Text", null, p.protected, true),
        field("priorities_next_step", "How will you revisit this when circumstances change?", "Small Text", null, p.next_step),
        section("Unknowns · What remains unclear, and what will you do next?"),
        field("unknowns", "What do you still need to find out? It is okay to say you cannot identify a major unknown yet.", "Small Text", null, u.items, true),
        field("unknowns_next_step", "A practical next step for checking those unknowns", "Small Text", null, u.next_step, true),
      ];
      frappe.confirm(
        "<h4>Before we plan the business, let’s understand what it has to fit around.</h4><p>Your available time, money, funding timeline, and personal priorities shape which steps are practical and what risks are acceptable. This required intake gives the tool real context for its planning guidance. It is planning context, not a judgment of your commitment or chances.</p><p>Use estimates when needed. If something is unknown, record how you will find out; the tool will turn that into a task.</p>",
        () => ask(founderContext?.complete ? "Update The Founder Is a Person" : "The Founder Is a Person · required intake", fields, async v => {
          try {
            await founderApi("save_intake", { business_id: id, values: JSON.stringify({ answers: {
              time: { certainty: v.time_certainty, hours_per_week: v.time_hours, constraints: v.time_constraints, next_step: v.time_next_step },
              money: { certainty: v.money_certainty, currency: v.currency, available_capital: v.capital_available, protected_capital: v.capital_protected, notes: v.capital_notes, next_step: v.money_next_step },
              funding: { certainty: v.funding_certainty, needed_by: v.funding_when, amount: v.funding_amount, purpose: v.funding_purpose, next_step: v.funding_next_step },
              priorities: { protected: v.priorities, next_step: v.priorities_next_step },
              unknowns: { items: v.unknowns, next_step: v.unknowns_next_step },
            } }) });
            tab = "The Founder Is a Person";
            await reload();
          } catch (error) {
            frappe.msgprint({ title: "Intake needs a little more detail", message: e(error.message || "Complete all five areas. Unknowns need a next step."), indicator: "orange" });
          }
        }, "Save founder context"),
      );
    };
    const applyRoute = async (task, reason, signature, proposal, provider = "", providerModel = "", promptRevision = 0, policySignature = "") => {
      const args = {
        business_id: id, task_id: task.id, reason, context_signature: signature,
        proposal: JSON.stringify(proposal),
      };
      const method = provider ? "apply_reorganization" : "apply_manual_reorganization";
      if (provider) Object.assign(args, { provider, model: providerModel, prompt_revision: promptRevision, policy_signature: policySignature });
      await founderApi(method, args);
      frappe.show_alert({ message: "The flow has a new route. Its previous version is in the reorganization history.", indicator: "green" });
      await reload();
    };
    const manualRoute = (task, reason, signature) => {
      ask("Plan a route around this constraint", [
        field("rationale", "Why is this route workable?", "Small Text", null, "", true),
        field("title", "Next task", "Data", null, "", true),
        field("details", "What should happen?", "Small Text", null, "", true),
        field("evidence", "What will show progress?", "Small Text", null, "", true),
      ], async v => {
        try { await applyRoute(task, reason, signature, { rationale: v.rationale, tasks: [{ title: v.title, details: v.details, evidence_of_progress: v.evidence }], remaining_unknowns: [], risks: [] }); }
        catch (error) { frappe.msgprint({ title: "Could not reorganize the flow", message: e(error.message || "Review the route and try again."), indicator: "orange" }); }
      }, "Apply new route");
    };
    const reorganize = task => ask("What makes this task unworkable?", [
      field("reason", "Describe the constraint or what changed", "Small Text", null, "", true),
    ], async v => {
      let info;
      try { info = await founderApi("reorganization_disclosure", { business_id: id, task_id: task.id, reason: v.reason }); }
      catch (error) {
        try {
          const manual = await founderApi("manual_reorganization_context", { business_id: id, task_id: task.id, reason: v.reason });
          frappe.confirm("AI route suggestions are unavailable right now. Nothing has changed. Would you like to plan and record a new route yourself?", () => manualRoute(task, v.reason, manual.context_signature));
        } catch (manualError) { frappe.msgprint({ title: "Could not prepare a new route", message: e(manualError.message || "Review the task and try again."), indicator: "orange" }); }
        return;
      }
      const known = info.context_to_send;
      frappe.confirm(
        `<p><strong>This AI request uses your private founder context:</strong></p><ul>${(info.selected_fields || []).map(x => `<li>${e(x)}</li>`).join("")}</ul>${details(known)}<p><strong>Provider:</strong> ${e(info.provider)} / ${e(info.model)}<br><strong>Destination:</strong> ${e(info.destination)}<br><strong>Reported processing location:</strong> ${e(info.data_residency || "Not confirmed")}<br><strong>Retention:</strong> ${e(info.retention_notice || "Not confirmed")}<br><strong>Operator-managed:</strong> ${info.operator_managed ? "Yes" : "No / not confirmed"}${info.provider_terms_url ? `<br><strong>Provider terms:</strong> ${e(info.provider_terms_url)}` : ""}</p><p>AI will suggest tasks for this flow point. It will not update your answers or apply a route for you. Continue?</p>`,
        async () => {
          let result;
          try { result = await founderApi("propose_reorganization", { business_id: id, task_id: task.id, reason: v.reason, policy_signature: info.policy_signature }); }
          catch (error) { result = { ok: false, message: error.message }; }
          if (!result?.ok) {
            let manual;
            try { manual = await founderApi("manual_reorganization_context", { business_id: id, task_id: task.id, reason: v.reason }); }
            catch (error) { frappe.msgprint({ title: "Could not prepare a new route", message: e(error.message || "Review the task and try again."), indicator: "orange" }); return; }
            frappe.confirm(`<p>${e(result?.message || "AI could not suggest a route.")}</p><p>Nothing changed. You can plan a route manually.</p>`, () => manualRoute(task, v.reason, manual.context_signature));
            return;
          }
          const p = result.proposal;
          const tasks = p.tasks.map(x => `<li><strong>${e(x.title)}</strong><br>${e(x.details)}<br><span class="text-muted">Progress: ${e(x.evidence_of_progress)}</span></li>`).join("");
          const unknowns = p.remaining_unknowns?.length ? `<p><strong>Still unknown:</strong> ${p.remaining_unknowns.map(e).join(" · ")}</p>` : "";
          const risks = p.risks?.length ? `<p><strong>Consider:</strong> ${p.risks.map(e).join(" · ")}</p>` : "";
          frappe.confirm(`<p><strong>Suggested route · ${e(info.flow_point)}</strong></p><p>${e(p.rationale)}</p><ol>${tasks}</ol>${unknowns}${risks}<p>Review this suggestion. Applying it records the previous route, this route, and the AI prompt details in your history.</p>`, async () => {
            try { await founderApi("apply_reorganization", { business_id: id, task_id: task.id, reason: v.reason, context_signature: result.context_signature, policy_signature: result.policy_signature, proposal_id: result.proposal_id, proposal: JSON.stringify(p) }); await reload(); }
            catch (error) { frappe.msgprint({ title: "Route needs a fresh review", message: e(error.message || "The founder context changed. Request a new suggestion."), indicator: "orange" }); }
          });
        },
      );
    }, "Find another route");
    const updateFounderTask = task => frappe.prompt([
      pick("status", "Task status", ["Working", "Met"], task.status === "Working" ? "Working" : "Met"),
      field("evidence", "What did you do or what shows progress? Required when marking Met.", "Small Text", null, task.progress_note || ""),
    ], async v => {
      try { await founderApi("update_task", { business_id: id, task_id: task.id, status: v.status, evidence: v.evidence || "" }); await reload(); }
      catch (error) { frappe.msgprint({ title: "Could not update the task", message: e(error.message || "Review the task and try again."), indicator: "orange" }); }
    }, "Update win requirement", "Save");
    const confirmFounderFlow = async () => {
      try { await founderApi("confirm_current_flow", { business_id: id }); await reload(); }
      catch (error) { frappe.msgprint({ title: "Could not record the review", message: e(error.message || "Review the current flow and try again."), indicator: "orange" }); }
    };
    const founderSection = () => {
      const ctx = founderContext;
      if (!ctx?.complete) return `${founderStyle}<section class="bp-founder"><div class="bp-founder-hero"><div><div class="bp-founder-kicker">A required starting point</div><h2>The Founder Is a Person</h2><p>Before we plan the business, let’s understand what it has to fit around.</p></div></div><p>Your time, available capital, funding timeline, and personal priorities shape which steps are workable. This intake gives the tool that context so it can help you plan within real boundaries. It is required because a plan that ignores those boundaries can put the founder and the business under avoidable pressure.</p><p>Use estimates where you need them. Unknown is a useful answer when you include a next step for finding out. Your answers and task flow are private to your account within this Planning Business.</p><div class="bp-founder-flow">${founderPoints.map((x, i) => `<div class="bp-founder-node"><span>${i + 1}</span><strong>${e(x)}</strong></div>`).join('<b aria-hidden="true">→</b>')}</div><p class="text-muted">You’ll expand each point into practical win requirements. If a route becomes unworkable, AI can suggest a new route grounded in your context; you review it before it is applied and the change is recorded.</p>${bind("founder_intake", "Begin the required intake", intake, true)}</section>`;
      const answers = ctx.answers || {};
      const summary = [
        ["Time", answers.time?.certainty === "Unknown" ? `Unknown · ${answers.time?.next_step || "follow-up not recorded"}` : `${answers.time?.hours_per_week ?? "—"} hours/week · ${answers.time?.constraints || "constraints not recorded"}`],
        ["Money", answers.money?.certainty === "Unknown" ? `Unknown · ${answers.money?.next_step || "follow-up not recorded"}` : `${answers.money?.available_capital ?? "—"} ${answers.money?.currency || ""} available · ${answers.money?.protected_capital ?? "—"} protected`],
        ["Funding or income", answers.funding?.certainty === "Unknown" ? `Unknown · ${answers.funding?.next_step || "follow-up not recorded"}` : `${answers.funding?.needed_by || "timing not recorded"} · ${answers.funding?.amount ?? "—"} ${answers.money?.currency || ""}`],
        ["Personal priorities", answers.priorities?.protected || "Not recorded"],
        ["Unknowns", answers.unknowns?.items || "Not recorded"],
      ];
      const requirements = (ctx.requirements || []).map((r, i) => {
        const tasks = (r.tasks || []).map(task => `<div class="bp-founder-task ${task.active ? "" : "is-archived"}"><div><strong>${e(task.title)}</strong><span class="bp-founder-status">${e(task.status)}</span><p>${e(task.details || "")}</p><p class="text-muted"><strong>Progress looks like:</strong> ${e(task.evidence_of_progress || "Not specified")}</p>${task.progress_note ? `<p class="text-muted"><strong>Recorded:</strong> ${e(task.progress_note)}</p>` : ""}${task.reason ? `<p class="text-muted"><strong>Constraint:</strong> ${e(task.reason)}</p>` : ""}</div>${task.active ? `<div class="bp-founder-actions">${task.status !== "Met" ? bind("founder_task_" + task.id, "Update task", () => updateFounderTask(task)) : ""}${task.status !== "Met" ? bind("founder_block_" + task.id, "Can’t meet · reorganize", () => reorganize(task)) : ""}</div>` : ""}</div>`).join("");
        return `<details class="bp-founder-requirement" ${i === 0 ? "open" : ""}><summary><span class="bp-founder-index">${i + 1}</span><span><strong>${e(r.title)}</strong><small>${e(r.point)} · ${(r.tasks || []).filter(t => t.active && t.status !== "Met").length} open tasks</small></span></summary><p>${e(r.grounding || "")}</p>${tasks}</details>`;
      }).join("");
      const events = (ctx.events || []).map(event => `<details class="bp-founder-event"><summary>Flow reorganization ${e(event.event_number)} · ${e(event.trigger_point)} · ${e(event.recorded_at)} · ${e(event.provider ? `${event.provider} / ${event.model} · prompt v${event.prompt_revision}` : "Founder-created")}</summary><p><strong>Task that could not be met:</strong> ${e(event.trigger_task)}</p><p><strong>What changed:</strong> ${e(event.reason)}</p><p><strong>Why this route:</strong> ${e(event.rationale)}</p><details><summary>Previous flow snapshot</summary>${details(JSON.parse(event.previous_flow || "[]"))}</details><details><summary>New flow snapshot</summary>${details(JSON.parse(event.new_flow || "[]"))}</details><details><summary>Founder context used</summary>${details(JSON.parse(event.context_snapshot || "{}"))}</details></details>`).join("");
      const contextReviews = (ctx.flow_reviews || []).map(r => `<li>${e(r.recorded_at)} · ${e(r.decision)} · intake ${e(r.intake_revision)} / flow ${e(r.flow_version)}</li>`).join("");
      return `${founderStyle}<section class="bp-founder"><div class="bp-founder-hero"><div><div class="bp-founder-kicker">Your circumstances shape the route</div><h2>The Founder Is a Person</h2><p>Five connected flow points turn your real boundaries into practical win requirements.</p></div>${bind("founder_edit", "Update intake", intake)}</div><div class="bp-founder-flow">${founderPoints.map((x, i) => `<div class="bp-founder-node"><span>${i + 1}</span><strong>${e(x)}</strong></div>`).join('<b aria-hidden="true">→</b>')}</div><div class="bp-founder-context">${summary.map(([k, v]) => `<div><strong>${e(k)}</strong><span>${e(v)}</span></div>`).join("")}</div>${ctx.flow_needs_review ? `<div class="alert alert-warning"><strong>Your context has changed since this route was last reviewed.</strong> Current tasks are preserved. Review the route against your updated circumstances, then keep it or reorganize a task that no longer fits. ${bind("founder_keep_route", "I reviewed it · keep this route", confirmFounderFlow)}</div>` : ""}<p class="text-muted">This is your personal planning context. Updating an answer does not rewrite the flow. Mark a task <em>Can’t meet · reorganize</em> when the route is no longer workable; AI will suggest alternatives using the context shown here. Nothing changes until you apply the reviewed route.</p><h3>Win requirements</h3><p class="text-muted">Each requirement expands into manageable tasks and what progress looks like. Completed work stays recorded when a route changes.</p>${requirements}<section class="bp-founder-history"><h3>Reorganization history</h3>${events || `<p class="text-muted">No reorganizations yet. If a task becomes unworkable, its previous route and the accepted new route will be preserved here.</p>`}${contextReviews ? `<details><summary>Founder route reviews</summary><ul>${contextReviews}</ul></details>` : ""}</section></section>`;
    };
    const downloadCoordination = (filename, content) => {
      const blob = new Blob([content], { type: "application/json;charset=utf-8" });
      const link = document.createElement("a"), url = URL.createObjectURL(blob);
      link.href = url; link.download = filename; link.click(); URL.revokeObjectURL(url);
    };
    const loadCoordinationPanel = async (start, end, breakdownBy = "organization") => {
      const target = root.find("[data-coordination-panel]");
      if (!target.length) return;
      let data;
      try { data = await coordinationApi("board", { business_id: id, start, end }); }
      catch (error) { target.html(`<div class="alert alert-warning">${e(error.message || "Capacity and coordination records are unavailable.")}</div>`); return; }
      const ind = data.indicators, hours = n => `${(Number(n || 0) / 60).toFixed(1)} h`, capacityKnown = ind.available_minutes !== null;
      const bar = (title, text, percent, note) => `<article class="bp-capacity-meter"><div><strong>${e(title)}</strong><span>${e(text)}</span></div><div class="bp-capacity-track" role="meter" aria-label="${e(title)}" aria-valuenow="${percent ?? 0}" aria-valuemin="0" aria-valuemax="100"><i style="width:${percent ?? 0}%"></i></div><small>${e(note)}</small></article>`;
      const timeText = capacityKnown ? `${hours(ind.time_minutes)} recorded of ${hours(ind.available_minutes)} available in this period` : "Available hours not recorded";
      const timeNote = capacityKnown ? `${hours(ind.time_remaining_minutes)} remain based on tracked time · ${hours(ind.expected_minutes)} expected activities in this period` : `${hours(ind.expected_minutes)} expected activities in this period · add available hours in The Founder Is a Person to compare`;
      const adminNote = capacityKnown ? `Administrative minutes are shown against ${hours(ind.available_minutes)} available in this period.` : "Add available hours in The Founder Is a Person to compare this activity with your capacity.";
      const orgNames = Object.fromEntries(data.organizations.map(x => [x.name, x.organization_name]));
      const programNames = Object.fromEntries(data.programs.map(x => [x.name, x.program_name]));
      const activityRows = data.activities.map(x => ({date:x.activity_date, area:x.resource_area, category:x.category, activity:x.activity, minutes:x.minutes, organization:x.organization_name, program:x.program_name, opportunity:x.opportunity || "", benefit:x.benefit_observed || "", capacity_returned:x.capacity_returned_minutes, development_time_displaced:x.displaced_development_minutes}));
      const expectedRows = data.expected_activities.map(x => ({date:x.activity_date, area:x.resource_area, category:x.category, activity:x.activity, expected_minutes:x.minutes, organization:orgNames[x.organization] || "", program:programNames[x.program] || ""}));
      const commitmentRows = data.commitments.map(x => ({commitment:x.commitment, organization:orgNames[x.organization] || "", program:programNames[x.program] || "", status:x.status, expected_per_period:x.expected_minutes, expected_minutes_this_period:x.expected_minutes_for_period ?? "not comparable", actual_minutes_recorded:x.actual_minutes_recorded, variance_minutes:x.variance_minutes ?? "not comparable", comparison_basis:x.comparison_basis, next_due:x.due_date || ""}));
      const breakdown = data.breakdowns[breakdownBy] || data.breakdowns.organization;
      const breakdownRows = breakdown.rows.map(x => ({item:x.item, time:x.time_minutes, administrative_effort:x.administrative_minutes, returned:x.capacity_returned_minutes, business_development_displaced:x.displaced_development_minutes, activities:x.activity_count}));
      const requestsHtml = data.requests.map(x => `<details class="bp-coord-card"><summary>${e(x.subject)} · ${e(x.request_type)} · ${e(x.status)}</summary><p>${e(x.details)}</p>${x.desired_outcome ? `<p><strong>Desired outcome:</strong> ${e(x.desired_outcome)}</p>` : ""}<div class="bp-coord-history">${x.events.map(ev => `<p><strong>${e(ev.event_type)}</strong> · ${e(ev.recorded_at)}<br>${e(ev.details)}</p>`).join("")}</div>${bind("coord_event_" + x.name, "Record a response or follow-up", () => ask("Add to coordination request", [pick("event_type", "What happened?", ["Founder shared", "Response received", "Follow-up", "Resolution recorded", "Request withdrawn"], "Response received"), field("details", "Record the response, follow-up or resolution", "Small Text", null, "", true), field("next_follow_up", "Next follow-up date", "Date")], async values => { await coordinationApi("record_request_event", { name:x.name, ...values }); draw(); }, "Record event"))}</details>`).join("") || `<p class="text-muted">No coordination requests yet. Requests stay private until you share them yourself.</p>`;
      const summaryRows = data.summaries.map(x => `<article class="bp-coord-card"><strong>${e(orgNames[x.organization] || x.organization)} · ${e(x.summary_date)}</strong><p class="text-muted">Frozen summary · ${e(x.snapshot_hash.slice(0, 16))}…</p>${bind("coord_export_" + x.name, "Export this summary and selected records", async () => { const out = await coordinationApi("export_summary", { name:x.name, detailed:1 }); downloadCoordination(out.filename, out.content); })}</article>`).join("") || `<p class="text-muted">No summaries have been created.</p>`;
      const summaryAction = () => ask("Create a shareable coordination summary", [
        field("organization", "Recipient organization", "Link", "Support Organization", null, true), field("program", "Program (optional)", "Link", "Support Program"),
        field("period_start", "Period from", "Date", null, data.period_start, true), field("period_end", "Period through", "Date", null, data.period_end, true),
        field("include_capacity", "Include the two capacity indicators", "Check", null, 1), field("include_commitments", "Include current commitments and their actuals", "Check", null, 1),
        field("include_business_progress", "Include the business progress note below", "Check"), field("business_progress", "Current business progress", "Small Text"),
        field("requested_assistance", "Assistance requested", "Small Text"), field("outstanding_dependencies", "Outstanding dependencies", "Small Text"),
        field("consolidation_opportunities", "Work that could be consolidated or reused", "Small Text"), field("proposed_commitment_adjustments", "Proposed commitment adjustments", "Small Text"),
        field("business_plan", "Business plan (optional)", "Link", "Business Plan"), field("forecast_revision", "Forecast revision (optional)", "Link", "Forecast Revision"),
        field("opportunity", "Validation opportunity (optional)", "Link", "Product Validation"), field("evidence", "Evidence record (optional)", "Link", "Validation Evidence"), field("pitch_deck", "Pitch deck (optional)", "Link", "Business Pitch Deck"),
        field("consent_confirmed", "I approve creating a shareable copy of only the selections above. It will not be sent automatically.", "Check", null, 0, true)
      ], async values => {
        const artifacts = [["Business Plan", values.business_plan], ["Forecast Revision", values.forecast_revision], ["Product Validation", values.opportunity], ["Validation Evidence", values.evidence], ["Business Pitch Deck", values.pitch_deck]].filter(x => x[1]).map(x => ({doctype:x[0], name:x[1]}));
        try { const out = await coordinationApi("create_summary", { business_id:id, values:JSON.stringify({...values, selected_artifacts:artifacts}) }); downloadCoordination(`EverDeed-Coordination-Summary-${out.name}.json`, JSON.stringify(out.snapshot, null, 2)); frappe.msgprint("Your frozen coordination summary was downloaded. Business Plans did not send it to the organization."); draw(); }
        catch (error) { frappe.msgprint({ title:"Could not create summary", message:e(error.message || "Review the selected records and consent."), indicator:"orange" }); }
      }, "Create and export");
      target.html(`<style>.bp-capacity-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.bp-capacity-meter,.bp-coord-card{min-width:0;background:var(--card-bg);border:1px solid var(--border-color);border-radius:12px;padding:14px;margin:8px 0}.bp-capacity-meter strong,.bp-capacity-meter span{display:block}.bp-capacity-meter span{margin-top:4px}.bp-capacity-track{height:10px;border-radius:12px;background:var(--subtle-fg);overflow:hidden;margin:12px 0 7px}.bp-capacity-track i{display:block;height:100%;background:#258270;border-radius:12px}.bp-coord-history{border-top:1px solid var(--border-color);margin-top:10px;padding-top:4px}.bp-coord-history p{overflow-wrap:anywhere}.bp-coord-actions{display:flex;gap:8px;flex-wrap:wrap}.bp-coord-note{margin:12px 0;padding:12px;border-left:3px solid #65a28a;background:var(--subtle-fg)}@media(max-width:700px){.bp-capacity-grid{grid-template-columns:1fr}}</style><div class="bp-coord"><div class="bp-coord-note">Capacity is based on your recorded available hours and the activities entered for this period. Unrecorded work is not inferred. Nothing here is sent to a support organization automatically.</div><div class="bp-capacity-grid">${bar("Time", timeText, ind.time_used_percent, timeNote)}${bar("Administrative effort", `${hours(ind.administrative_minutes)} recorded in this period`, ind.administrative_percent_of_available, adminNote)}</div><p class="text-muted">Selected period: ${e(data.period_start)} to ${e(data.period_end)}. Time includes all actual activity; administrative effort is a subset. Expected activities remain separate.</p><p class="text-muted">${hours(ind.capacity_returned_minutes)} of founder capacity recorded as returned through support · ${hours(ind.displaced_development_minutes)} of business development time recorded as displaced.</p><div class="bp-coord-actions">${bind("coord_period", "Change period", () => ask("Choose a capacity period", [field("start", "From", "Date", null, data.period_start, true), field("end", "Through", "Date", null, data.period_end, true)], x => loadCoordinationPanel(x.start, x.end, breakdownBy)))}${bind("coord_breakdown", "Choose breakdown", () => ask("Explore recorded capacity by", [pick("dimension", "Group by", ["activity", "commitment", "opportunity", "organization", "program", "category"], breakdownBy)], x => loadCoordinationPanel(data.period_start, data.period_end, x.dimension)))}${bind("coord_activity", "Record capacity activity", () => ask("Record an expected or actual activity", [field("activity_date", "Date", "Date", null, frappe.datetime.get_today(), true), pick("record_type", "Record type", ["Expected", "Actual"], "Actual"), pick("resource_area", "Capacity area", ["Time", "Administrative Effort"], "Time"), field("category", "Category", "Data", null, "", true), field("activity", "Activity or work item", "Small Text", null, "", true), field("minutes", "Minutes", "Int", null, 0, true), field("organization", "Support organization", "Link", "Support Organization"), field("program", "Support program", "Link", "Support Program"), field("commitment", "Related commitment", "Link", "Founder Capacity Commitment"), field("opportunity", "Related opportunity", "Link", "Product Validation"), field("work_item_key", "Comparable work item key", "Data"), field("evidence_doctype", "Evidence type", "Link", "DocType"), field("evidence_name", "Evidence record", "Dynamic Link", "evidence_doctype"), field("evidence_file", "Private supporting file", "Attach"), field("benefit_observed", "Benefit or outcome observed", "Small Text"), field("capacity_returned_minutes", "Founder capacity returned (minutes)", "Int", null, 0), field("displaced_development_minutes", "Business development time displaced (minutes)", "Int", null, 0), field("source_notes", "Source and context", "Small Text")], async v => { await coordinationApi("add_activity", {business_id:id, values:JSON.stringify(v)}); draw(); }, "Save activity"))}${bind("coord_commitment", "Add a commitment", () => ask("Record a support commitment", [field("commitment", "Commitment", "Data", null, "", true), field("organization", "Support organization", "Link", "Support Organization", null, true), field("program", "Program", "Link", "Support Program"), field("category", "Administrative category", "Data"), field("participation_requirement", "Requirement or agreement", "Small Text"), field("expected_minutes", "Expected minutes per period", "Int", null, 0), pick("period", "Expected period", ["One-time", "Weekly", "Monthly", "Quarterly"], "Monthly"), field("due_date", "Next due date", "Date"), field("expected_outcome", "Expected outcome or benefit", "Small Text"), pick("status", "Status", ["Considering", "Accepted", "Active", "Completed", "Withdrawn"], "Considering"), field("notes", "Founder notes", "Small Text")], async v => { await coordinationApi("add_commitment", {business_id:id, values:JSON.stringify(v)}); draw(); }, "Save commitment"))}${bind("coord_update_commitment", "Update commitment status", () => ask("Update a founder-owned commitment", [field("record_name", "Commitment record", "Link", "Founder Capacity Commitment", null, true), pick("status", "Status", ["Considering", "Accepted", "Active", "Completed", "Withdrawn"], "Considering")], async values => { await coordinationApi("update_commitment", {name:values.record_name, values:JSON.stringify({status:values.status})}); draw(); }, "Save status"))}${bind("coord_request", "Create coordination request", () => ask("Create a private coordination request", [field("organization", "Support organization", "Link", "Support Organization", null, true), field("program", "Program", "Link", "Support Program"), pick("request_type", "What would help?", ["Clarification", "Assistance", "Rescheduling", "Accommodation", "Consolidate reporting", "Change commitments", "Resolve concern", "Other"], "Clarification"), field("subject", "Request subject", "Data", null, "", true), field("details", "Request details", "Small Text", null, "", true), field("desired_outcome", "Desired outcome", "Small Text"), field("next_follow_up", "Follow-up date", "Date")], async v => { await coordinationApi("add_request", {business_id:id, values:JSON.stringify(v)}); draw(); }, "Save request"))}${bind("coord_summary", "Create coordination summary", summaryAction)}${bind("coord_org_profiles", "Organization profiles", () => frappe.set_route("List", "Support Organization"))}${bind("coord_program_profiles", "Program profiles", () => frappe.set_route("List", "Support Program"))}</div><h4>Capacity by ${e(breakdown.label.toLowerCase())}</h4>${table(breakdownRows, ["item", "time", "administrative_effort", "returned", "business_development_displaced", "activities"])}<h4>Commitments · expected and actual</h4>${table(commitmentRows, ["commitment", "organization", "program", "status", "expected_per_period", "expected_minutes_this_period", "actual_minutes_recorded", "variance_minutes", "comparison_basis", "next_due"])}<h4>Possible duplicated administrative work</h4>${data.possible_overlaps.length ? data.possible_overlaps.map(x => `<details class="bp-coord-card"><summary>Possible overlap · ${e(x.work_item_key)} · ${e(x.organizations.join(", "))}</summary><p>Recorded across different organizations for ${e(x.possible_overlap_minutes)} minutes. Review the underlying entries to confirm whether work can be reused.</p>${details(x.records)}</details>`).join("") : `<p class="text-muted">No matching administrative work keys across organizations in this period. A match signals a coordination opportunity to review; it does not infer a problem.</p>`}<details><summary>Actual capacity activity · ${activityRows.length}</summary>${table(activityRows, ["date", "area", "category", "activity", "minutes", "organization", "program", "opportunity", "benefit", "capacity_returned", "development_time_displaced"])}</details><details><summary>Expected activity · ${expectedRows.length}</summary>${table(expectedRows, ["date", "area", "category", "activity", "expected_minutes", "organization", "program"])}</details><h4>Coordination requests</h4>${requestsHtml}<h4>Shareable coordination summaries</h4><p class="text-muted">Each summary is frozen with your consent and downloaded for you to review and share. No organization or funder is contacted from this screen.</p>${summaryRows}<details><summary>Cooperating organization profile onboarding</summary><p>Profiles document requirements, services, commitments, contacts and official sources so founders and advisors can coordinate from the same information. Formal cooperating organization profiles must include their contact, resolution pathway and official sources before they can be marked ready.</p><p>${bind("coord_org_profiles2", "Review organization profiles", () => frappe.set_route("List", "Support Organization"))} ${bind("coord_program_profiles2", "Review program profiles", () => frappe.set_route("List", "Support Program"))}</p></details></div>`);
    };
    const capacityMeter = (label, used, available, percent, note) => {
      const safePercent = Math.max(0, Math.min(100, Number(percent) || 0));
      return `<div class="bp-home-meter"><div class="bp-home-meter-top"><strong>${e(label)}</strong><span>${e(note)}</span></div><div class="bp-home-track" role="img" aria-label="${e(label)}: ${safePercent}% of recorded availability used"><i style="width:${safePercent}%"></i></div><small>${e(used)} recorded${available ? ` · ${e(available)}` : ""}</small></div>`;
    };
    const homeDashboard = () => {
      const cards = homeData?.businesses || [];
      const planCards = cards.map((plan) => {
        const c = plan.capacity;
        const capacity = c
          ? `<section class="bp-home-capacity"><div class="bp-home-capacity-head"><div><strong>Founder capacity</strong><small>Recorded activity for this plan · last 7 days</small></div><button type="button" class="btn btn-default btn-xs" data-open-capacity="${e(plan.id)}">Details</button></div>${capacityMeter("Time", `${(Number(c.time_minutes || 0) / 60).toFixed(1)} h`, `${c.available_minutes == null ? "" : `${(Number(c.available_minutes) / 60).toFixed(1)} h available`}`, c.time_used_percent, c.available_minutes == null ? "Availability not set" : "Compared with the time you made available")}${capacityMeter("Administrative effort", `${(Number(c.administrative_minutes || 0) / 60).toFixed(1)} h`, "included in total time", c.administrative_percent_of_available, "Part of recorded activity")}</section>`
          : `<section class="bp-home-capacity bp-home-capacity-empty"><strong>Founder capacity</strong><p>Complete the private founder setup to see Time and Administrative Effort indicators here.</p></section>`;
        const opportunities = plan.opportunities.length
          ? `<div class="bp-home-opportunities">${plan.opportunities.slice(0, 3).map((item) => `<span><b>${e(item.stage)}</b><span class="bp-home-opportunity-copy"><strong>${e(item.title)}</strong><small>${e(item.status)}</small></span></span>`).join("")}${plan.opportunities.length > 3 ? `<small>and ${plan.opportunities.length - 3} more opportunities</small>` : ""}</div>`
          : `<div class="bp-home-no-opportunity">No opportunity is being tracked yet. Start with the people and problem you want to understand.</div>`;
        const next = (plan.next_steps || []).slice(0, 3).map((item) => `<li><span>${e(item.kind)}</span>${e(item.text)}</li>`).join("");
        const blockers = (plan.blockers || []).slice(0, 3).map((item) => `<li>${e(typeof item === "string" ? item : item.text)}</li>`).join("");
        const status = plan.forecast_stage ? `Forecast · ${plan.forecast_stage}` : "Forecast not configured";
        return `<article class="bp-home-plan"><header><div><small>BUSINESS PLAN</small><h3>${e(plan.name)}</h3><p>${e(plan.plan_title)} · ${e(plan.plan_status)}</p></div><span class="bp-home-status">${e(status)}</span></header><div class="bp-home-plan-body"><section><h4>Opportunity status</h4>${opportunities}</section><section><h4>Next steps</h4><ol>${next || "<li>Choose one practical next step.</li>"}</ol></section><section class="bp-home-blockers"><h4>Open blockers</h4>${blockers ? `<ul>${blockers}</ul>` : `<p>No blocker is recorded. Uncertainty can still be useful work.</p>`}</section>${capacity}<footer><button type="button" class="btn btn-primary" data-open-plan="${e(plan.id)}">Open workspace</button><button type="button" class="btn btn-default" data-open-validation="${e(plan.id)}">EverDeed Validation</button><button type="button" class="btn btn-default" data-open-funding="${e(plan.id)}">Funding Desk</button></footer></div></article>`;
      }).join("");
      const hasDraft = Object.keys(homeData?.setup?.draft || {}).length > 0;
      return `<section class="bp-home"><div class="bp-home-heading"><div><div class="bp-kicker">YOUR WORKING SPACE</div><h2>Your plans, in motion.</h2><p>See what is moving, what needs attention, and what a manageable next step could be.</p></div>${cat.can_create ? bind("start_plan", hasDraft ? "Continue setup" : "Start a plan", hasDraft ? beginSetup : startFreshPlan, true) : ""}</div><div class="bp-home-note"><strong>Capacity indicators show recorded activity against the time you chose to make available.</strong><span>They are context for coordination, not a rating of you or your business. Each plan is shown on its own; these bars are not added together.</span></div><div class="bp-home-plans">${planCards || `<div class="bp-home-empty"><span class="bp-home-empty-mark">e</span><h3>Start with the business you want to build.</h3><p>Set a few planning basics and the personal boundaries the work needs to respect. The rest can grow with the evidence.</p>${cat.can_create ? bind("start_plan_empty", hasDraft ? "Continue setup" : "Start a plan", hasDraft ? beginSetup : startFreshPlan, true) : "<p>Ask the business owner to add you to a Planning Business.</p>"}</div>`}</div></section>`;
    };
    function draw() {
      actions = {};
      const intro = style + '<section class="bp"><header class="bp-intro"><div><div class="bp-kicker">EVERDEED BUSINESS PLANS</div><h2>Make the next win more attainable.</h2><p>Move an opportunity forward, work out what needs attention, and keep the plan connected to the life around it.</p></div><div class="bp-intro-mark" aria-hidden="true"><span>e</span></div></header><div class="bp-lifecycle" aria-label="Business lifecycle"><div><span>01</span><strong>Conceptualize</strong><small>Find the opportunity</small></div><div><span>02</span><strong>Prove</strong><small>Learn from evidence</small></div><div><span>03</span><strong>Build</strong><small>Prepare to deliver</small></div><div><span>04</span><strong>Operate</strong><small>Keep adapting</small></div></div>';
      const attachBasic = () => root.off(".bp").on("click.bp", "[data-bp]", function () { actions[this.dataset.bp]?.(); });
      if (tab === "Setup") {
        root.html(intro + setupPage() + "</section>");
        attachBasic();
        const filterIndustryOptions = (input) => {
          const query = input.value.trim().toLocaleLowerCase();
          const list = root.find("[data-industry-options]").prop("hidden", false);
          let exact = false;
          list.find("[data-industry-option]").each(function () {
            const match = this.textContent.toLocaleLowerCase().includes(query);
            const selected = selectedIndustryValues().includes(this.dataset.industryOption);
            this.hidden = !match;
            this.classList.toggle("is-selected", selected);
            this.setAttribute("aria-pressed", selected ? "true" : "false");
            if (this.textContent.toLocaleLowerCase() === query) exact = true;
          });
          const add = list.find("[data-industry-add]");
          const duplicate = selectedIndustryValues().some((value) => value.toLocaleLowerCase() === query);
          add.attr("data-industry-add", input.value.trim()).text(`Add “${input.value.trim()}” as a custom industry`).prop("hidden", !query || exact || duplicate);
        };
        root.on("click.bp", "[data-setup-back]", () => advanceSetup(-1));
        root.on("click.bp", "[data-setup-next]", () => advanceSetup(1));
        root.on("click.bp", "[data-setup-finish]", finishSetup);
        root.on("focus.bp click.bp", "[data-industry-search]", function () { filterIndustryOptions(this); });
        root.on("input.bp", "[data-industry-search]", function () { filterIndustryOptions(this); });
        root.on("click.bp", "[data-industry-option]", function () {
          setupCapture();
          const value = this.dataset.industryOption;
          const values = selectedIndustryValues();
          setupDraft.industries = values.includes(value) ? values.filter((item) => item !== value) : [...values, value];
          setupDraft.industry = setupDraft.industries.join(", ");
          draw();
        });
        root.on("click.bp", "[data-industry-add]", function () {
          const value = this.dataset.industryAdd?.trim();
          if (!value) return;
          setupCapture();
          const values = selectedIndustryValues();
          if (!values.some((item) => item.toLocaleLowerCase() === value.toLocaleLowerCase())) values.push(value);
          setupDraft.industries = values;
          setupDraft.industry = values.join(", ");
          draw();
        });
        root.on("click.bp", "[data-industry-remove]", function () {
          setupCapture();
          const value = this.dataset.industryRemove;
          setupDraft.industries = selectedIndustryValues().filter((item) => item !== value);
          setupDraft.industry = setupDraft.industries.join(", ");
          draw();
        });
        root.on("change.bp", "[data-setup-field]", function () {
          const key = this.dataset.setupField;
          const oldProvider = setupDraft.ai_provider_type;
          setupCapture();
          if (key === "ai_provider_type" && oldProvider !== setupDraft.ai_provider_type) {
            setupDraft.ai_model = "";
            setupDraft.ai_endpoint = "";
            setupDraft.ai_deployment = "";
            setupDraft.ai_api_version = "";
            setupDraft.ai_workspace_slug = "";
            aiSecret = "";
          }
          if (["mode", "jurisdiction", "time_certainty", "money_certainty", "funding_certainty", "ai_provider_type"].includes(key)) draw();
        });
        return;
      }
      if (tab === "Home" || !state) {
        tab = "Home";
        root.html(intro + homeDashboard() + "</section>");
        attachBasic();
        root.on("click.bp", "[data-open-plan]", function () { id = frm.bp_id = this.dataset.openPlan; tab = "Overview"; reload(); });
        root.on("click.bp", "[data-open-capacity]", function () { id = frm.bp_id = this.dataset.openCapacity; tab = "Founder Capacity & Coordination"; reload(); });
        root.on("click.bp", "[data-open-validation]", function () { frappe.route_options = {business_id: this.dataset.openValidation}; frappe.set_route("Form", "Validation Desk", "Validation Desk"); });
        root.on("click.bp", "[data-open-funding]", function () { frappe.route_options = {business_id: this.dataset.openFunding}; frappe.set_route("Form", "Funding Desk", "Funding Desk"); });
        return;
      }
      let h = intro;
      const { role, result: r } = state,
        owner = role === "Owner",
        editor = owner || role === "Planner",
        read = role === "Reader";
      let tabs = founderContext?.complete ? ["Overview", "The Founder Is a Person", "Founder Capacity & Coordination", "Statements", "Cash"] : ["The Founder Is a Person"];
      if (founderContext?.complete && !read) tabs.push("Scenarios", "Approvals", "Reviews");
      if (founderContext?.complete && editor) tabs.push("Drivers", "Actuals", "Prediction");
      if (founderContext?.complete && owner) tabs.push("Team", "AI advisor");
      if (!tabs.includes(tab)) tab = founderContext?.complete ? "Overview" : "The Founder Is a Person";
      if (owner && founderContext?.complete)
        h +=
          '<div class="bar">' +
          bind("open", "Open business plan", () =>
            frappe.set_route("Form", "Business Plan", state.plan),
          ) +
          bind("deck", "New deck", () =>
            frappe.new_doc("Business Pitch Deck", {
              business_plan: state.plan,
              pitch_title: b.name,
            }),
          ) +
          (cat.erpnext_available
            ? bind(
                "erpnext_project",
                "Create ERPNext Project",
                () => convertToErpnextProject(),
              )
            : "") +
          "</div>";
      h +=
        '<div class="bar tabs">' +
        tabs
          .map((t) =>
            bind(
              t,
              t,
              () => {
                tab = t;
                draw();
              },
              t === tab,
            ),
          )
          .join("") +
        '</div><p class="text-muted">' +
        e(
          (model?.currency || state.currency) +
            " · " +
            role +
            " · " +
            (state.revision || "Published"),
        ) +
        "</p>";
      if (capacityBoard?.capacity) {
        const metrics = capacityBoard.indicators;
        const timeStrip = metrics.available_minutes == null ? "Available hours not recorded" : `${e((metrics.time_remaining_minutes / 60).toFixed(1))} hours available in this period after recorded work`;
        h += `<div class="bp-capacity-strip" aria-label="Founder capacity indicators" style="display:flex;align-items:center;gap:14px;flex-wrap:wrap;border:1px solid var(--border-color);border-radius:10px;padding:10px 12px;margin:10px 0;background:var(--subtle-fg)"><span><strong>Time</strong> ${e(timeStrip)}</span><span><strong>Administrative effort</strong> ${e((metrics.administrative_minutes / 60).toFixed(1))} hours recorded in this period</span>${bind("capacity_open", "Capacity details", () => { tab = "Founder Capacity & Coordination"; draw(); })}</div>`;
      }
      const stats = (obj) =>
        '<div class="stats">' +
        Object.entries(obj)
          .map(
            ([k, v]) =>
              '<div class="stat ' +
              ((k.includes("gap") && +v > 0) || +v < 0 ? "warn" : "") +
              '">' +
              pretty(k) +
              "<strong>" +
              val(v) +
              "</strong></div>",
          )
          .join("") +
        "</div>";
      if (tab === "The Founder Is a Person") {
        h += founderSection();
      } else if (tab === "Founder Capacity & Coordination") {
        h += '<div data-coordination-panel><p class="text-muted">Loading founder capacity and coordination records…</p></div>';
        root.html(h + "</section>");
        loadCoordinationPanel();
        return;
      } else if (tab === "Overview") {
        const budget =
          state.records?.["Planning Budget"]
            .filter((x) => x.stage === "Approved")
            .flatMap((x) => x.details.months) || [];
        const open = state.records
          ? ["Planning Action", "Business Milestone"]
              .flatMap((t) => state.records[t])
              .filter((x) => x.stage === "Open")
          : [];
        h +=
          "<h4>Forward outlook</h4>" +
          stats(r.summary) +
          (read
            ? ""
            : stats({
                forecast_error_pct:
                  state.decisions?.[state.closed.at(-1)]?.revenue?.forecast
                    ?.percent,
                sales_bias:
                  state.decisions?.[state.closed.at(-1)]?.revenue?.forecast
                    ?.delta,
                open_commitments: open.length,
                overdue: open.filter(
                  (x) => x.details.due < frappe.datetime.get_today(),
                ).length,
              })) +
          table(
            r.months.map((m, i) =>
              ratios(
                m,
                r.months[i - 1],
                budget.find((x) => x.period === m.period),
              ),
            ),
          );
      } else if (tab === "Statements") {
        for (const [label, rows] of [
          ["Monthly", r.months],
          ["Fiscal quarters", r.quarters],
          ["Fiscal years", r.years],
        ]) {
          h += "<h4>" + label + "</h4>";
          for (const [title, keys] of Object.entries({
            "Income statement":
              "revenue direct consumption gross_profit margin expenses payroll depreciation operating_profit interest proceeds disposal tax net_income",
            "Balance sheet":
              "cash receivables inventory assets total_assets payables debt credit total_liabilities equity",
            "Cash flow":
              "opening_cash operating_cf investing_cf financing_cf cash reserve gap",
            "Changes in equity":
              "opening_equity contribution net_income distribution equity",
            "Debt, assets and break-even":
              "draw repayment debt interest credit_draw credit_payment credit available_credit capex depreciation disposal assets break_even",
          }))
            h +=
              "<details " +
              (title === "Income statement" ? "open" : "") +
              "><summary>" +
              title +
              "</summary>" +
              table(rows, [
                "period",
                "kind",
                ...keys.split(" ").filter((k) => k in rows[0]),
              ]) +
              "</details>";
        }
      } else if (tab === "Cash")
        h +=
          stats({
            minimum_cash: Math.min(...r.weeks.map((w) => +w.closing)),
            peak_gap: Math.max(...r.weeks.map((w) => +w.gap)),
            first_breach: r.weeks.find((w) => +w.gap)?.start,
          }) +
          table(r.weeks) +
          "<h4>Dated events</h4>" +
          table(r.events);
      else if (tab === "Drivers") h += modelEditor();
      else if (tab === "Actuals")
        h +=
          actuals() +
          "<h4>Close and reopen history</h4>" +
          table(state.period_history);
      else if (tab === "Reviews") h += reviews();
      else if (tab === "Scenarios")
        h +=
          table(state.scenarios) +
          '<div class="bar">' +
          select(
            "revision",
            state.history.map((x) => [
              x.name,
              x.record_key + " · " + x.name + " · " + x.stage,
            ]),
            state.revision,
          ) +
          (editor
            ? bind("promote", "Promote revision", () =>
                ask(
                  "Promote",
                  [field("reason", "Reason", "Data", null, "", true)],
                  (v) => change("promote", { ...v, revision: state.revision }),
                ),
              )
            : "") +
          (owner
            ? bind("publish", "Publish selected revision", () =>
                frappe.confirm(
                  "Make these results available to readers and Pitch Studio?",
                  () => change("publish", { revision: state.revision }),
                ),
              )
            : "") +
          "</div><p>" +
          e(state.reason) +
          "</p>" +
          table(state.history);
      else if (tab === "Approvals")
        h +=
          state.pending
            .map(
              (x) =>
                '<div class="bar">' +
                e(x.kind + " · " + x.record_key + " · " + x.author_id) +
                (owner || role === "Approver"
                  ? ["approve", "reject"]
                      .map((a) =>
                        bind(a + x.name, a, () =>
                          change(a, { doctype: x.doctype, id: x.name }),
                        ),
                      )
                      .join("")
                  : "") +
                "</div>",
            )
            .join("") || "No pending requests.";
      else if (tab === "Prediction") {
        const readiness = state.prediction_readiness || {};
        const count = Number(readiness.monthly_count || 0);
        const remaining = Math.max(0, Number(readiness.monthly_required || 12) - count);
        const cadenceCard = (title, status, note, ready = false) =>
          `<article class="bp-prediction-step ${ready ? "is-ready" : ""}"><div class="bp-prediction-step-top"><strong>${e(title)}</strong><span>${e(status)}</span></div><p>${e(note)}</p></article>`;
        h += '<section class="bp-prediction-readiness"><div class="bp-kicker">FORECAST HISTORY</div><h3>Good forecasts grow from real history.</h3><p class="bp-prediction-reassurance">It is normal for a new business not to have enough history yet. Your planning and forecast tools are useful now; statistical suggestions will become available as closed actuals build up.</p><div class="bp-prediction-steps">' +
          cadenceCard("Daily", "History source not available yet", "Daily actuals are not recorded in this planning ledger, so daily forecasts are not estimated from monthly totals.") +
          cadenceCard("Weekly", "History source not available yet", "Weekly actuals are not recorded here yet. Nothing is inferred by splitting a month into weeks.") +
          cadenceCard("Monthly", readiness.monthly_ready ? "Ready to explore" : `${count} of 12 consecutive months`, readiness.monthly_ready ? `Using closed actuals from ${readiness.history_start} through ${readiness.history_end}.` : `The monthly suggestion becomes available after ${remaining} more consecutive month${remaining === 1 ? "" : "s"} are closed. Missing months do not count as zero.` , readiness.monthly_ready) +
          cadenceCard("Annual patterns", readiness.seasonality_ready ? "Seasonal pattern can be explored" : `${count} of 24 consecutive months`, "The current Prophet model works monthly; it can consider annual seasonality after 24 consecutive closed months.", readiness.seasonality_ready) +
          '</div><p class="text-muted bp-prediction-footnote">Daily and weekly forecasting need records at those time scales. The current statistical model uses monthly actuals only; yearly seasonality is part of that monthly model, not a separate annual forecast.</p>' +
          (readiness.monthly_ready && readiness.prophet_configured
            ? bind("predict", "Explore a monthly suggestion", async () => {
                await change("predict");
                frappe.show_alert("Your monthly suggestion is being prepared.");
              }, true)
            : `<p class="bp-prediction-next">${!readiness.prophet_configured ? "The isolated forecasting service needs to be configured by an administrator before a suggestion can run." : "Keep recording and closing actual months. This view will reflect the additional history automatically."}</p>`) +
          '</section>' +
          state.records["Predictive Forecast"]
            .map(
              (x) =>
                "<h4>" +
                e(x.creation) +
                "</h4>" +
                stats(
                  Object.fromEntries(
                    Object.entries(x.details).filter(
                      ([k]) => k !== "suggestions",
                    ),
                  ),
                ) +
                table(x.details.suggestions) +
                bind(x.name, "Accept revenue suggestion", () =>
                  frappe.confirm(
                    "Replace future revenue totals with these predictions? Negative estimates will be capped at zero.",
                    () => change("accept", { id: x.name }),
                  ),
                ),
            )
            .join("");
      }
      else if (tab === "Team")
        h +=
          '<h3>People with access</h3><p class="text-muted">Invite someone by email and choose what they can do. They only get access after accepting while signed in with that address.</p>' +
          table(state.members, ["account", "responsibility"]) +
          bind("invite_contributor", "Invite a contributor", () =>
            ask(
              "Invite someone to this business plan",
              [
                field("email", "Email address", "Email", null, "", true),
                pick("responsibility", "What can they do?", ["Planner", "Approver", "Reviewer", "Reader"], "Planner"),
              ],
              async (v) => {
                try {
                  await frappe.call({
                    method: "business_plans.invitations.invite",
                    args: { business_id: id, email: v.email, responsibility: v.responsibility },
                    freeze: true,
                  });
                  frappe.show_alert({message: "Invitation sent. Access begins when they accept it.", indicator: "green"});
                  await reload();
                } catch (error) {
                  frappe.msgprint({title: "Invitation not sent", message: e(error.message || "Check the address and try again."), indicator: "orange"});
                }
              },
              "Send invitation",
            ),
            true,
          ) +
          "<h3>Invitations</h3>" +
          (state.invitations?.length
            ? state.invitations.map((invite) => `<article class="bp-invitation-row"><div><strong>${e(invite.email)}</strong><span>${e(invite.responsibility)} · ${e(invite.status)}</span><small>${invite.status === "Pending" ? `Expires ${e(invite.expires_on)}` : `Sent ${e(invite.invited_on)}`}</small></div>${invite.status === "Pending" ? bind("cancel_invite_" + invite.name, "Cancel invitation", () => frappe.confirm("Cancel this invitation? The link will stop working.", async () => { try { await frappe.call({method: "business_plans.invitations.cancel_invitation", args: {business_id: id, invitation_id: invite.name}, freeze: true}); await reload(); } catch (error) { frappe.msgprint({title: "Could not cancel invitation", message: e(error.message || "Try again."), indicator: "orange"}); } })) : ""}</article>`).join("")
            : '<p class="text-muted">No invitations have been sent for this plan.</p>') +
          '<h3>Approval settings</h3>' +
          bind("team", "Manage access", () =>
            ask(
              "Business roles and approvals",
              [
                field(
                  "members",
                  "Current members · one account,role per line",
                  "Small Text",
                  null,
                  state.members
                    .map((x) => x.account + "," + x.responsibility)
                    .join("\n"),
                ),
                field(
                  "independent",
                  "Require independent approval",
                  "Check",
                  null,
                  state.independent,
                ),
              ],
              (v) =>
                change("members", {
                  independent: v.independent,
                  members: (v.members || "")
                    .split("\n")
                    .filter(Boolean)
                    .map((l) => {
                      const [account, responsibility] = l
                        .split(",")
                        .map((x) => x.trim());
                      return { account, responsibility };
                    }),
                }),
            ),
          );
      else if (tab === "AI advisor")
        h += bind("advisor", "Ask about this plan", () =>
          ask(
            "Advice only · no changes to your records",
            [
              pick("feature", "Task", [
                "Interview",
                "Draft section",
                "Assumptions",
                "Variance",
                "Liquidity",
                "Scenarios",
                "Monthly summary",
                "Strategy",
              ]),
              field("question", "Instructions", "Small Text"),
              field(
                "fields",
                "Plan fields to share, comma separated",
                "Data",
                null,
                "business_name, executive_summary",
              ),
              field(
                "include_finance",
                "Send forecast summary, scenarios and latest variances (plus drivers for Assumptions)",
                "Check",
              ),
            ],
            async (v) => {
              const info = await api("advisor_data_disclosure", {
                business_id: id,
                ...v,
              });
              await acknowledgeAIData(info, async () => {
                const out = await api("advisor", { business_id: id, ...v });
                frappe.msgprint(e(out.error || out.result.advice));
              });
            },
          ),
        );
      root.html(h + "</section>");
    }
    root
      .off(".bp")
      .on("click.bp", "[data-bp]", function () {
        actions[this.dataset.bp]?.();
      })
      .on("change.bp", "[data-pick]", function () {
        if (this.dataset.pick === "business") {
          id = frm.bp_id = this.value;
          tab = "Overview";
          reload();
        } else reload(this.value);
      })
      .on("change.bp", "[data-line]", function () {
        const r = model.lines[this.dataset.line];
        r.overrides ??= {};
        if (this.value === "") delete r.overrides[this.dataset.month];
        else r.overrides[this.dataset.month] = this.value;
      });
    await reload();
  }
  frappe.ui.form.on("Planning Desk", { refresh: desk });
})();
