# EverDeed Validation

**Informal questions. Rigorous answers. Evidence-backed decisions.**

EverDeed Validation is the ongoing product and business opportunity validation framework inside Business Plans. It helps owners distinguish founder assumptions from customer findings, determine practical product requirements, test commercial demand and record why they proceed, revise, pause or stop.

## Five questions

1. **Who is affected?** Identify specific, reachable people and organizations. Separate users, people experiencing the problem, decision-makers, budget owners, beneficiaries and people carrying adoption risk.
2. **Why does it matter?** Understand frequency, cost, risk, foregone opportunity, existing workarounds, consequences of doing nothing and priority relative to other needs.
3. **What outcomes do they want?** Gather expectations through interviews, observed workflows, purchasing criteria and actual alternatives. Do not substitute founder preference or generated personas for customer input.
4. **What do they need?** Translate desired outcomes into proportionate functional, operational, financial, security, regulatory, integration and support requirements. Test simpler options as seriously as complex ones.
5. **What is it worth?** Separate value created from willingness and ability to pay. Examine budgets, purchasing authority, adoption costs, delivery costs, margins and evidence of commitment.

## Use the validation workspace

Create a validation for a product, service, market entry or other opportunity. Capture claims under the question they address. Mark each claim as an assumption, customer finding, requirement, commercial evidence or unknown. Claims remain unvalidated until a person reviews relevant evidence and records an assessment.

Under **Who is affected?**, use **What are they using today?** to record direct competitors, indirect solutions, current workarounds, internal solutions and choosing to do nothing. Note who uses each alternative, why they keep it, what it already solves, its tradeoffs and any known cost. Link a recorded Validation Evidence item when available. Alternative notes are founder-entered; they are not treated as verified facts merely because they are present in the tracker.

**Compare with AI** can review one alternative against the five questions using its recorded notes and only the Validation Evidence records the user selects. Before sending, the interface shows the configured provider, processing location, retention notice, the alternative notes and selected evidence. AI can organize what appears solved, identify unknowns and suggest a useful question or research step. It does not perform current market research, verify an alternative's claims, create customer evidence or change records. Without selected evidence, the result is explicitly based on unverified founder notes. Editing an alternative or its selected evidence marks the saved AI comparison as based on earlier inputs.

Record evidence with its source, date, relationship to the problem, direction and evidence level. The workspace distinguishes observed behavior, reported statements, documented commitments and commercial commitments. Contradictory findings remain visible. Attachments are private and scoped to the Planning Business.

Plan interviews, workflow observations, prototypes, quotations, pilots or other activities with a hypothesis and a result that would count. Record outcomes against actual evidence. An expression of interest, a purchase commitment and a completed repeat purchase support different conclusions.

## Keep prospective customers in ERPNext CRM

Validation contacts can be recorded separately from evidence. A contact only moves into ERPNext CRM after a user records authorization to store it there and has ERPNext Lead-create permission. Lead creation is idempotent for that validation prospect. EverDeed does not email the person or create a sales commitment.

After the Lead is created, the prospect stays linked to the validation while the CRM relationship continues. Use ERPNext's standard [Lead actions](https://docs.frappe.io/erpnext/lead) to create an [Opportunity](https://docs.frappe.io/erpnext/opportunity) or Customer, then refresh the prospect's CRM stage in EverDeed. CRM links are kept as the lead moves beyond validation; marking an opportunity Proceed does not close or discard the sales relationship. ERPNext remains authoritative for CRM status and conversions. On Frappe-only sites, prospect records still work and the ERPNext actions stay hidden.

The business owner records an append-only decision with its reasoning, unresolved questions and next review date. Available decisions are Proceed, Revise the opportunity, Continue validation, Pause and Stop. A Proceed decision is not a guarantee of profitability; it means the owner has decided the opportunity warrants the next level of work.

## Evidence discipline

Evidence must be relevant to the claim being assessed. Twelve conversations with people who cannot authorize a purchase do not establish twelve organizations' purchasing intent. A successful technical pilot establishes technical or operational findings; by itself it does not establish repeatable demand or sustainable margins.

