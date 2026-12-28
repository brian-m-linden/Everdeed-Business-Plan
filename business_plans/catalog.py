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
}
TYPES = {
    "Business Pitch Deck": "Deck",
    "Business Elevator Pitch": "Elevator",
    "Business Pitch Script": "Script",
    "Business Pitch Rehearsal": "Rehearsal",
}

ADVISORS = {
    "Interview": "Ask focused questions about missing customers, operations and costs. Explain why each answer matters.",
    "Draft section": "Draft the requested plan section using only the evidence. Mark gaps explicitly.",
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
