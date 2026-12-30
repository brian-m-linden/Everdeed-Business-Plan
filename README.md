# Everdeed Business Plans

**A business plan should keep working long after the ribbon gets cut.**

Everdeed Business Plans helps owners turn a plan into a living management tool: model the numbers, watch cash, learn from actual results, practise the pitch, and put the next steps to work. It runs in Frappe Desk and stays useful whether or not ERPNext or an AI provider is installed.

## Plan it. Run it. Keep moving.

- **Build a plan you can act on.** Start from Traditional or Lean frameworks and worked SBA examples, then shape the sections around your business.
- **See the financial story.** Build monthly forecasts, linked financial statements, scenarios and a rolling 13-week cash view. Spot funding gaps without hiding them behind automatic borrowing.
- **Keep planning as the business changes.** Save forecast revisions, compare budgets with actuals, close months, record decisions and carry learning into the next forecast.
- **Get ready to talk about it.** Pitch Studio helps create editable decks, elevator pitches and informal practice scripts from the plan. Rehearse conversations and refine your message.
- **Turn the plan into work.** With ERPNext installed, review plan sections, actions and milestones, then create either an ongoing business Project or a time-bounded initiative with Tasks.
- **Keep funding work together.** Funding Desk tracks application stages, official requirements, private evidence, follow-ups and frozen submission packages with source-backed AI review.
- **Validate the opportunity.** EverDeed Validation organizes customer claims, evidence, practical tests and owner decisions around five commercial questions. Compare the alternatives customers already use under **Who is affected?** AI can review the founder's notes against selected evidence without treating suggestions as facts. Prospects can move into ERPNext CRM and stay linked as Leads become Opportunities or Customers.
- **Keep the founder in the plan.** The required **The Founder Is a Person** section turns time, capital, funding timing, personal priorities and unknowns into expandable win requirements. When a route becomes unworkable, AI can suggest a new one from the founder's private context. The founder reviews the suggestion before applying it, and accepted reorganizations retain a clear before-and-after history.
- **Let opportunities keep moving at a human pace.** Part-time, full-time, paused and shelved engagement states are independent of lifecycle stage. A founder can return to an opportunity without losing its evidence or decisions, and can reorganize a blocked requirement while keeping protected time and capital boundaries authoritative.

Financial calculations stay deterministic. AI is optional and can help draft or review material without directly changing approved financial figures. ERPNext Project conversion is also optional; selected work becomes a one-time snapshot, ready for assignment and follow-up in ERPNext.

## Install

From your Bench, replace `SITE` with the target site name:

```sh
bench get-app https://github.com/brian-m-linden/Everdeed-Business-Plan.git
bench --site SITE install-app business_plans
bench --site SITE migrate
```

For an existing installation, update the app checkout, install its Python dependencies into the Bench environment, migrate the site and restart its workers. Test upgrades on a backup first.

Validated with Frappe **16.1.1** and ERPNext **16.0.0**. ERPNext is optional.

After installation, assign **Pitch Author** to authors and open a saved **Business Plan** to enter Pitch Studio. Administrators can configure AI under **Business Plans → Settings → AI Configuration**; AI is off by default.

## Learn more

- [Planning Desk, forecasting and ERPNext Project conversion](docs/planning.md)
- [Founder Capacity and Program Coordination](docs/planning.md#founder-capacity-and-program-coordination)
- [Pitch Studio and AI deployment guide](docs/pitch-studio.md)
- [Funding Desk application workflow and AI source checks](docs/funding-desk.md)
- [EverDeed Validation framework and evidence practice](docs/everdeed-validation.md)
- [Product requirements and financial planning roadmap](docs/requirements.md)