Record findings that challenge the original idea alongside supportive findings. Keep uncertainty visible. If important evidence is missing, the appropriate next step may be more research rather than a confident conclusion.

## AI assistance

AI can challenge claims, organize the evidence a user selects, highlight contradictions, identify unanswered questions and suggest concrete next validation steps. Before a review, the user sees the configured provider, destination, reported processing location and retention notice, along with the selected evidence. The server rejects quotes that cannot be found in those selected records.

AI-generated personas, interview answers, market estimates and willingness-to-pay estimates are not customer evidence. AI cannot add evidence, change a human claim assessment or decide whether an opportunity proceeds. Its review is stored separately from claims and owner decisions, with provider, model and prompt revision recorded.

## Keep validating

Revisit the questions when the target customer, product, price, market, competitive landscape, regulation or delivery model changes. EverDeed Validation can inform the business plan, forecast, product roadmap, pitch and funding work, while preserving the evidence and decisions that informed each change.

## Opportunity lifecycle and founder-facing status

Each Product Validation is one opportunity and moves independently through **Conceptualize → Prove → Build → Operate**. Its separate state is Active, Paused or Stopped. An owner decision can pause or stop work without deleting evidence; a later decision can resume it. The stage is directional context, not a required sequence. Founders can revisit earlier work, pause, stop or keep working elsewhere. The Planning Desk remains the business-wide plan and finance workspace; this opportunity view adds context and links into it.

The Validation Desk presents a founder-written conversational status with four useful parts: what the team is working out, what its recorded evidence tells it, what remains uncertain or blocked, and one sensible next step. The evidence ledger and claim assessments remain the underlying record. No percentage, readiness score or automatic pass/fail is produced. Stage and Active/Paused/Stopped state changes require an owner decision with rationale; the append-only decision retains supporting and contradictory evidence notes, accepted risks, dependencies and destination stage.

The status view links to Planning Desk, Funding Desk and, where installed, ERPNext CRM. ERPNext project conversion remains available through Planning Desk. Those tools stay optional and do not gate stage movement. Explicit integration actions continue to require review and confirmation.

### Founder engagement and opportunity continuity

Each opportunity also has a separate founder engagement state: **Part-time**, **Full-time**, **Paused** or **Shelved**. Engagement can change in any direction without changing the opportunity's Conceptualize, Prove, Build or Operate stage. Pausing and shelving preserve the opportunity, its evidence, decisions and operational links.

The business owner reviews a proposed opportunity-specific win-flow reorganization before it is applied. The proposal considers the founder's private intake, available time and protected capital, known allocations to other opportunities, selected evidence, open funding applications and linked project commitments. Personal context and detailed tasks stay private to the founder; the shared opportunity shows only a general engagement summary. The exact AI context, provider, destination, reported location and retention details are shown before a proposal request. A manual route remains available without AI.

Mark an open private requirement **Working**, **Met** or **Can't meet · reorganize**. A blocked task and its reason are preserved in the previous flow snapshot. A new route can then be proposed without changing the engagement state. Approved reorganizations retain before-and-after flow versions and record alternatives, commercial concerns and evidence that may need revalidation. A resource or schedule change does not turn contradictory evidence into support; repeated reorganizations that cite the same evidence remain visible as a reason to revise, pause or shelve.

Changing engagement does not alter forecasts, approved budgets, funding applications, ERPNext Projects, Tasks or external commitments. The founder records outstanding commitments before pausing or shelving. On return, dated evidence and assumptions may need checking; historical findings remain available and are not treated as current verification. If a proposed route conflicts with a protected boundary, the system blocks approval and supports a lower-exposure route, pause or shelving.

**Share an update** builds a draft for a team, investor, lender, funding organization or partner from the opportunity's recorded status. The founder can edit and copy it. It includes recorded uncertainty and does not claim that evidence has been independently verified. AI is not required for this feature and cannot change the opportunity state.

In Build and Operate, the status can also name operational setup still needed. It is a founder-maintained explanation rather than an artificial completion checklist. A missing integration or operational record is shown as a practical dependency to investigate, not as a failed validation.
