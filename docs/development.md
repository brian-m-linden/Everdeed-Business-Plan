# Business Development

Business Development is an addition to Planning Desk. It joins business setup, commercial offering design, financing, risks and business plan production while keeping existing financial revisions, validation evidence, funding records and operational integrations in their current systems.

## Establishment workflow

1. Start an establishment record for Canada or another country. Set the province/territory and municipality and identify whether this is a new or operating business.
2. Review twelve areas: ownership and structure; registration; tax; banking; permits; insurance; professional services; premises/equipment; suppliers; employment; intellectual property; and initial operations.
3. Each item begins as **Unknown / Research needed**. That is deliberate: establishment requirements depend on legal form, activities and location.
4. Refresh an allowed official source. Confirm a classification only with an exact passage captured from that source. Mark an item not applicable with a reason, or satisfied with a recorded explanation/evidence.
5. Convert an item to a Planning Action or, when ERPNext is installed and the user has Task creation rights, explicitly create an ERPNext Task.
6. A saved cost estimate can be reviewed by the business owner and added to the working forecast as a new revision. It never changes an approved budget.

Canada source domains are limited to federal, CRA, ISED, province/territory registries and their configured official domains. The federal starting pages are [Canada business registration](https://www.canada.ca/en/services/business/start/register-with-gov.html), [provincial and territorial sole proprietor/partnership registration](https://www.canada.ca/en/services/business/start/register-with-gov/register-sole-prop-partner.html), [CRA business registration](https://www.canada.ca/en/services/taxes/business-registration.html), [permits and licences](https://www.canada.ca/en/services/business/permits.html), [hiring and managing employees](https://www.canada.ca/en/services/business/hire.html), and [Canadian Intellectual Property Office](https://ised-isde.canada.ca/site/canadian-intellectual-property-office/en). A federal source is an entry point, not a finding that a requirement applies. Provincial, territorial and municipal rules must be researched for the specific business. Municipal sources are not fetched automatically; founders confirm and record them manually. Official source content changes over time, so users must refresh it when decisions depend on currency.

## Offerings

An offering record stores its type, customer groups, desired outcomes, pricing approach, price/currency, direct cost, labour, skills/equipment, suppliers, delivery time and practical capacity. An optional validation opportunity link is checked against the same Planning Business.

**Use in forecast** asks for monthly units, start month and whether to include direct costs. It replaces that offering’s previous source-tagged lines in the new revision, retains every previous revision and warns if forecast volume exceeds recorded capacity. Capacity is a comparison, not a block. Only simple monthly revenue and direct-cost drivers are currently generated; personnel scheduling, purchase/inventory, subscriptions with churn and multi-stage production remain modelled through the existing financial assumptions interface.

If ERPNext is installed, a business member with Item creation permission can confirm conversion to an Item. Physical products and rentals create stock Items; service, subscription and project-based offerings create non-stock Items. Business Plans does not create stock balances, manufacturing BOMs, price lists or purchasing documents.

## Capital planning

Capital records separate sources from uses and preserve these statuses: Being considered, Funding application, Conditional offer, Approved commitment and Funds received. A source marked as application/offer/approval is not inserted into the active forecast.

The business owner can select received sources and approve a new working revision. Debt is represented as a draw; founder, grant and equity sources are represented as contribution flows in the current statement engine. Grant accounting/tax treatment is not determined by the app and must be represented in the owner’s tax assumptions. Recorded loan terms produce principal and interest schedules with 1, 4, 12, 26 or 52 payments per year and deferred periods. Users must review the resulting forecast and tax effects.

The loan calculator and sequential equity dilution calculator return scenario data without modifying any forecast or ownership record. Capital uses and received sources are grouped by currency; no currency conversion is performed. Funding shortfall figures count only received sources against recorded uses, so they are a conservative cash view rather than a complete eligibility or financing decision.

## Risks and contingencies

Risks support category, description, evidence/assumption, affected opportunity, scenario, milestone or linked ERPNext Project, mitigation, trigger, contingency, responsible party, review date and residual uncertainty. No composite risk score is calculated. Activating a contingency creates an idempotent Planning Action; it does not change any external ERPNext record.

## Industry models

The planning library includes Professional services, Manufacturing, Retail, Restaurants and food services, Trades and contracting, Software and SaaS, E-commerce, Rental and asset-based businesses, and Other user-defined business. Models supply editable starting drivers, KPIs and operational guidance. Multiple models can be combined as comma-separated industry names in the new-plan wizard. They are illustrative starting points and do not prescribe customer acquisition or marketing behaviour.

## Plan compiler

The compiler creates a reusable presentation profile and an immutable version. A user selects a Traditional or Lean framework, sections, a **published** financial revision, actual periods, reviewed pitch decks and any validation evidence to disclose. Forecast and evidence links are checked against the same Planning Business. Selected private evidence files are verified as private business attachments and copied to the frozen version; original evidence records remain untouched.

The resulting canonical snapshot is hashed with SHA-256 and stored as a Business Development Record. PDF and editable DOCX files are private Frappe attachments. When a published forecast or selected actuals are included, an XLSX contains forecast months, summary values and/or selected actual inputs. A frozen version is not updated when source records later change.

Narrative fields already stored on Business Plan and Plan Section records are compiled as entered; the compiler does not use AI to invent missing sections. Before distribution, the user must review the output for accuracy, suitability and confidential information. Profiles are stored by business and are reusable, while versions preserve each exact output snapshot.

## Frappe and ERPNext behavior

The `Business Development Record` DocType holds business-scoped typed records for the five capability areas. Its permission hooks resolve every record through Planning Business membership. The dedicated Desk adds navigation without replacing Planning Desk. Frappe-only workflows do not import ERPNext modules; Item and Task actions fail with an actionable message when those DocTypes are not installed.

AI is not required for these workflows. Existing configured AI services remain available elsewhere; this expansion adds no provider calls and does not send founder context to an AI service.

## Verification

Standalone tests cover all nine industry starters, combined models, zero-rate and deferred-interest loans, and sequential equity dilution. `tests/site_development.py` exercises the Frappe-only establishment, source confirmation, action handoff, offering-to-forecast, received-loan scheduling, risk and frozen export workflows on a disposable Frappe v16 site.

The establishment catalogue is a guided research list rather than a legal checklist. It does not fully catalogue every municipal, regulated-industry or entity-specific obligation, and does not offer legal, tax, insurance or banking advice. ERPNext Item/Task conversions require live ERPNext verification separately from Frappe-only tests.
