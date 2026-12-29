# Business Plans — product requirements

Draft for review · 28 December 2026

A business owner should be able to open the app on the first working day of a month and answer four questions. What changed? Will we have enough cash? Which decisions need attention? Who is following up?

The same plan follows a business from initial idea through funding, launch, growth and restructuring. An established business can start with historical results and a forecast, skipping the startup questionnaire. Publishing a plan produces a dated edition. Planning continues.

## Scope and product benchmark

Use LivePlan as a reference for coverage. The following links describe the reference product. The release choices and acceptance criteria below are proposals for this app.

| Reference capability | First usable release | Broader target |
|---|---|---|
| [Plan builder](https://www.liveplan.com/features/business-plan-builder) | Guided outline, one-page summary, printed plan | Sector templates and reusable content |
| [Forecasts and scenarios](https://www.liveplan.com/features/financial-forecasts-and-scenarios) | Linked financial statements, budget, rolling forecast, alternative scenarios | More revenue models, sensitivity analysis and break-even tools |
| [Cash planning](https://www.liveplan.com/features/cash-flow-forecast) | Payment timing, monthly cash needs and shortfall warnings | Weekly 13-week cash view |
| [Performance dashboard](https://www.liveplan.com/features/performance-dashboard) | Manual, CSV and native ERPNext General Ledger actuals, variance analysis, KPI trends, recurring reviews | Additional accounting connectors and custom dashboards |
| [Research, validation and funding](https://www.liveplan.com/features) | Evidence, assumptions, funding request and use of funds | Structured idea tests, benchmark comparisons and lender review checklist |

ERPNext remains optional. When installed, Business Plans can read posted General Ledger entries into reviewed planning actuals using explicit company and account mappings. Planning data remains app-owned and does not write accounting transactions back to ERPNext. Other accounting connectors and commercial market data remain future decisions. Pitch Studio includes optional AI assistance.

## First usable release

### 1. Set up and maintain the plan

- **P01** Support multiple businesses with separate access. Set business name, planning owner, fiscal start month, reporting currency, first forecast month, horizon and review schedule. Default to 36 monthly periods with at least 12 future months visible after each roll. Use one currency per business.
- **P02** Offer startup and operating-business paths. Startups can estimate pre-opening costs, capital and launch timing. Operating businesses can load prior monthly results, opening assets, liabilities and equity, including outstanding collections and payments. Flag unbalanced openings before publication.
- **P03** Provide editable prompts for the customer problem, solution, market size, competitors, pricing, sales channels, team, operations, risks, milestones, financial outlook and funding. Allow users to add, reorder, hide and assign sections, attach evidence and comment. Save incomplete drafts. Generate the one-page summary from selected content and current figures.
- **P04** Record each important assumption with an owner, source, date, expected outcome and next check. Link it to a section, forecast input or goal. During review, mark it supported, uncertain or disproved and record the resulting change.
- **P05** Keep business lifecycle, plan publication and monthly close independent. Replace the starter's terminal Final status with editable drafts, review, published editions and archival. Preserve old Final records as dated editions during migration. Show a comparison of changed text, assumptions and totals before publishing.

### 2. Build a financial model people can inspect

- **F01** Provide a monthly grid with annual and fiscal-quarter summaries. Support direct amounts, units × price, growth rates, recurring amounts, start and end dates, seasonal variation and individual month overrides. Show which input produced each number and allow clearing an override.
- **F02** Model direct costs, gross margin, headcount and employer costs, operating expenses, inventory purchases and usage, capital purchases and depreciation, debt draws, principal, interest, owner contributions, distributions and estimated tax payments. Separate cash timing from recognition. Allow same-month or delayed customer receipts and supplier payments.
- **F03** Calculate a linked income statement, balance sheet and cash flow statement. Carry forward balances. Sum flows and use ending balances for period summaries. Compute ratios from underlying totals. Use decimal arithmetic and disclose rounding. Block publication if assets differ from liabilities plus equity or cash movements fail to reconcile to closing cash. Identify the affected month and amount.
- **F04** Show minimum projected cash, first month below the owner's reserve, peak funding gap and the inputs driving it. Define the gap as the largest positive difference between reserve and month-end cash. Never insert automatic borrowing to conceal a shortfall.
- **F05** Freeze an approved budget for a fiscal year. Maintain a separate working forecast. Clone any saved forecast into named alternatives and compare assumptions, sales, profit, cash and funding gaps side by side. Promoting a scenario creates a new forecast revision with author, reason and effective date. Preserve the original budget and prior forecast.

### 3. Run the monthly review

| Step | Required behaviour |
|---|---|
| **R01 · Collect results** | Enter monthly financial and operational results manually or upload CSV. Preview mappings, errors, duplicates and totals. Require explicit confirmation for replacements. Store source, user and import time. Treat missing values as unknown and zero as reported. |
| **R02 · Close** | Check required lines and reconciliations. Lock actuals for the period. An owner may reopen with a reason. Corrections create a new revision and flag affected reviews for reconsideration. Preserve the figures used in earlier reviews. |
| **R03 · Compare** | Show actuals against the approved budget, forecast saved before the period and prior year where available. Offer monthly, quarterly and year-to-date views with drill-down to lines. Report actual minus comparison and divide by the absolute comparison for percentage variance. Show unavailable for zero denominators or missing comparisons. Distinguish favourable expense reductions from revenue declines. |
| **R04 · Decide** | Highlight exceptions using configurable amount or percentage thresholds. Capture cause, decision, owner, deadline and expected impact. Allow an explicit decision to take no action with a reason. Carry unresolved actions into the next agenda. |
| **R05 · Reforecast** | Show closed actuals through the cut-off and projected figures thereafter. Use actual closing balances to start the next month. Extend the horizon, identify copied assumptions needing confirmation and show changes before saving. Preserve the forecast used to judge the month. |
| **R06 · Follow up** | Schedule the next review, notify responsible users in Desk and retain dated minutes with linked figures, decisions and actions. Quarterly reviews revisit strategy, evidence and milestones. Annual reviews create a new budget while retaining previous years. |

### 4. Manage execution and communication

- **E01** Make the landing view show the active business, data cut-off, next review, cash warning, revenue, gross margin, net income, overdue commitments and largest variances. Each item opens the supporting records. Clearly label forecast, actual and mixed periods.
- **E02** Define financial or non-financial goals with a measure, unit, desired direction, target by period, accountable person and milestones. Track due dates, blockers, progress and completion evidence. A missed goal can create a review action.
- **E03** Produce a printable PDF plan, one-page summary, monthly management report and CSV financial exports. Select the edition, scenario, periods and included sections. Label currency and as-of date. Exclude internal comments and private review notes from external editions. Historical exports must use their saved figures.
- **E04** Owners manage access, approve budgets, publish and reopen periods. Planners edit assigned plans and forecasts. Reviewers comment and record recommendations. Readers see authorized editions only. Enforce business scope on records, reports, attachments and exports. Log approvals, revisions and access changes. Warn on conflicting edits.
- **E05** When ERPNext is installed, owners with Project and Task create permission can convert a plan into either an ongoing operations Project or a dated initiative Project. Preview and select non-empty plan sections, open actions and milestones before creation. Map selected items to Tasks, preserve source links and due dates, mark milestones, require Company where ERPNext does, prevent repeat-conversion duplicates and leave later ERPNext edits independent from plan revisions. Keep Business Plans fully usable on Frappe sites without ERPNext.
- **E06** When ERPNext is installed, owners and planners with General Ledger read permission can select a Company, map accounts to planning flows and preview complete monthly periods from posted, non-cancelled ledger entries. Require matching company and plan currency. Bind preview confirmation to a short-lived, user-scoped source snapshot; detect ledger changes before import. Preserve mapping, source range and digest in import history. Require confirmation before replacing actuals and respect closed-period controls. Offer opt-in daily import of newly completed months, flagging changes to existing periods for manual review. Never create or alter ERPNext accounting entries.

## Acceptance walkthrough

1. Create a startup with 10,000 opening cash funded by equity. Sell 100 units at 50 in January, collect in February and pay 3,000 in January operating expenses. With no other activity or tax, January profit is 2,000, cash is 7,000 and receivables are 5,000. February cash is 12,000. Both balance sheets balance.
2. Set a cash reserve of 8,000. January shows a 1,000 gap. Clone a scenario with immediate collection. January cash becomes 12,000 in the clone and stays 7,000 in the original.
3. Freeze January sales budget at 5,000 and save a pre-January forecast of 4,500. Record actual sales of 4,000 on the same payment terms. Show −1,000 (−20%) against budget and −500 (−11.11%) against forecast. February expected receipts become 4,000 after close.
4. Assign a pricing review, change future prices and publish a revised forecast. Reopen the previous meeting and verify the original comparisons remain intact. The next meeting lists the outstanding pricing action.
5. Start a second, established business with an April fiscal year. Import March and April results twice. Verify no double counting, April resets year-to-date totals and missing prior-year figures remain blank. Confirm a reader of the first business cannot open the second business's reports or attachments.
6. Publish a lender edition, change the working narrative and correct a closed month. Verify the old edition still reproduces the original wording and figures, and the correction has an audit trail.

## Delivery order and decisions

Build one complete monthly cycle first using manual amounts, a saved budget, a forecast, actuals, variance review, an assigned action and a revised forecast. Then complete the financial drivers, scenarios, guided writing, imports, permissions and publishing required for the first release. Test permissions before any multi-user pilot.

The proposed defaults still need product review. The most consequential choices are whether weekly cash planning belongs in the first release, whether individual salary lines need separate visibility, and whether budget approval requires a second person. Until resolved, use monthly cash, aggregate staffing costs and owner approval.

## Pitch Studio requirements

The [Pitch Studio guide](pitch-studio.md) defines the configuration and data contract. Pitch authoring can use manual figures or a published Planning Desk revision.

- **PS01** Authors can build or generate a branded 14-section investor, lender, partner, customer or management deck. Individual revisions preserve other slides. Review and source currency gate presentation and editable PowerPoint or PDF export.
- **PS02** Generate and compare three introductions for a selected audience and duration. Show estimated speaking time and let the author edit and choose a preferred version.
- **PS03** Provide eight informal settings, two-person dialogue, objections, alternatives and coaching. Support private, adaptive text rehearsal with repeatable scenarios and feedback.
- **PS04** Administrators control prompt versions and provider routing. Local, one-time provisioned and deployment-managed sites must work independently. Never fall back to another provider on failure.
- **PS05** Generation uses selected plan fields and records revisions. Show stale sources, validate response structure and numeric evidence, and require human verification. AI failure must preserve saved work.

## Financial planning implementation

The [v0.3 Planning Desk guide](planning.md) describes delivered functionality, permissions, conventions, installation and limitations. Requirements above remain the longer-term roadmap. For v0.3, weekly cash is included, staffing is modelled by line, and separation of duties is an owner-controlled option. The library ships only US government examples and original guidance. Cross-application integration remains deferred.
