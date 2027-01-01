(() => {
  const types = [
    "Business Pitch Deck",
    "Business Elevator Pitch",
    "Business Pitch Script",
    "Business Pitch Rehearsal",
  ];
  const esc = (x) => frappe.utils.escape_html(String(x ?? ""));
  const pre = (x) =>
    '<pre style="white-space:pre-wrap">' +
    esc(typeof x === "string" ? x : JSON.stringify(x, null, 2)) +
    "</pre>";
  const call = async (method, args = {}) => {
    const result = (
      await frappe.call({
        method: "business_plans.service." + method,
        args,
        freeze: true,
      })
    ).message;
    if (result?.error) frappe.throw(esc(result.error));
    return result;
  };
  const show = async (connection, discover) =>
    frappe.msgprint(pre(await call("probe", { connection, discover })));
  const acknowledgeAIData = async (doctype, name, feature, action) => {
    const info = await call("data_disclosure", { doctype, name, feature });
    const acknowledgements =
      (frappe.business_plans_ai_ack ??= new Set());
    if (acknowledgements.has(info.policy_signature)) return action();
    const fields = (info.selected_fields || []).map(esc).join(", ") || "none";
    const location = info.data_residency || "Not confirmed";
    const retention = info.retention_notice || "Not confirmed";
    const destinationKind = info.operator_managed
      ? info.provider === "anythingllm"
        ? "Operator-managed AnythingLLM workspace"
        : "Operator-managed destination"
      : "Not marked operator-managed";
    const content = [
      "current draft and request preferences",
      "selected plan fields: " + fields,
      info.include_finance ? "linked forecast figures" : "",
      info.includes_conversation ? "rehearsal conversation" : "",
    ]
      .filter(Boolean)
      .map(esc)
      .join("<br>");
    confirm(
      '<p><strong>This request sends the following information to the configured AI destination:</strong><br>' +
        content +
        "</p><p><strong>Provider:</strong> " +
        esc(info.provider) +
        " · " +
        esc(info.connection) +
        " · " +
        esc(info.model) +
        "<br><strong>Destination:</strong> " +
        esc(info.destination) +
        "<br><strong>Administrator-reported processing location:</strong> " +
        esc(location) +
        (location === "Not confirmed"
          ? " (may be outside Canada)"
          : "") +
        "<br><strong>Provider retention notice:</strong> " +
        esc(retention) +
        "<br><strong>Management:</strong> " +
        esc(destinationKind) +
        (info.provider_terms_url
          ? "<br><strong>Provider terms:</strong> " + esc(info.provider_terms_url)
          : "") +
        "</p><p>Location and retention details are supplied by the administrator and are not verified by this app. Continue?</p>",
      async () => {
        acknowledgements.add(info.policy_signature);
        await action();
      },
    );
  };
  const clean = (frm) => {
    if (frm.is_dirty()) frappe.throw("Save the draft first.");
  };
  const confirm = (message, fn) => frappe.confirm(message, fn);
  function compare(frm) {
    frm.fields_dict.comparison.$wrapper.html(
      '<div class="row">' +
        [1, 2, 3]
          .map((i) => {
            const value = frm.doc["option_" + i] || "";
            const n = (value.match(/\S+/g) || []).length;
            return (
              '<div class="col-sm-4"><b>Option ' +
              i +
              (frm.doc.preferred === "Option " + i ? " ★" : "") +
              "</b> · " +
              n +
              " words · " +
              Math.ceil((n * 60) / 140) +
              " sec" +
              pre(value) +
              "</div>"
            );
          })
          .join("") +
        "</div>",
    );
  }
  function renderCanvas(frm) {
    const canvas = frm.fields_dict.studio_canvas?.$wrapper;
    const table = frm.fields_dict.slides?.$wrapper;
    if (!canvas || !table) return;
    table.hide();
    const slides = frm.doc.slides || [];
    let index = Math.min(frm.__everdeedSlideIndex || 0, Math.max(0, slides.length - 1));
    frm.__everdeedSlideIndex = index;
    const render = () => {
      const slide = (frm.doc.slides || [])[index];
      const cards = (frm.doc.slides || []).map((row, i) =>
        `<button type="button" class="ev-slide-thumb ${i === index ? "active" : ""}" data-slide="${i}"><span>${String(i + 1).padStart(2, "0")}</span><strong>${esc(row.title || "Untitled slide")}</strong><small>${esc((row.body || "Add a few clear lines…").slice(0, 76))}</small></button>`,
      ).join("");
      canvas.html(`<div class="ev-slide-canvas"><div class="ev-canvas-head"><div><span class="ev-eyebrow">Pitch Studio</span><h3>Your story, slide by slide</h3><p>Arrange the story visually, then edit each slide in place. Your slides remain yours to change.</p></div><button type="button" class="btn btn-primary" data-add>＋ Add slide</button></div><div class="ev-canvas-layout"><nav class="ev-slide-rail">${cards || `<div class="ev-canvas-empty">Start with a title, then build the story one slide at a time.</div>`}</nav><main class="ev-slide-workspace">${slide ? `<article class="ev-slide-stage" style="--slide-accent:${esc(frm.doc.accent || "#167a6d")}"><span>${esc(frm.doc.brand || frm.doc.pitch_title || "EverDeed")}</span><h2>${esc(slide.title || "Your slide title")}</h2><p>${esc(slide.body || "Your slide story will appear here.")}</p>${slide.chart_metric ? `<small>Approved figure · ${esc(slide.chart_metric)}</small>` : ""}<footer>${String(index + 1).padStart(2, "0")} <i>/</i> ${String(slides.length).padStart(2, "0")}</footer></article><div class="ev-slide-editor"><div class="ev-editor-title"><div><strong>Slide ${index + 1}</strong><span> · Edit the selected slide</span></div><div class="ev-slide-actions"><button type="button" data-move="-1" ${index === 0 ? "disabled" : ""} title="Move earlier">↑</button><button type="button" data-move="1" ${index === slides.length - 1 ? "disabled" : ""} title="Move later">↓</button><button type="button" data-duplicate title="Duplicate slide">Duplicate</button><button type="button" data-delete title="Remove slide">Remove</button></div></div><label>Slide title<input class="form-control" data-edit="title" value="${esc(slide.title || "")}" maxlength="52"></label><label>Slide content<textarea class="form-control" data-edit="body" rows="5" maxlength="300">${esc(slide.body || "")}</textarea></label><label>Speaker notes<textarea class="form-control" data-edit="notes" rows="3">${esc(slide.notes || "")}</textarea></label><div class="ev-canvas-tip">A clear title and one main idea make a slide easier to present. You can keep adding detail in your speaker notes.</div></div>` : `<div class="ev-canvas-empty ev-canvas-first"><span>01</span><h4>Your first slide is a starting point</h4><p>Add a slide and put down the idea you want your audience to remember.</p><button type="button" class="btn btn-primary" data-add>Add first slide</button></div>`}</main></div></div>`);
      canvas.find("[data-slide]").on("click", function () { index = Number($(this).attr("data-slide")); frm.__everdeedSlideIndex = index; render(); });
      canvas.find("[data-add]").on("click", () => { frm.add_child("slides", { title: "New slide" }); frm.doc.slides.forEach((x, i) => x.idx = i + 1); index = frm.doc.slides.length - 1; frm.__everdeedSlideIndex = index; frm.refresh_field("slides"); frm.dirty(); render(); });
      canvas.find("[data-edit]").on("input", function () { const row = frm.doc.slides[index]; row[$(this).attr("data-edit")] = this.value; frm.dirty(); if ($(this).attr("data-edit") === "title" || $(this).attr("data-edit") === "body") { canvas.find(".ev-slide-stage h2").text(row.title || "Your slide title"); canvas.find(".ev-slide-stage p").text(row.body || "Your slide story will appear here."); canvas.find(".ev-slide-thumb.active strong").text(row.title || "Untitled slide"); canvas.find(".ev-slide-thumb.active small").text((row.body || "Add a few clear lines…").slice(0, 76)); } });
      canvas.find("[data-move]").on("click", function () { const delta = Number($(this).attr("data-move")), next = index + delta; if (next < 0 || next >= frm.doc.slides.length) return; const rows = frm.doc.slides; [rows[index], rows[next]] = [rows[next], rows[index]]; rows.forEach((x, i) => x.idx = i + 1); index = next; frm.__everdeedSlideIndex = index; frm.refresh_field("slides"); frm.dirty(); render(); });
      canvas.find("[data-duplicate]").on("click", () => { const source = frm.doc.slides[index]; const copy = frm.add_child("slides", { title: (source.title || "Slide") + " copy", body: source.body, notes: source.notes, chart_metric: source.chart_metric }); frm.doc.slides.forEach((x, i) => x.idx = i + 1); index = frm.doc.slides.indexOf(copy); frm.__everdeedSlideIndex = index; frm.refresh_field("slides"); frm.dirty(); render(); });
      canvas.find("[data-delete]").on("click", () => frappe.confirm("Remove this slide from the draft?", () => { frm.doc.slides.splice(index, 1); frm.doc.slides.forEach((x, i) => x.idx = i + 1); index = Math.max(0, index - 1); frm.__everdeedSlideIndex = index; frm.refresh_field("slides"); frm.dirty(); render(); }));
    };
    render();
  }
  function present(frm) {
    clean(frm);
    let index = 0;
    const d = new frappe.ui.Dialog({
      title: "Presentation",
      size: "extra-large",
      fields: [{ fieldtype: "HTML", fieldname: "stage" }],
    });
    const render = () => {
      const s = frm.doc.slides[index],
        rows = JSON.parse(frm.doc.chart_snapshot || "[]").filter(
          (r) => r.metric === s.chart_metric,
        );
      const max = Math.max(1, ...rows.map((r) => Math.abs(r.amount)));
      const bars = rows
        .map(
          (r) =>
            "<div>" +
            esc(r.period) +
            " · " +
            esc(r.kind) +
            " &nbsp; " +
            esc(r.currency) +
            " " +
            esc(r.amount) +
            '<div style="height:9px;background:' +
            frm.doc.accent +
            ";width:" +
            (Math.abs(r.amount) * 100) / max +
            '%"></div></div>',
        )
        .join("");
      d.fields_dict.stage.$wrapper.html(
        '<article style="min-height:52vh;padding:4%;background:white;color:#162f40"><b style="color:' +
          frm.doc.accent +
          '">' +
          esc(frm.doc.brand || "Business Plans") +
          '</b><h1 style="margin:28px 0;color:#162f40">' +
          esc(s.title) +
          '</h1><div class="row"><div class="col" style="font-size:20px;white-space:pre-wrap">' +
          esc(s.body) +
          "</div>" +
          (bars
            ? '<div class="col"><b>' +
              esc(s.chart_metric) +
              "</b>" +
              bars +
              "</div>"
            : "") +
          '</div></article><button class="btn btn-default back">Previous</button> ' +
          (index + 1) +
          " / " +
          frm.doc.slides.length +
          ' <button class="btn btn-primary next">Next</button>',
      );
      d.$wrapper.find(".back").click(() => {
        if (index > 0) {
          index--;
          render();
        }
      });
      d.$wrapper.find(".next").click(() => {
        if (index + 1 < frm.doc.slides.length) {
          index++;
          render();
        }
      });
    };
    render();
    d.show();
  }
  async function refresh(frm) {
    const doc = frm.doc,
      type = doc.doctype;
    if (type === types[0]) renderCanvas(frm);
    const button = (text, fn, group) => frm.add_custom_button(text, fn, group);
    if (type === types[1]) {
      compare(frm);
      [10, 30, 60, 90].forEach((v) =>
        button(
          v + " seconds",
          () => frm.set_value("duration_seconds", v),
          "Duration",
        ),
      );
    }
    button("Choose plan context", () => {
      const selected = (doc.selected_context || "")
        .split(",")
        .map((x) => x.trim());
      const fields = [
        "plan_sections",
        "business_name",
        "executive_summary",
        "products_and_services",
        "target_market_and_competition",
        "sales_and_marketing",
        "operations_and_team",
        "financial_projections",
        "funding_needs",
        "milestones_and_risks",
        "figures",
      ];
      const dialog = new frappe.ui.Dialog({
        title: "Plan information for AI",
        fields: fields.map((k) => ({
          fieldtype: "Check",
          fieldname: k,
          label: k.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase()),
          default: selected.includes(k) ? 1 : 0,
        })),
        primary_action_label: "Use selected fields",
        primary_action(values) {
          frm.set_value(
            "selected_context",
            fields.filter((k) => values[k]).join(", "),
          );
          dialog.hide();
        },
      });
      dialog.show();
    });
    if (frm.is_new()) return;
    const args = { doctype: type, name: doc.name, modified: doc.modified };
    const info = await call("status", args);
    if (!info.stale) frm.set_intro("");
    if (info.stale) {
      frm.set_intro(
        "The plan or forecast changed. Compare your draft with the current plan before accepting new figures.",
        "orange",
      );
      button("Refresh sources", () => {
        clean(frm);
        confirm(
          "Update chart figures and mark sources current? Your text will stay unchanged.",
          async () => {
            await call("refresh_source", args);
            frm.reload_doc();
          },
        );
      });
    }
    const generate = async (slide) => {
      clean(frm);
      const feature =
        type === types[0]
          ? slide
            ? "Slide"
            : "Deck"
          : type === types[1]
            ? "Elevator"
            : "Script";
      await acknowledgeAIData(type, doc.name, feature, async () => {
        const out = await call("generate", { ...args, slide });
        confirm(
          pre(out.preview) +
            "<p>Apply this suggestion? This replaces " +
            (slide
              ? "only the chosen slide text"
              : "the current generated content, including manual edits") +
            ".</p>",
          async () => {
            clean(frm);
            await call("apply_preview", { ...args, token: out.token });
            frm.reload_doc();
          },
        );
      });
    };
    if (type !== types[3]) button("Generate draft", () => generate());
    if (type === types[0]) {
      button("Add forecast chart", async () => {
        clean(frm);
        const finance = async (method, args) =>
          (
            await frappe.call({
              method: "business_plans.planning." + method,
              args,
              freeze: true,
            })
          ).message;
        const options = await finance("available_charts", { name: doc.name });
        if (!options.items.length)
          return frappe.msgprint("Publish a revision in Planning Desk first.");
        frappe.prompt(
          [
            {
              fieldname: "revision",
              label: "Published forecast",
              fieldtype: "Select",
              reqd: 1,
              options: options.items
                .map((r) => r.id + " · " + r.label)
                .join("\n"),
            },
            {
              fieldname: "metric",
              label: "Metric",
              fieldtype: "Select",
              reqd: 1,
              options:
                "revenue\nnet_income\ngross_profit\ncash\noperating_profit\ngap\ndebt\nexpenses",
            },
            {
              fieldname: "period",
              label: "First month (up to eight months)",
              fieldtype: "Data",
              default: options.items[0].first,
              reqd: 1,
            },
          ],
          async (v) => {
            await finance("connect_deck", {
              business_id: options.business_id,
              name: doc.name,
              modified: doc.modified,
              ...v,
              revision: v.revision.split(" · ")[0],
            });
            frm.reload_doc();
          },
          "Use approved figures",
        );
      });
      if (!doc.slides?.length)
        button("Add outline", () => {
          info.outline.forEach((title) => frm.add_child("slides", { title }));
          frm.refresh_field("slides");
        });
      else {
        button("Revise slide", () =>
          frappe.prompt(
            [
              {
                fieldname: "slide",
                fieldtype: "Select",
                label: "Slide",
                reqd: 1,
                options: doc.slides
                  .map((s) => s.idx + " · " + s.title)
                  .join("\n"),
              },
            ],
            (v) => generate(doc.slides[parseInt(v.slide) - 1].name),
          ),
        );
        if (doc.reviewed && !info.stale) {
          button("Present", () => present(frm));
          ["pptx", "pdf"].forEach((kind) =>
            button(
              kind.toUpperCase(),
              () => {
                clean(frm);
                window.open(
                  "/api/method/business_plans.export.download?name=" +
                    encodeURIComponent(doc.name) +
                    "&kind=" +
                    kind,
                );
              },
              "Export",
            ),
          );
        }
      }
    }
    if (type === types[3]) {
      if (doc.transcript) {
        const messages = JSON.parse(doc.transcript).map(
          (t) =>
            "<p><strong>" +
            (t.owner ? "You" : "Participant") +
            "</strong><br>" +
            esc(t.owner || t.participant) +
            "</p>",
        );
        frm.fields_dict.conversation.$wrapper.html(
          '<div style="max-height:48vh;overflow:auto;padding:14px">' +
            messages.join("") +
            "</div>",
        );
        frm.fields_dict.conversation.$wrapper.children().scrollTop(100000);
      }
      const turn = async (action, answer = "") => {
        clean(frm);
        await acknowledgeAIData(
          type,
          doc.name,
          action === "turn" ? "Rehearsal" : "Evaluation",
          async () => {
            await call("rehearse", {
              name: doc.name,
              modified: doc.modified,
              action,
              answer,
            });
            frm.reload_doc();
          },
        );
      };
      if (!doc.ended) {
        if (!doc.transcript) button("Begin", () => turn("turn"));
        else {
          button("Reply", () =>
            frappe.prompt(
              [
                {
                  fieldname: "answer",
                  fieldtype: "Small Text",
                  label: "Your response",
                  reqd: 1,
                },
              ],
              (v) => turn("turn", v.answer),
            ),
          );
          button("Coach me", () => turn("coach"));
          button("End and evaluate", () => turn("end"));
        }
      }
      button("Repeat scenario", () =>
        frappe.new_doc(
          type,
          Object.fromEntries(
            [
              "business_plan",
              "pitch_title",
              "scenario",
              "personality",
              "difficulty",
              "audience",
              "tone",
              "objective",
              "knowledge",
              "next_action",
              "selected_context",
              "extra_instructions",
              "duration_seconds",
            ].map((k) => [k, doc[k]]),
          ),
        ),
      );
    }
  }
  if (frappe.pitch_studio_registered) return;
  frappe.pitch_studio_registered = true;
  for (const target of [
    ...types,
    "Business Plan",
    "AI Prompt Template",
    "AI Provider Connection",
    "Business Plans AI Settings",
  ]) {
    if (types.includes(target)) {
      const events = { refresh };
      if (target === types[1])
        ["option_1", "option_2", "option_3", "preferred"].forEach(
          (k) => (events[k] = compare),
        );
      frappe.ui.form.on(target, events);
    }
    if (target === "Business Plan")
      frappe.ui.form.on(target, {
        refresh(frm) {
          if (!frm.is_new())
            types.forEach((t) =>
              frm.add_custom_button(
                t.replace("Business ", ""),
                () =>
                  frappe.new_doc(t, {
                    business_plan: frm.doc.name,
                    pitch_title: frm.doc.plan_title,
                  }),
                "Pitch Studio",
              ),
            );
        },
      });
    if (target === "AI Prompt Template")
      frappe.ui.form.on(target, {
        refresh(frm) {
          if (!frm.is_new())
            frm.add_custom_button("Restore default", () =>
              confirm("Restore this template?", async () => {
                await call("restore", { feature: frm.doc.feature });
                frm.reload_doc();
              }),
            );
        },
      });
    if (
      ["AI Provider Connection", "Business Plans AI Settings"].includes(target)
    )
      frappe.ui.form.on(target, {
        async refresh(frm) {
          const info = await call("configuration");
          if (target === "Business Plans AI Settings") {
            frm.set_df_property(
              "configuration_mode",
              "description",
              esc(info.mode),
            );
            frm.toggle_display(
              [
                "enabled",
                "default_provider",
                "feature_routes",
                "timeout_seconds",
                "max_tokens",
              ],
              info.mode !== "managed",
            );
          }
          if (target === "AI Provider Connection") {
            const origins = info.allowed_endpoint_origins || [];
            frm.set_df_property(
              "endpoint",
              "description",
              origins.length
                ? "Operator-approved endpoint origins: " + esc(origins.join(", "))
                : "No custom endpoint origins are approved by site configuration.",
            );
          }
          frm.set_intro("Configuration mode · " + esc(info.mode), "blue");
          if (info.mode === "managed") {
            frm.disable_form();
            frm.set_intro(pre(info), "blue");
            Object.keys(info.providers || {}).forEach((id) =>
              frm.add_custom_button(id, () => show(id, 1), "List models"),
            );
            Object.keys(info.providers || {}).forEach((id) =>
              frm.add_custom_button(id, () => show(id, 0), "Test connection"),
            );
          } else if (target === "AI Provider Connection" && !frm.is_new()) {
            frm.add_custom_button("Test connection", () => {
              clean(frm);
              return show(frm.doc.name, 0);
            });
            frm.add_custom_button("List models", () => {
              clean(frm);
              return show(frm.doc.name, 1);
            });
          }
        },
      });
  }
})();
