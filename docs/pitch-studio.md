# Pitch Studio

## Author workflow

Save a Business Plan. Under **Pitch Studio**, choose a deck, elevator pitch, script or rehearsal and save the new record. Pitch Authors can read and edit their own plans and pitch records. System Managers administer connections and templates. Site operators with database or Administrator access remain privileged.

**Choose plan context** selects plan fields for AI. Initially only the business name and executive summary are selected. The server intersects the selection with the active template's permitted fields. Preferences and author instructions also travel with the request, along with the chosen slide and notes during revision or the conversation during rehearsal. Remove sensitive information from selected content before sending. Provider retention and access policies apply.

- **Deck** — Add the outline or create rows manually. Drag rows to reorder. Edit titles, body copy and speaker notes. Set brand text and a dark accent colour. Generate draft offers a replacement for the entire deck. Revise slide replaces that slide's text and notes while keeping its chart. Preview suggestions expire after 15 minutes and cannot be applied after the plan or draft changes.
- **Charts** — Enter amounts in the plan's Figures table in display order. Use one row per metric, period and actual or forecast classification. Set Chart Metric on a slide to the exact metric name. Each chart supports one currency and up to eight rows. These are manually supplied amounts. Use Add forecast chart to link a published Planning Desk revision instead.
- **Review** — Save edits first, then check Reviewed and save again. Review resets after content changes. Present and export become available on a reviewed, current deck. The PPTX contains editable charts and private speaker notes. Check notes before sharing. The PDF omits notes. Split long slides before export. Use at most 52 title characters, 48 brand characters and ten body lines. PDF rendering uses DejaVu Sans when installed and Helvetica otherwise.
- **Elevator pitch** — Choose a preset duration or enter seconds. Compare the three editable options and select a favourite. Speaking time assumes 140 words per minute.
- **Script** — Select a setting and audience. Add tone, knowledge, objective, desired next action and extra guidance. Edit the resulting conversation, alternatives and coaching.
- **Rehearsal** — Choose a personality and difficulty. Begin, reply, request coaching or end for an evaluation. Repeat creates a fresh session. No voice data is collected.

Opening a pitch compares its saved plan timestamp and financial fingerprint with the current plan. Review changes before using Refresh sources. This updates chart snapshots without rewriting prose. Prior generation metadata remains attached. Review all factual claims. Numeric checks reject unfamiliar numeric tokens but cannot prove the meaning, units or accuracy of a claim.

## Local administration

Open **Business Plans → Settings → AI Setup** to add a provider, test the connection, choose a default, and optionally route individual features through another saved connection. Connection names are used only inside this site. Model identifiers stay configurable. Azure uses a deployment name; AnythingLLM uses a workspace slug. Custom and self-hosted server origins must be approved by the site operator. Provider credentials are stored in Frappe Password fields and are never returned to the browser.

The same page lets administrators turn AI on or off, set a request timeout (1–300 seconds), set a response length (64–32768 tokens), and record reported processing location, retention and provider privacy information. Connection tests send a generic message and may incur a provider charge; they do not send plan or founder information. Managed deployment settings are visible but read-only. The lower-level **Business Plans AI Settings** and **AI Provider Connection** records remain available to site administrators, but the guided page is the normal configuration path. The usage log excludes prompts and responses. An unreported token count or unconfigured rate can produce a zero estimate.

| Type | Connection details |
|---|---|
| openai, anthropic, gemini, mistral, openrouter | API key and provider model ID. Gemini uses the bare model name. |
| azure | HTTPS resource root, deployment, API version and key. Use a chat deployment supporting max_completion_tokens. |
| anythingllm | Server root, dedicated workspace slug and API key. Uses workspace query mode with the workspace model. Configure output limits on the workspace. |
| compatible | OpenAI-compatible base URL including its API prefix, model and optional key |
| ollama | Server root, model and optional proxy bearer token |

Built-in public providers use fixed HTTPS endpoints. Every custom endpoint, including AnythingLLM, Ollama, Azure and OpenAI-compatible URLs, must match an exact origin in the site operator's `allowed_endpoint_origins` list. This applies to local, provisioned and managed modes. An explicitly approved internal origin may use HTTP; use HTTPS for remote endpoints. Provider connection forms cannot change the allowlist. Keep network egress restricted to the same approved destinations. For AnythingLLM use separate tenant workspaces and avoid unrelated documents. Provider model lists and structured output quality vary. The app requires plain JSON conforming to the template and rejects malformed responses without switching providers.

Each provider connection has administrator-reported **Data Processing Location**, **Provider Retention Notice**, **Operator-managed Destination**, and provider terms URL fields. The author sees these details, the provider/model and selected context before the first AI request in a browser session. Unconfirmed location is described as potentially outside Canada. The app records the reported location and retention notice with AI usage, but does not verify provider claims.

**AI Prompt Template** holds six pitch, eight planning, two funding and one validation prompt. Edit the instructions and permitted context, deactivate a feature or restore its default. Saving creates a new revision. The output shape and safety rules are enforced by the app.

## Site deployment

Omit business_plans_ai for local mode. For managed operation, add a site-specific block to the site's configuration. Use secrets supplied to that site's processes by the deployment system. Never place API keys in this JSON.

```json
{
  "business_plans_ai": {
    "mode": "managed",
    "enabled": true,
    "timeout_seconds": 60,
    "max_tokens": 4096,
    "default_provider": "primary",
    "allowed_endpoint_origins": [
      "http://anythingllm.lgf.internal:3001"
    ],
    "providers": [
      {
        "id": "primary",
        "type": "anythingllm",
        "endpoint": "http://anythingllm.lgf.internal:3001",
        "workspace_slug": "site-a-business-plans",
        "secret_ref": "SITE_A_BUSINESS_PLANS_AI_KEY",
        "data_residency": "On-site / self-hosted",
        "retention_notice": "Operator-managed workspace; retention configured by LGF.",
        "operator_managed": true,
        "provider_terms_url": "https://internal.example/policy"
      }
    ],
    "feature_routes": {
      "Deck": {"provider": "primary", "model": "<deck-model-id>"}
    }
  }
}
```

Additional provider keys are endpoint, deployment, api_version, workspace_slug, data_residency, retention_notice, operator_managed, provider_terms_url, input_per_million and output_per_million. `allowed_endpoint_origins` must be a list of scheme/host/port origins with no path. Use unique environment variable names per site on shared workers. Isolate worker environments if deployment operators cannot trust each other. Keep site configuration under operator control. Do not put tenant secrets in common site configuration.

**Managed** resolves configured references on each request, prevents local changes and fails closed for invalid connections. Rotate environment secrets and restart affected processes to load the new environment. No app reinstall is required. Removing the entire block restores local mode, so retain the block with enabled set to false to disable a managed site.

**Provisioned** uses the same schema with mode set to provisioned. Installation or migration imports settings once into encrypted site Password fields. Later migrations preserve local changes. Rotate through the local connection form after handoff. Provision before any conflicting local connection IDs exist.

## Verification

From the Bench root, run the following only on disposable sites named studio.local and second.local with the app installed. The isolation test commits temporary records and restores the shipped Script prompt. The smoke test writes sample exports under /tmp. No test requires a live credential.

```sh
env/bin/python -m unittest discover -s apps/business_plans/tests -p 'test_*.py'
cd sites
../env/bin/python < ../apps/business_plans/tests/site_smoke.py
../env/bin/python < ../apps/business_plans/tests/site_permissions.py
../env/bin/python < ../apps/business_plans/tests/site_isolation.py
```
