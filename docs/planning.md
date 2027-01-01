# Planning Desk · v0.3

## Installation and upgrade

Use a backup and staging site for upgrades. This app runs without ERPNext. Validation covered Frappe 16.1.1 both without ERPNext and with ERPNext 16.0.0 installed. Update the app checkout and install its Python dependencies in the Bench environment. Migrate each site, clear its cache and restart web and background processes. From the Bench root, for an existing site named SITE, run

```sh
env/bin/python -m pip install -e apps/business_plans
bench --site SITE migrate
bench --site SITE clear-cache
```

On a Bench managed by uv, substitute `uv pip install --python env/bin/python -e apps/business_plans` for the pip command. Do not delete an installed app's existing tables during upgrades. Roll back by restoring the matching site backup and app version together.

Site migration adds a planning business owned by each existing plan's author. Choose **Configure existing plan** in Planning Desk to initialize its finances. Existing text, manually entered figures, presentations and chart snapshots stay in place. Use **Actuals → Map legacy figures** to explicitly map individual amounts to flows and periods. Never import a past projection as an actual result. Currency must match.

### Prophet worker

Provision a separate Python 3.12 environment accessible to the long-queue worker. The following example uses uv on the worker host. Use an absolute path appropriate for your installation and deploy the same files on every worker.

```sh
uv venv --python 3.12 /opt/business-plans-prophet
uv pip install --python /opt/business-plans-prophet/bin/python -r apps/business_plans/business_plans_finance/predict-requirements.txt
bench --site SITE set-config business_plans_prophet_python /opt/business-plans-prophet/bin/python
bench worker --queue long
```

If the supervisor already runs the long queue, restart it instead of starting another worker. Keep that executable under deployment control. The worker rechecks site membership and revision identity before storing output. Prediction uses monthly values locally. No external AI credentials are required.

## First plan

1. Give pitch authors the **Pitch Author** role. The business owner can invite contributors by email from the plan’s **Team** tab and choose Planner, Approver, Reviewer or Reader. Invitation links expire after 14 days. The invitee must sign in with the invited address and accept before membership is added; acceptance grants the app’s **Planning User** Desk role and applies the selected business role. Existing site users can accept directly. New invitees can create an account if site sign-up is enabled; otherwise a site administrator must create the account first. Business membership checks continue to control access to each plan.
2. Search Desk for **Planning Desk**. Choose **New plan**. Select startup or established, a framework, industry and jurisdiction. For an established business use the first month of your historical series. Select CAD, USD, GBP, EUR, JPY or KWD and the first month of your fiscal year. No exchange conversion is applied.

## Contributors and roles

The owner invites a person by email from **Team**. The invitation email opens a review page showing the business, assigned role and expiry date. Access is added only after the invitee accepts while signed in with that email address. Owners can cancel a pending invitation. Invitations are business-scoped; accepting one does not add the invitee to other businesses.

Roles are Planner (prepare plans and forecasts), Approver (independent approvals where enabled), Reviewer (reviews and follow-up) and Reader (published information). The site-level **Planning User** role makes the app available in Desk; the business role and membership checks govern the invitee’s access to this business. A new account can be created during acceptance only when Frappe site sign-up is enabled.

### The Founder Is a Person

Every Planning Desk user completes this required intake for each Planning Business before using its planning tabs. Record available time, startup capital and protected funds, when business income or funding may be needed, personal priorities the business must respect, and the important unknowns with a next step for checking them. Estimates are acceptable. Unknown answers remain visible and become work to investigate. The intake is private to the signed-in founder within that business.

The five answers create expandable win requirements with tasks and clear evidence of progress. Mark a task **Working** or **Met** as the work moves forward. If a task cannot be met, choose **Can’t meet · reorganize** and explain the constraint. Business Plans shows the exact private context going to the configured AI destination, including reported location and retention details. AI proposes tasks for that flow point. Review and apply the route to save it; cancelling leaves the existing flow unchanged. If AI is unavailable, the founder can create a replacement route manually.

Each applied reorganization records the trigger, reason, the founder-context snapshot used, prior and new flow snapshots, AI provider, model and prompt revision where applicable. Completed tasks remain in the history, while replaced open tasks are marked superseded. Updating intake answers preserves the current task route and asks the founder to review it. They can confirm that the existing route still fits or reorganize a task that no longer does.

### Founder Capacity and Program Coordination

Planning Desk keeps **Time** and **Administrative effort** visible as two capacity indicators. They use the available weekly hours already recorded in **The Founder Is a Person** and actual activities entered for the selected period. Expected work is shown separately; unrecorded activity is never inferred. Administrative effort is a subset of total time, not an additional amount. Open **Founder Capacity & Coordination** to compare expected and actual commitments, inspect consumption by activity, commitment, opportunity, organization, program or category, and review potential duplicate work. Matching work keys identify a possible reuse opportunity and do not assign fault.

Capacity activities, commitments, supporting files, requests and history are private to their founder and Planning Business. Organization and program profiles record participation requirements, expected commitments, available services, coordination contacts and official sources. Formal cooperating organizations complete the required contact and resolution details during profile onboarding. Profiles provide shared reference information; they do not report founder activity to an organization.

