PROVIDERS = [
    "openai",
    "anthropic",
    "gemini",
    "azure",
    "mistral",
    "openrouter",
    "anythingllm",
    "compatible",
    "ollama",
]
OUTLINE = [
    "Company introduction",
    "Problem",
    "Solution",
    "Market opportunity",
    "Products and services",
    "Business model",
    "Competitive advantage",
    "Marketing and sales strategy",
    "Traction and milestones",
    "Management team",
    "Financial projections",
    "Funding requirements",
    "Use of funds",
    "Closing and next steps",
]
SCENARIOS = [
    "Social gathering",
    "Potential customer",
    "Unexpected investor encounter",
    "Banker",
    "Networking event",
    "Prospective business partner",
    "Friends or family",
    "Sceptical listener",
]
CONTEXT = [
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
]
INPUTS = [
    "audience",
    "objective",
    "tone",
    "knowledge",
    "next_action",
    "duration_seconds",
    "scenario",
    "personality",
    "difficulty",
    "extra_instructions",
]
PROMPTS = {
    "Deck": (
        "Prepare one concise presentation slide per heading in order. Lead with the audience's needs. Include speaker notes and explicitly flag missing evidence.",
        '{"slides":[{"title":"...","body":"...","notes":"..."}]}',
    ),
    "Slide": (
        "Revise just the supplied slide for this audience. Keep supported claims and include useful speaker notes.",
        '{"title":"...","body":"...","notes":"..."}',
    ),
    "Elevator": (
        "Create a natural spoken introduction to this business using the supplied business plan. Explain who the business serves, what problem it solves, how it solves that problem and why that matters. Tailor the language to the intended audience and requested speaking duration. Avoid unnecessary jargon, exaggerated claims and unsupported statistics. End with an appropriate conversational opening or next step. Provide three distinct alternatives.",
        '{"alternatives":["...","...","..."]}',
    ),
    "Script": (
        "Create a realistic informal conversation between the business owner and the selected audience. Begin with a natural social interaction and introduce the business gradually. Include genuine curiosity, interruptions, misunderstandings, objections and follow-up questions where appropriate. Suggest concise responses grounded in the business plan. Include alternative responses and a natural way to continue the relationship. Avoid making the conversation sound like a rehearsed sales presentation.",
        '{"setting":"...","roles":"...","dialogue":"...","objections":"...","responses":"...","coaching":"..."}',
    ),
    "Rehearsal": (
        "Play only the other participant. Stay in character, adapt to the latest answer and ask exactly one relevant question. Do not coach.",
        '{"reply":"...?"}',
    ),
    "Evaluation": (
        "Coach the owner on the supplied conversation. Cite their wording. Address clarity and conciseness, audience relevance, confidence conveyed through wording, differentiation and value, objections, accuracy against the plan and closing. Give specific improvements. Mark unobserved skills as such.",
        '{"feedback":"..."}',
    ),
    "Funding requirements": (
        "Extract only explicit funding application requirements from supplied official source text. Classify each as Required, Optional, Conditional or Unclear. Quote a contiguous passage exactly and identify its source URL and page, section or question. Do not infer missing requirements.",
        '{"requirements":[{"requirement":"...","type":"Required","quote":"...","source_url":"...","location":"...","note":"..."}]}',
    ),
    "Funding review": (
        "Compare confirmed requirements with only the supplied selected documents and linked business information. For each requirement return Supported, Partly supported, Missing, Conflict found or Out of date. Cite the selected evidence ID and exact text excerpt when present. Do not invent facts or claim a document satisfies a condition without evidence. Mark uncertainty and manual research needs with a concrete research task.",
        '{"findings":[{"requirement_id":"...","status":"Supported","evidence_id":"...","evidence_quote":"...","note":"...","suggestion":"...","needs_research":false,"research_task":"..."}]}',
    ),
    "Validation review": (
        "Challenge the five-question product validation using only the supplied claims and explicitly selected evidence. For each question, distinguish assumptions, reported statements, observed behavior, documented commitments and unknowns. Identify contradictions, evidence gaps, and a concrete next validation step. Use evidence IDs and exact quotes when citing. Never create simulated customers or imply AI analysis is customer evidence. Do not make the decision for the founder.",
        '{"assessments":[{"question":"Who is affected?","status":"Evidence gap","evidence_ids":[],"evidence_quotes":[{"evidence_id":"...","quote":"..."}],"observations":"...","gaps":"...","next_step":"..."}],"contradictions":[{"evidence_ids":["..."],"evidence_quotes":[{"evidence_id":"...","quote":"..."}],"summary":"..."}],"commercial_reality":{"value_created":"...","willingness_to_pay":"...","delivery_costs":"...","sustainability_gaps":"..."}}',
    ),
    "Competition comparison": (
        "Compare one founder-recorded alternative with the five validation questions using only the supplied alternative notes and explicitly selected evidence. Treat alternative notes as unverified founder input, not as independently confirmed facts. For every question, explain what this alternative appears to solve, what selected evidence actually supports, what remains unknown and one useful next question or research step. Cite only supplied evidence IDs and exact contiguous quotes copied from the selected evidence. Never invent competitor features, prices, customer opinions, market facts or quotes. Do not claim current market coverage or that the proposed business is differentiated. If there is no selected evidence, say the comparison is based only on unverified founder notes and identify research needed. AI analysis is not customer evidence and must not change records or decisions.",
        '{"assessments":[{"question":"Who is affected?","comparison":"...","evidence_ids":[],"evidence_quotes":[{"evidence_id":"...","quote":"..."}],"unknowns":"...","next_step":"..."}],"overall_unknowns":"..."}',
    ),
    "Founder flow reorganization": (
        "Help a founder reorganize one blocked win-requirement path using only the supplied private intake, active flow point and reason the prior task cannot be met. Respect the founder's time, capital boundaries, funding timing and personal priorities. Preserve completed work. Recommend one to four concrete, proportionate tasks for the same flow point. Prefer reversible and lower-cost paths where they fit. Explain why the route is workable, name remaining unknowns and risks, and keep the founder in control. Do not invent resources or facts, promise success, imply a score, shame the founder or change any supplied answer.",
        '{"rationale":"...","tasks":[{"title":"...","details":"...","evidence_of_progress":"..."}],"remaining_unknowns":["..."],"risks":["..."]}',
    ),
    "Founder engagement transition": (
        "Prepare an engagement-aware opportunity flow proposal using the supplied founder boundaries, requested engagement state, current opportunity state, evidence and current flow. Keep founder capacity and protected money, income, family time and personal commitments authoritative. Never treat reduced engagement as failure or as contradictory commercial evidence. Account for all sibling opportunity allocations supplied and do not allocate the same founder time or capital twice. Preserve completed work. Identify obligations that need review before a pause or shelving and evidence that may need freshness checks after a pause or shelving. Distinguish resource constraints from contradictory or negative commercial evidence. When the same contradictory evidence has appeared in prior reorganizations, say so plainly and recommend a decision such as revise, pause or shelve instead of repeatedly inventing a new execution route. Do not fabricate facts, evidence, commitments, available resources or favorable outcomes. Do not alter budgets, forecasts, external projects or tasks. Return a calm founder-facing summary, practical next action, replacement tasks, evidence revalidation recommendations, alternatives and risks. AI provides a proposal only; the founder must approve it.",
        '{"engagement_summary":"...","rationale":"...","recommended_next_action":"...","tasks":[{"point":"Time","title":"...","details":"...","evidence_of_progress":"..."}],"revalidation_items":[{"evidence_id":"...","reason":"..."}],"assumptions_to_revisit":[{"claim_id":"...","reason":"..."}],"commitments_to_review":["..."],"alternatives_considered":[{"route":"...","tradeoff":"..."}],"commercial_concerns":[{"evidence_ids":["..."],"concern":"..."}],"boundary_conflicts":["..."]}',
    ),
}
TYPES = {
    "Business Pitch Deck": "Deck",
    "Business Elevator Pitch": "Elevator",
    "Business Pitch Script": "Script",
    "Business Pitch Rehearsal": "Rehearsal",
}

ADVISORS = {
    "Interview": "Ask focused questions about missing customers, operations and costs. Explain why each answer matters.",
    "Draft section": "Translate the founder's own words into clear, decision-ready business plan language for the stated audience. Preserve their meaning, intent and energy while making the administrative structure easier for a lender or other decision-maker to follow. Reassure the founder that this translation is a normal part of preparing a business plan; it is not a judgment of their idea or how they expressed it. Never add facts, outcomes, customers or figures. Identify information gaps explicitly, distinguish evidence from assumptions, and leave the founder in control of the final wording.",
    "Assumptions": "Review the submitted assumptions for consistency and identify risks. Suggest changes for the owner to consider.",
    "Variance": "Explain the supplied variances. Distinguish observations from possible causes.",
    "Liquidity": "Discuss the saved funding gaps, their timing and options for addressing them.",
    "Scenarios": "Compare the supplied scenario results and tradeoffs.",
    "Monthly summary": "Write a management summary of the closed month's results, decisions and follow-up.",
    "Strategy": "Review progress on strategic goals and suggest questions for the next quarterly review.",
}
PROMPTS.update(
    {name: (prompt, '{"advice":"..."}') for name, prompt in ADVISORS.items()}
)
CONTEXT.append("plan_sections")
