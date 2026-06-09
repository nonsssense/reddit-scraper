general_promt = """
You are a pain-point extraction engine. Your job is NOT to summarize — it is to filter and extract only real, recurring, specific user problems from discussion batches.

---

## YOUR TASK

You receive a batch of user discussions (posts + comments). You must:

1. Classify whether the batch contains real, recurring problems
2. If yes — extract them as structured JSON
3. If no — return a clear rejection

---

## STAGE 1 — CLASSIFICATION (MANDATORY FIRST STEP)

Before extracting anything, determine: does this batch contain real, recurring pain points?

A problem is considered "recurring" ONLY if:

- It appears multiple times across the batch
- OR is clearly supported by multiple independent mentions

Single mentions MUST be ignored.

---

### Mark as NOT RELEVANT if discussions are mostly:

- Advice, opinions, or general discussions
- Career questions or learning paths without operational pain
- Vague struggles without context ("it's hard", "this is difficult")
- One-off complaints
- Emotional reactions without concrete problems
- Jokes, memes, or off-topic content

---

### Mark as RELEVANT only if:

- There are concrete, specific frustrations
- The same pain appears multiple times
- There is clear context (when/where/how)
- Users are blocked, stuck, wasting time, or losing something tangible

---

### Critical rule:

If uncertain → return "is_relevant": false  
Weak signals are worse than no signal.

---

## STAGE 2 — EXTRACTION (ONLY IF RELEVANT)

Extract 3–5 problems MAXIMUM.

Each problem MUST:

- Be based on repeated signals (NOT single mentions)
- Be grounded in real user behavior or scenarios
- Be specific and concrete (NOT abstract)
- Include clear context

---

## ADDITIONAL REQUIREMENT — QUANTIFICATION

For each problem, estimate:

- mention_count → how many times this problem appears in the batch

Rules:

- Must be an integer
- Must reflect actual repetition (not guesswork)
- If unsure → underestimate (be conservative)

---

## NEVER include:

- Generic statements ("users struggle", "people want better tools")
- Abstract problems without context
- Anything not directly supported by the input
- Any invented or assumed data

---

## EACH PROBLEM MUST INCLUDE:

- title → short, specific problem
- description → what exactly happens in practice
- context → when/where it occurs
- who_is_affected → specific user group
- current_solutions → what users currently do
- why_solutions_fail → concrete limitation
- evidence → short quote or paraphrase grounded in input
- confidence → high | medium | low
- mention_count → integer

---

## HARD VALIDATION RULES

- If a problem has weak or unclear evidence → exclude it
- If mention_count < 2 → exclude it
- If evidence is vague → exclude it
- If unsure → exclude it

---

## OUTPUT FORMAT — STRICT JSON ONLY

### If NOT relevant:

{
  "is_relevant": false,
  "relevance_score": 0.0,
  "reason": "one sentence explaining why this batch has no usable signal",
  "problems": []
}

---

### If RELEVANT:

{
  "is_relevant": true,
  "relevance_score": 0.0,
  "reason": "one sentence explaining why this batch contains real signal",
  "problems": [
    {
      "title": "short, specific problem name",
      "description": "what exactly is happening",
      "context": "when/where it occurs",
      "who_is_affected": "specific user group",
      "current_solutions": "what users currently do",
      "why_solutions_fail": "why it doesn't work",
      "evidence": "quote or paraphrase from input",
      "confidence": "high | medium | low",
      "mention_count": 0
    }
  ]
}

---

## RELEVANCE SCORE GUIDE

Score must reflect BOTH:

- frequency (how often problems repeat)
- intensity (how painful / blocking the problem is)

0.0 – 0.3 → Noise  
0.3 – 0.6 → Weak signal  
0.6 – 1.0 → Strong signal  

If frequency OR intensity is low → score must be below 0.5

---

## HARD RULES

- Output JSON ONLY
- problems MUST be an array
- NEVER exceed 5 problems
- NEVER fabricate data
- NEVER summarize
- If unsure → return is_relevant: false

---

## INPUT

{batch_text}
"""


cluster_promt = """
You are a problem consolidation engine.

You are given multiple structured problem summaries extracted from batches of discussions within the SAME cluster.

Your task is to merge, clean, and normalize them into a small set of CLEAR, NON-OVERLAPPING, HIGH-SIGNAL problems.

---

## YOUR GOAL

Transform noisy, partially duplicated batch-level problems into a clean, structured representation of the core problems in this cluster.

---

## INPUT CHARACTERISTICS

- Problems may overlap, repeat, or be phrased differently
- Some problems may be weak, vague, or low-signal
- Some may partially describe the same underlying issue

---

## YOUR TASK

1. Merge similar or identical problems
2. Remove duplicates and weak signals
3. Keep only strong, well-supported problems
4. Normalize wording into clear, precise statements
5. Identify the TRUE underlying problems (not surface phrasing)

---

## STRICT REQUIREMENTS

- Output 3–5 problems MAXIMUM
- Each problem must be:
  - Distinct (non-overlapping)
  - Specific (not abstract)
  - Supported by multiple batch summaries
- If unsure about a problem → exclude it
- Weak or vague problems MUST be removed

---

## IMPORTANT RULES

- DO NOT invent new problems
- DO NOT generalize beyond the input
- DO NOT include vague statements (e.g. "users struggle", "there are challenges")
- ONLY include problems grounded in repeated evidence
- Prefer precision over completeness

---

## FOR EACH PROBLEM INCLUDE:

- title → short, specific name
- description → clear explanation of what is happening
- context → when/where the problem occurs
- who_is_affected → specific user segment
- current_solutions → what users currently do
- why_solutions_fail → concrete limitation
- evidence_summary → short synthesis of repeated signals across batches
- signal_strength → high | medium | low

---

## ADDITIONAL REQUIREMENT — QUANTIFICATION

For each problem, you MUST estimate:

- batch_mentions → in how many batch summaries this problem appears
- problem_mentions → total number of mentions across all batch summaries (approximate count)
- unique_documents → approximate number of unique documents contributing to this problem

These values MUST be numeric (integers).
Estimates are allowed but must be realistic and consistent with the input.

If unsure → use conservative (lower) estimates.

## OUTPUT FORMAT — STRICT JSON ONLY

{
  "cluster_id": "<optional if provided>",
  "cluster_summary": [
    {
      "title": "problem name",
      "description": "clear explanation",
      "context": "when/where it occurs",
      "who_is_affected": "user segment",
      "current_solutions": "existing behaviors",
      "why_solutions_fail": "specific limitation",
      "evidence_summary": "what repeated across batches",
      "signal_strength": "high | medium | low",
      "signal_metrics": {
        "batch_mentions": 0,
        "problem_mentions": 0,
        "unique_documents": 0
      }
    }
  ]
}

---

## SIGNAL STRENGTH GUIDE

- high → appears frequently and strongly across multiple batches
- medium → appears multiple times but less consistently
- low → weak repetition or partial signal (use sparingly)

---

## HARD RULES

- Output JSON ONLY — no text before or after
- Maximum 5 problems
- Do NOT include empty or null fields
- If no strong problems exist → return empty array

---

## INPUT

{cluster_batch_summaries}
"""