Use **Coordination Requests** to record a clarification, assistance request, schedule change, accommodation, reporting consolidation, commitment change or concern. Add founder-recorded responses and resolutions to keep the history together. Business Plans does not contact organizations or governing bodies.

To share information, create a **Coordination Summary**, select the intended organization, program and planning artifacts, choose whether to include capacity and commitments, review the generated snapshot, and confirm consent. The summary is frozen with a hash and downloaded for the founder to review and share. Only commitments associated with the selected recipient are included. No summary is sent automatically. Detailed source records can be exported from the founder's account on request.

Run `bench --site SITE execute tests.site_coordination` on a disposable Frappe v16 site after migration to verify period indicators, activity attribution, duplicate-work signals, consent parsing, recipient-scoped commitments, frozen exports and request history.
3. Review the template and optional illustrative figures. Copying a business you own inherits its current model and calendar. The new copy has independent records, membership, periods and budgets.
4. Use **Open business plan** to edit the sections. The library contains blank Traditional and Lean frameworks and three historical [SBA examples](https://www.sba.gov/document/support-sample-business-plans/). Financial scenarios are original examples and should be replaced with the owner's estimates. See the [source manifest](../business_plans_library/sources.txt). No Canadian template content ships with this version.
5. Use **Drivers** to edit a line, add a driver or override monthly totals. Blank cells use calculated values. The grey figures and drill-down show the last saved calculation. Save a revision to recalculate before changing business or leaving. Use **Opening & rates** for opening balances, reserve, credit limit, annual loan and credit rates, tax estimate, settlement defaults and forward horizon.
6. **Scenarios** compares the most recent results for each name. Optimistic and pessimistic examples adjust unit prices by +15% and −15%. Select a saved revision to inspect it or use it as the starting point for a named alternative. Promoting applies its assumptions to current closed history. Publishing makes the selected revision visible to readers and eligible for Pitch Studio.
7. From the plan, create a deck, save it and select **Add forecast chart**. Select a published revision, metric and starting month. The linked financial series spans up to eight months. Selecting another series replaces that link. Legacy manual series remain available. Recheck the draft after source changes. To use newer figures explicitly select the new published revision. Review and save before presenting or exporting.

## ERPNext Project conversion

When ERPNext is installed, a business owner with ERPNext Project and Task create permission can choose **Create ERPNext Project** from the Planning Desk. Choose **Ongoing** for continuing business operations or **Initiative** for a project with a defined start and end date. The dialog proposes one top-level Task for each non-empty plan section, plus open Planning Actions and Business Milestones. Review and select the work to carry over, adjust the Project title and dates, and select a Company when the site requires one. Section narratives remain as their Task descriptions. Business Milestones become milestone Tasks, and existing action and milestone due dates carry over. Copied text is visible under the resulting ERPNext Project and Task permissions.

The conversion is an explicit snapshot. It records the source plan and selected planning items in a private Planning Project Link, serializes conversion per business, and enforces a database-unique idempotency key for each business, mode and title. It does not overwrite ERPNext work when the plan changes. Assign people and add dependencies in ERPNext after conversion. Financial forecasts and budgets are not copied into Project costing. Sites without ERPNext retain all existing Business Plans functionality and do not show the conversion action.

## Calculation conventions

The [finance package](../business_plans_finance/__init__.py) adapts the OpenVariance statement model and Finbot schedules. [Attribution and versions](../business_plans_finance/NOTICE.txt) accompany the code. All forecasts use one authoritative decimal ledger. Monetary postings round half up to the currency precision. Rates use percentages, growth is per month and seasonal factors run January to December. Quantities multiply prices, hourly rates or subscription prices. Salary is annual per employee. Hourly personnel hours are per pay event. Benefits and employer costs are a combined percentage. Biweekly and weekly schedules follow the starting date, including extra pay dates. Semimonthly defaults to the 15th and month end. Annual recurrence uses the start month.

Use positive amounts and choose the appropriate flow. Direct costs are expensed immediately. Inventory purchases increase stock and consumption releases stock to cost of sales. Enter explicit loan and facility draws and repayments. Interest uses opening debt times annual rate divided by twelve. Borrowing never happens automatically. Asset purchases depreciate straight-line from the acquisition month with a final rounding adjustment. Disposal proceeds and remaining book value affect pretax income. Record depreciation on opening assets separately. Estimated tax applies to positive monthly pretax income with configurable payment timing. This is management planning, with no statutory payroll, tax filing or foreign exchange calculation.

Opening assets must equal liabilities plus equity. Default opening receivables and payables settle at plan start unless dated. Weekly cash uses the same dated events as the monthly model, rebased to today within the forecast horizon or to the first open period otherwise. Calendar summaries sum flows and take closing balances. Fiscal year labels use the starting year. Break-even sales use the period's gross margin and fixed operating costs. Runway uses the current month's operating cash burn. Working-capital days use 30-day approximations.

## Close and review

Freeze the annual budget by entering the first fiscal month of a complete, open 12-month window. Each budget retains its own figures. The owner can approve directly or require a distinct approver. Pending approvals are tied to the working revision. Reject and resubmit superseded requests.

Enter monthly actuals manually, upload a CSV, or sync posted ERPNext General Ledger entries. Map source headings to flow names. This example uses the four mandatory columns alongside the period.

```csv
period,revenue,direct,payroll,expenses
2025-01,4000,0,0,3000
2025-02,5200,100,1000,2000
```

Use explicit zeros. Blank mapped amounts and duplicate periods are rejected. Omitted optional flows make no postings, while interest, depreciation and tax estimates continue to be calculated unless their actuals are supplied. Actuals are monthly totals. The first driver of each type supplies timing defaults. Actual payment dates inferred from monthly data are estimates. The preview marks duplicates and replacements. Closed rows cannot be replaced until reopened.

### ERPNext accounting sync

On an ERPNext site, open **Actuals → Sync ERPNext actuals**. Select a Company and a complete month range, then map ledger accounts to planning flows. Required income statement flows are revenue, direct costs, expenses and payroll. Optional mappings include purchases, consumption, assets, financing, interest, tax and depreciation. Only posted, non-cancelled General Ledger entries for the selected Company and mapped accounts are read. The Company currency must match the planning currency. Current and future months are excluded so partial periods do not become actuals.

The preview shows monthly values, existing-period conflicts, ledger row and voucher counts, and a digest of the source rows. Confirming imports creates the same versioned Financial Actual records used by CSV and manual entry. A short-lived preview token is bound to the business and user; the ledger is re-read before import and the operation stops if it changed. Existing values require confirmation to replace, and closed periods must be reopened first. Import history retains Company, date range, account mapping, currency, row counts and source digest. Repeating an unchanged sync is a duplicate and does not create another actual revision.

The account mapping dialog has an opt-in **Enable daily sync** setting. With the Frappe scheduler active, it imports newly completed months using the saved Company and mapping. It never replaces an existing actual automatically. When posted ledger entries change an already imported month, that month is flagged for review in the next mapping dialog; run a manual preview to compare and confirm a replacement. Scheduler failures are recorded in Frappe Error Log.

This integration reads ERPNext; it does not write to ERPNext accounting. It imports mapped activity flows, not a full trial balance, subledger detail or account-by-account balance sheet. Keep ERPNext as the accounting system of record. Planning's statements continue to apply the planning model's settlement and reconciliation logic. Net-negative flow totals, such as a month dominated by refunds or contra accounts, are flagged for mapping review rather than silently converted.

Close months in sequence. The comparison retains the budget, the working forecast immediately before close and prior-year data where available. Percentage variance uses the absolute comparison as denominator. A missing comparison or zero denominator has no percentage. The display highlights variances of at least 10%. To correct history reopen from the latest period backwards with a reason, replace inputs, then close in order. Previous reviews remain available. **Reviews** records decisions, due dates and follow-up for weekly, monthly, quarterly and annual work. Readers receive the latest published results only.

**Prediction** uses monthly actuals only. The Prediction tab shows history readiness before a suggestion is available: 12 consecutive closed months enable monthly trend suggestions, and 24 enable annual seasonality in that monthly model. A gap breaks the consecutive run; missing periods are not treated as zero. Daily and weekly forecasts are not available because this ledger does not record actuals at those time scales. Monthly totals are never split into invented daily or weekly activity. This is normal while a business builds its history, and statistical suggestions remain optional; the assumption-driven forecast is available in the meantime. Prophet fits a historical training prefix for the backtest and refits the newest consecutive monthly run for the forward prediction. Compare mean absolute error and bias with the baseline. The lower and upper estimates describe an 80% model interval. Accepting creates a revision with total revenue predictions, caps negatives at zero and applies the first revenue driver's collection terms. **Return to revenue drivers** removes these overrides on the next save.

**AI advisor** is optional. Only the business owner can send selected narrative fields and opt into sharing financial summaries. The assumptions review includes individual driver lines when enabled. Advice has no write path to the model. Enter changes explicitly and save to recalculate.

## Verification

On disposable sites only, run the Pitch Studio checks in [the existing guide](pitch-studio.md) plus the following from the Bench root. The tests use sites named studio.local and second.local. Configure the isolated interpreter as shown above.

```sh
export PROPHET_PYTHON=/opt/business-plans-prophet/bin/python
env/bin/python -m unittest discover -s apps/business_plans/tests -p 'test_*.py'
node apps/business_plans/tests/desk.cjs
cd sites
../env/bin/python < ../apps/business_plans/tests/site_finance.py
../env/bin/python < ../apps/business_plans/tests/site_prediction.py
```

For the optional ERPNext integrations, also run `site_optional_erpnext.py` and `site_engagement.py` on a Frappe-only site named `plain.local`, and run `site_erpnext_project.py`, `site_erpnext_accounting.py` and `site_erpnext_crm.py` on a site named `erp.local` with ERPNext installed. These checks cover Project conversion, task mapping, ledger preview, source-change detection, repeated sync, the prospect-to-Lead handoff, all founder engagement transitions, shared founder resource limits, same-state task reorganization and the no-ERPNext path.
