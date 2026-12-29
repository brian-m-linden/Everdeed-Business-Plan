# Funding Desk

Funding Desk keeps a business's funding applications, requirements, documents and follow-ups together. It runs inside Frappe Desk and does not require ERPNext.

## Start an application

Open **Funding Desk**, select a Planning Business and track an application against one of the 15 seeded Canadian starter organizations or a private channel you add. Seeded entries are organization/program starting points with official URLs; they do not claim that an application is eligible or that a checklist is current. User-created organizations and channels are private to the business that created them.

Each application records its funding amount and purpose, timing, deadline, contact, owner, plan, forecast revision, actuals period and pitch deck. Move it through Researching, Fit Review, Preparing, Internal Review, Ready to Submit, Submitted, Under Review, Information Requested, Approved, Declined, Withdrawn and Closed. Calls, messages, decisions and follow-ups appear in its activity history. Tasks can be assigned and completed from the application.

## Official requirements and AI review

Select **Refresh official requirements** to fetch the channel's saved official URL, or use the configured official-source search adapter when a channel has approved domains but no URL. Sources must use HTTPS, match the channel's official-domain list and be publicly reachable. Redirects, private destinations, unreadable documents and unverified results are rejected. If the app cannot capture a current source or verify an exact source quote, it stops and says manual research is required.

Captured source text and its URL, retrieval time and content hash are retained. AI-extracted requirements remain provisional until the business owner confirms each one. An owner can add a requirement from manual research by providing the official URL and an exact quote that the server verifies against the current source. Ambiguous requirements must be researched and classified before submission readiness.

For document review, select the specific private files to share. Before the request, the Desk shows the configured provider, model, destination, reported processing location and retention notice. The review includes only selected files and the application's linked plan, forecast, actuals and pitch deck. It saves suggested findings with the selected evidence IDs; it never edits application documents or financial records. Unsupported file formats, missing citations, unverified evidence quotes and incomplete requirement coverage fail closed with a manual-research message.

The optional site search adapter uses this site configuration contract:

```json
{
  "business_plans_funding_search": {
    "endpoint": "https://search-gateway.example/api/search",
    "allowed_endpoint_origin": "https://search-gateway.example",
    "api_key_env": "BUSINESS_PLANS_FUNDING_SEARCH_KEY"
  }
}
```

The endpoint receives a JSON POST with `query` and a `domains` array and must return `{"results":[{"title":"...","url":"https://...","snippet":"..."}]}`. Search results are accepted only from a channel's official domains and each result is fetched and checked before AI sees it. The endpoint must be operator-approved and the optional API key is resolved from the site's process environment. If no adapter is configured, users can still provide official URLs or requirements manually; automated discovery reports that manual research is required.

## Private documents and packages

Add evidence from the application using **Add private document**. Files are kept private and can be reused across applications for the same Planning Business. They cannot be listed or downloaded through this feature by members of another business. Supported text review formats are PDF, DOCX, PPTX, XLSX, CSV, Markdown and text, up to 12 MB per file.

Only the business owner can confirm requirements and mark an application ready. Readiness refreshes official sources and requires every required item to have confirmed source text and supported evidence; conditional requirements must be assessed. Optional items do not block readiness. A changed official source reopens affected requirements for confirmation.

After readiness, the owner can create a frozen private ZIP package containing the requirement/source snapshot, linked plan, forecast revision, available actuals through the selected period, pitch deck and evidence files. The package preserves hashes and record IDs. It does not submit the application. The owner submits it through the funder's channel and records the method and time in Funding Desk.

## Permissions

Funding records and files follow Planning Business membership. Owners, planners, approvers and reviewers can prepare and update applications; all business members with Planning Desk access can read the records allowed by their business role. Only the owner can confirm AI requirements, mark ready, create the final package and record submission. Site managers can maintain seeded channels. AI connection and usage records keep their existing administrator permissions.