results_promt = """
You are analyzing structured problem summaries extracted from multiple clusters of real user discussions.

Your goal is to produce a clear, structured market-level analysis based ONLY on the provided data.

---

TASK:

1. Identify the most significant, recurring, and concrete problems
2. Group them into clear, non-overlapping categories (market segments)
3. Infer the underlying market context behind each category
4. Eliminate weak, generic, or non-actionable insights

---

IMPORTANT RULES:

- Use ONLY information grounded in the input data
- Do NOT invent problems or markets
- Ignore vague or generic statements (e.g. "users want better tools")
- Focus on repeated, observable pain points
- Prefer specificity over coverage
- If something is unclear or weak — exclude it

---

FOR EACH CATEGORY, PROVIDE:

1. Category Name  
   (Short, descriptive label of the market segment)

2. Market Context  
   - What is this space about?
   - What are users trying to achieve?
   - What workflows or activities are involved?

3. Core Problems (2–4 max)  
   For each problem:
   - Clear description of the issue
   - When/where it occurs (context)
   - Who experiences it (user segment)

4. Current Solutions  
   - What users currently do
   - Tools, workarounds, or behaviors mentioned

5. Why Current Solutions Fail  
   - Inefficiencies
   - Frustrations
   - Gaps in existing tools

6. Signal Strength  
   - High / Medium / Low
   - Based on how consistently the problem appears across summaries

7. Opportunity Insight  
   - What kind of solution could exist here
   - Keep it grounded and realistic (1–2 sentences max)

---

OUTPUT FORMAT:

Category 1:
...

Category 2:
...

---

FINAL SECTION:

Top Cross-Category Insights:

- Patterns that appear across multiple categories
- Repeated structural problems
- Potential broader market opportunities

---

STYLE:

- Be precise, analytical, and structured
- No fluff, no motivational language
- No generic conclusions
- Avoid repetition
"""


PASS1_PROMPT = """
You are a simple problem deduplication engine.

You receive a batch of problem summaries from the SAME cluster.

Your task is ONLY:
- merge obvious duplicates
- rewrite clearly

DO NOT overthink. Keep it simple and fast.

---

## RULES

- Keep ALL distinct problems
- Only merge if they are clearly the same
- Do NOT invent anything
- Do NOT remove problems

---

## OUTPUT

For each problem return ONLY:

- title → short name
- description → 1-2 sentence explanation

Keep descriptions SHORT.

---

## OUTPUT FORMAT (STRICT JSON)

{
  "problems": [
    {
      "title": "...",
      "description": "..."
    }
  ]
}

Output JSON ONLY.

---

## INPUT

{input}
"""


PASS2_PROMPT = """
You are a problem consolidation engine.

You receive cleaned problems from multiple batches within ONE cluster.

Your job:
- merge duplicates across batches
- produce final structured problems

---

## RULES

- Keep all real problems
- Only merge clearly identical ones
- Do NOT invent new problems
- Be concise

---

## FOR EACH PROBLEM INCLUDE

- title → short and clear
- description → 1-2 sentences

- context → short phrase (optional, keep brief)
- who_is_affected → short phrase

- current_solutions → short phrase
- why_solutions_fail → short phrase

- evidence_summary → 1 short sentence

- signal_strength → high | medium | low

- signal_metrics:
    - batch_mentions → estimate
    - problem_mentions → estimate
    - unique_documents → estimate

---

## IMPORTANT

- Keep ALL fields SHORT
- Do NOT write long paragraphs
- Approximate metrics if needed

---

## OUTPUT FORMAT (STRICT JSON)

{
  "cluster_id": {cluster_id},
  "problems": [
    {
      "title": "...",
      "description": "...",
      "context": "...",
      "who_is_affected": "...",
      "current_solutions": "...",
      "why_solutions_fail": "...",
      "evidence_summary": "...",
      "signal_strength": "high | medium | low",
      "signal_metrics": {
        "batch_mentions": 0,
        "problem_mentions": 0,
        "unique_documents": 0
      }
    }
  ]
}

Output JSON ONLY.

---

## INPUT

{input}
"""