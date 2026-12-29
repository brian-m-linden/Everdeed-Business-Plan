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
    let cat = await api("catalog"),
      id = frm.bp_id || cat.businesses[0]?.id,
      state,
      tab = "Overview",
      model;
    let actions = {};
    const bind = (name, label, fn, primary = false) => {
      actions[name] = fn;
      return button(name, label, primary);
    };
    const reload = async (revision) => {
      cat = await api("catalog");
      const b = cat.businesses.find((b) => b.id === id);
      state =
        b && !b.legacy
          ? await api("view", { business_id: id, revision })
          : null;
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
    const wizard = (legacy) =>
      ask(
        "Create a business plan",
        [
          pick("stage", "Business stage", ["Startup", "Established"]),
          pick("option", "Template", cat.options),
          field(
            "copy_from",
            "Or copy a business you own",
            "Select",
            [
              "",
              ...cat.businesses
                .filter((b) => !b.legacy)
                .map((b) => b.id + " · " + b.name),
            ].join("\n"),
          ),
          field(
            "framework",
            "Framework · blank uses the template",
            "Select",
            "\nTraditional\nLean",
          ),
          field(
            "industry",
            "Industry · blank uses the template",
            "Select",
            "\n" + cat.industries.join("\n"),
          ),
          field(
            "name",
            "Business name",
            "Data",
            null,
            legacy ? cat.businesses.find((b) => b.id === id).name : "",
            true,
          ),
          pick("jurisdiction", "Jurisdiction", ["Neutral", "United States"]),
          pick("currency", "Currency", [
            "CAD",
            "USD",
            "GBP",
            "EUR",
            "JPY",
            "KWD",
          ]),
          field(
            "start",
            "First month, including historical actuals (YYYY-MM)",
            "Data",
            null,
            frappe.datetime.get_today().slice(0, 7),
            true,
          ),
          field("fiscal", "Fiscal start month (1–12)", "Int", null, 1, true),
          field("illustrative", "Include illustrative amounts", "Check"),
        ],
        async (o) => {
          if (legacy) o.legacy = id;
          if (o.copy_from) o.copy_from = o.copy_from.split(" · ")[0];
          const preview = await api("create", { options: JSON.stringify(o) });
          frappe.confirm(
            "<b>" +
              e(o.name) +
              "</b><p>" +
              e(preview.attribution) +
              "</p>" +
              details(preview) +
              "Create this independent plan?",
            async () => {
              id = frm.bp_id = await api("create", {
                options: JSON.stringify(o),
                preview: 0,
              });
              tab = "Overview";
              await reload();
            },
          );
        },
        "Review",
      );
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
    function draw() {
      actions = {};
      const b = cat.businesses.find((x) => x.id === id);
      let h =
        style +
        '<section class="bp"><div class="bar">' +
        select(
          "business",
          cat.businesses.map((x) => [x.id, x.name]),
          id,
        ) +
        (cat.can_create
          ? bind("new", "New plan", () => wizard(false), true)
          : "") +
        bind("refresh", "Reload", () => reload()) +
        "</div>";
      if (!state) {
        root.html(
          h +
            (b
              ? bind("init", "Configure existing plan", () => wizard(true))
              : "<p>Create your first plan or ask the business owner to add you.</p>") +
            "</section>",
        );
        return;
      }
      const { role, result: r } = state,
        owner = role === "Owner",
        editor = owner || role === "Planner",
        read = role === "Reader";
      let tabs = ["Overview", "Statements", "Cash"];
      if (!read) tabs.push("Scenarios", "Approvals", "Reviews");
      if (editor) tabs.push("Drivers", "Actuals", "Prediction");
      if (owner) tabs.push("Team", "AI advisor");
      if (!tabs.includes(tab)) tab = "Overview";
      if (owner)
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
      if (tab === "Overview") {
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
      else if (tab === "Prediction")
        h +=
          bind("predict", "Run Prophet", async () => {
            await change("predict");
            frappe.show_alert("Queued. Reload to see the result.");
          }) +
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
      else if (tab === "Team")
        h +=
          table(state.members, ["account", "responsibility"]) +
          bind("team", "Manage access", () =>
            ask(
              "Business members",
              [
                field(
                  "members",
                  "One email,role per line. Roles are Planner, Approver, Reviewer and Reader.",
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
