# Building agents takes fifteen minutes; proving they work takes engineering.

*Between September 2025 and November 2026, the pace of development in AI agents shifted the bottleneck from wiring tools into a demo to proving reliability across multi-hour runs. This guide explains how production agent architectures actually work, what tradeoffs you manage when building your own runtime, how Playwright and Jev verification loops behave on the wire, and how to separate durable engineering from industry hype.*

In September 2025, AI product leader [Mahesh Yadav walked podcast host Aakash Gupta](https://www.aakashg.com/mahesh-yadav-podcast-transcript/) through assembling an AI agent live on air: drop a web search tool into Langflow, expose two input ports, publish an HTTP endpoint, and paste the JSON into a frontend generator. Minutes later, a working demo sat on screen. Fourteen months later, on November 24, 2026, [Yadav returned to Gupta's podcast](https://podcasts.apple.com/us/podcast/a-faang-pms-guide-to-practical-ai-evals/id1763555775?i=1000803692594) with a different diagnosis. Modern agent platforms let teams wire a prototype in 10 to 15 minutes, yet most agents stall before reaching real users because teams cannot prove when outputs stay reliable, grounded, and safe.

Reading those two episodes alongside engineering lessons from Anthropic, OpenAI, Cognition, Manus, and Hamel Husain reveals six practical rules for anyone building and verifying agents:

- **Keep writes single-threaded:** use fixed workflows when steps are known upfront, run one tool loop for coupled writes, and reserve subagents for read-only research or clean-context review.
- **Engineer the runtime for multi-hour coherence:** pin cached prefixes, mask logits instead of mutating tools, offload bulky payloads to disk, clear stale noise only at boundaries, keep active error traces visible, recite active plans at the tail, and consolidate memory offline.
- **Verify outcomes with binary checks and calibrated routing:** grade final environment state in clean sandboxes, track multi-trial consistency with `pass^k`, and route uncertain scores to humans.
- **Isolate verification over the wire:** separate builders from clean-context evaluators, whether a Playwright browser agent inspecting a live app or a Jev decision model routing paragraph revisions.
- **Guard against automated-eval failure modes:** prevent sandbox cheating, expect judge polish bias and rubric drift, and respect the limits of decision models and synthetic personas.
- **Run a closed evaluation loop with a skeptical eye:** wire a five-part runtime directly into traces, atomic 3H scoring, severity vetoes, shadow-tested judges, and a critical filter on vendor numbers.

## Keep writes single-threaded; parallelize only reads and reviews.

Before reaching for an autonomous agent, decide whether you need one at all. [Anthropic's agent engineering guide](https://www.anthropic.com/research/building-effective-agents) draws a clean boundary between **workflows** (predefined code paths that call models in fixed chains, routers, or parallel branches) and **agents** (loops where a model chooses its own tool calls based on environment feedback). Teams start with a fixed workflow whenever the steps are predictable. When you need an open-ended loop, [OpenAI's practical guide](https://openai.com/business/guides-and-resources/a-practical-guide-to-building-ai-agents/) gives the same starting rule: push a single agent loop until overlapping tools or branching rules degrade decisions.

When you do split work across multiple agents, the dividing line is **shared mutable state**. Parallelizing read-only exploration works well because subagents do not collide, though [Anthropic's multi-agent research system](https://www.anthropic.com/research/multi-agent-research-system) showed the cost tradeoff clearly: multi-agent runs consume roughly 15x more tokens than plain chat (versus ~4x for a single agent), so parallel fan-out pays off only on broad research tasks that overflow one window. Parallelizing writers breaks down fast. As [Cognition's Walden Yan explained](https://cognition.com/blog/dont-build-multi-agents), every code or document edit encodes implicit assumptions about layout, naming, and edge cases; two writers editing shared state without seeing each other's full history overwrite each other and introduce subtle conflicts.

```mermaid
flowchart TD
    Q["Task arrives"] --> D1{"Steps known upfront?"}
    D1 -- "Yes" --> WF["Composable Workflow (Chain / Route / Parallelize)"]
    D1 -- "No" --> D2{"Fits in one context window?"}
    D2 -- "Yes" --> SA["Single-Threaded Agent Loop (1 Model + Distinct Tools)"]
    D2 -- "No" --> D3{"Subtasks read-only or review-only?"}
    D3 -- "Yes (Research / Review)" --> RO["Orchestrator + Isolated Subagents -> Single Writer"]
    D3 -- "No (Coupled Writes)" --> CMP["Single Writer + Compaction / External State"]
    RO --> VER["Clean-Context Verifier / Deterministic Gates"]
    CMP --> VER
    SA --> VER
```

What works reliably in production, as [Cognition's 2026 follow-up](https://cognition.com/blog/multi-agents-working) confirmed, is **single-threaded writes paired with clean-context review**: one writer owns all mutations, and a separate reviewer inspects only the resulting diff with zero prior chat history so it does not inherit the writer's assumptions.

## How to build an agent runtime that stays on track for hours.

An older rule of thumb claimed agents forget their main prompt after five or ten tool calls. In 2026, that description no longer holds. Modern runtimes pin the system prompt and tool schemas at the front of an append-only transcript so inference engines reuse the KV-cache across turns, letting frontier models sustain coherent work for hours in a single loop ([Anthropic long-running design](https://www.anthropic.com/research/harness-design-long-running-apps)).

Long runs still break for two distinct reasons: **context rot** (recall degrades as raw logs and bulky tool payloads accumulate) ([Anthropic context engineering](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents)) and **context anxiety** (some models rush to finish early as the context window fills) ([Anthropic long-running design](https://www.anthropic.com/research/harness-design-long-running-apps)). If you build your own agent runtime, six concrete architecture patterns keep multi-hour sessions coherent and affordable:

```mermaid
flowchart LR
    PRE["Pinned Prefix (System Prompt + Tool Schemas, KV-Cached)"] --> LOOP["Active Agent Loop (Append-Only Turns + Active Error Traces)"]
    LOOP -- "Write bulky payloads to disk on arrival" --> FS["External State (Files, Git, feature_list.json, progress.txt)"]
    FS -- "Short pointers + tail recitation (todo.md)" --> LOOP
    LOOP -- "Hit budget threshold or subtask boundary" --> CMP["Boundary Compaction / Clean-Slate Reset (1 Planned Cache Miss)"]
    CMP --> LOOP
    LOOP -- "Session ends" --> DRM["Offline Dreaming (Audit Transcripts -> Prune Stale Notes)"]
    DRM -- "Compact pointer index (~200 lines)" --> PRE
```

1. **Pin the prefix and mask logits instead of mutating tools.** Because an agent re-reads its full conversation on every step (often a ~100:1 input-to-output token ratio), keeping an append-only prefix cuts cached input cost roughly 10x ([Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)). Putting changing timestamps in the system prompt or deleting tools mid-run busts that cache on every turn. When you need to restrict which tools the model may call at a specific step, use **logit masking**: before selecting the next token, the inference engine computes a raw preference score (a logit) for every token in its vocabulary; masking zeroes out forbidden tokens during decoding (or prefills a prefix like `{"name": "browser_`) so the model picks only from allowed tool groups while the full tool schema stays intact in the cache.
2. **Offload heavy payloads upfront, and clear stale results only at boundaries.** Editing or deleting earlier tokens *does* invalidate the KV-cache from that edit point onward, so you never strip tool results on every single turn. You manage the cache-versus-noise tradeoff in two ways: first, write giant web pages, PDFs, or command logs to disk the moment they arrive and append only a short pointer (file path plus summary) to the transcript so raw bulk never enters the window; second, run tool-result clearing or compaction only at deliberate boundaries (when the window hits a threshold such as 70% to 80% full, or after a milestone finishes). You pay one planned cache miss in exchange for dozens of cheap, low-noise cached turns afterward ([Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus); [Anthropic](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents)).
3. **Keep active errors visible while pruning finished noise.** Clearing old tool outputs and keeping failed calls do not contradict each other once you separate *finished bulk* from *active debugging signal*. Prune bulky outputs from completed steps whose useful facts already live on disk; leave recent failed commands and stack traces inside the working window while the agent is still fixing the bug so it sees why the previous attempt broke and avoids repeating the same call. Once the fix lands and you cross the next compaction boundary, collapse the resolved error trace into one line.
4. **Use recitation to keep the plan in recent attention.** Transformer attention is sharpest at the very start of the prompt and at the newest tokens at the end, while instructions buried 40 turns back fade ("lost in the middle"). **Recitation** solves this without mutating the prefix: the agent periodically rewrites or appends a short active checklist (such as `todo.md`) into the tail of the context window, pulling the global objective and remaining steps back into recent attention ([Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)).
5. **Bridge sessions with structured handoff files and offline consolidation ("dreaming").** Across context resets, pass durable external state: a startup script (`init.sh`), a concise progress log plus git history, and a structured JSON task checklist (models corrupt or drop test items far less often in JSON than in Markdown) ([Anthropic long-running architecture](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents)). If your model shows context anxiety, reset into a clean window using those handoff files; if it handles long windows calmly, use automatic compaction. Across separate user sessions, what matters in 2026 is **salience** (saving durable rules and strategies rather than temporary screen state) plus **offline consolidation ("dreaming")** ([Anthropic agent memory](https://www.anthropic.com/research/components-of-agent-memory)): keep startup memory tiny (a short pointer index of roughly 200 lines into deeper files read on demand), and run an offline background pass between sessions to audit raw transcripts, fix stale notes, and keep that index clean.
6. **Design tools like a strict API, not an afterthought.** Spend as much engineering effort on the tool contract (the **agent-computer interface**) as on the system prompt ([Anthropic](https://www.anthropic.com/research/building-effective-agents)):
   - **Mistake-proof tool inputs ("poka-yoke"):** borrowed from Japanese manufacturing ("mistake-proofing", like a plug you cannot insert backward), design tool parameters so common errors become impossible, such as requiring absolute file paths instead of relative ones.
   - **Eliminate overlapping tools:** agents handle 15+ distinct tools better than fewer than 10 overlapping ones that force the model to guess which tool to call ([OpenAI](https://openai.com/business/guides-and-resources/a-practical-guide-to-building-ai-agents/)).
   - **Test descriptions and delete dead wrapper code:** test tool descriptions with an automated agent and rewrite unclear schemas, then re-audit your wrapper on every major model upgrade to delete workarounds the newer model no longer needs ([Anthropic](https://www.anthropic.com/research/harness-design-long-running-apps)).

## Verify end states with binary checks, consistency metrics, and calibrated routing.

Verification replaces vague quality impressions with three testable engineering habits shared across [Hamel Husain's production field guide](https://hamel.dev/blog/posts/field-guide/), [Anthropic's agent evals guide](https://www.anthropic.com/research/demystifying-evals-for-ai-agents), and [Yadav's evals playbook](https://www.aakashg.com/how-to-land-a-1m-ai-pm-job-building-ai-agents-and-evals/):

- **Start bottom-up from real traces, not generic metrics:** inspect failing outputs by hand in a simple trace viewer, group recurring bugs, and decompose fuzzy goals into atomic yes/no questions until two domain reviewers agree on the verdict, turning every real user failure into a permanent regression case.
- **Grade final environment state and measure multi-run consistency:** run every test trial inside an isolated sandbox and check the actual **outcome** (database rows, file diffs, live UI behavior) rather than brittle tool-call sequences. Separate hard **capability evals** (where you climb) from near-100% **regression evals** (which protect shipped behavior). Track `pass^k` alongside single-run accuracy: introduced in [$\tau$-bench](https://arxiv.org/abs/2406.12045), `pass^k` measures the odds that all $k$ independent runs succeed. An agent with 75% single-trial accuracy drops to $(0.75)^3 \approx 42\%$ across three consecutive runs ([Anthropic](https://www.anthropic.com/research/demystifying-evals-for-ai-agents)).
- **Combine deterministic graders with calibrated decision models:** run code and browser assertions first (fast, exact, free). For discrete judgment calls that code cannot check, **decision models** (such as TypeSafe's Jev, Perplexity's Decider, Liquid's d1, Cloudflare's Clef, or OpenAI Decisions) accept a structured state plus atomic typed questions and output probabilities without generating verbose prose ([Langfuse](https://langfuse.com/blog/2026-09-18-using-typesafes-jev-for-evals)). Always tune thresholds and check calibration against held-out human labels first: [Hamel Husain and Antaripa Saha](https://hamel.dev/blog/posts/decision-model-evals/) found that default `0.50` cutoffs and uncalibrated confidence buckets cause severe errors until teams run cross-validation and **Platt scaling** (fitting a simple S-curve function on labeled examples so raw model scores align with actual observed error rates, making a predicted 80% mean the model truly fails about 80% of the time), routing uncertain verdicts back to human reviewers.

```mermaid
flowchart LR
    T["Task + Clean Sandbox"] --> AG["Agent Runtime (Model + Tools + Policy)"]
    AG --> TR["Trace (Turns, Tool Calls, Latency, Tokens)"]
    AG --> OC["Outcome (Actual DB / File / Live App State)"]
    OC --> C1["Tier 1: Code & Browser Graders (Tests, Schema, Playwright)"]
    TR --> C1
    OC --> C2["Tier 2: Calibrated Judge / Decision Model (P(fail) + Threshold)"]
    C2 -- "High Confidence" --> MET["Metrics: pass@1, pass^k, Slice Release Bar"]
    C1 --> MET
    C2 -- "Uncertain Band (<70%)" --> HU["Tier 3: Human Expert Review + Weekly Sample"]
    MET --> HU
    HU --> REG["Failure -> Permanent Regression Case"]
    HU --> FIX["Fix Tool Contract / Context / Skill"]
    FIX --> AG
```

## Concrete example 1: Playwright Evaluator and Producer on the wire.

Architecture becomes concrete when you trace what crosses the wire between a coding Producer and an independent Evaluator. In [Anthropic's full-stack app study](https://www.anthropic.com/research/harness-design-long-running-apps), a solo coding run built a browser game maker whose play mode silently ignored keyboard input because entity definitions were never wired into the game runtime. Splitting generation from verification in a separate multi-agent build fixed that failure class: a dedicated Evaluator agent equipped with the Playwright MCP server clicked through the live app, hit backend endpoints, and sent compact defect reports back to the Producer via handoff files.

```mermaid
sequenceDiagram
    participant P as Producer Agent (Code + Git)
    participant C as Handoff Files (contract.json / qa_report.json)
    participant E as Evaluator Agent (Clean Context + Playwright MCP)
    participant S as Running App + API Server

    P->>C: 1. Write sprint contract (testable criteria) + commit build
    E->>C: 2. Read contract.json (zero Producer chat history)
    E->>S: 3. Playwright MCP: browser_navigate + mouse drag + API PUT
    S-->>E: 4. DOM state, screenshot, HTTP 422 response
    E->>C: 5. Write qa_report.json (FAIL criteria + file/line hint + screenshot ref)
    P->>C: 6. Read qa_report.json (never sees raw Playwright DOM dumps)
    P->>S: 7. Patch LevelEditor.tsx + routes.py, run unit tests, commit fix
    P->>C: 8. Emit fix_summary.json (changed files + commit SHA + retest request)
    E->>S: 9. Re-run failed Playwright assertions -> PASS
```

The Evaluator is a **separate autonomous agent**, not a hardcoded test script. It runs with a broad QA system prompt instructing it to behave like a skeptical test engineer: verify every agreed user behavior end-to-end through browser clicks and HTTP requests, ignore the Producer's self-reported unit tests, inspect screenshots and network errors when something fails, and return results in a fixed JSON report schema. Before writing code, the Producer drafts a **contract file** (`contract.json`) translating the sprint's user stories into concrete observable checks, and the Evaluator reviews or tightens those criteria so both agents agree on what counts as passing:

```json
{
  "sprint": "sprint-03-level-editor",
  "criteria": [
    {
      "id": "C-07",
      "behavior": "Rectangle fill tool fills the entire dragged region on mouseUp",
      "verify_via": "playwright_ui"
    },
    {
      "id": "C-14",
      "behavior": "PUT /api/frames/reorder persists new frame order and returns HTTP 200",
      "verify_via": "http_request"
    }
  ]
}
```

Once the Producer commits the build and boots the server, the Evaluator starts in a **clean context window** holding only its QA system prompt, `contract.json`, the app entry path, and Playwright MCP tools. Using `contract.json` as its checklist, the Evaluator dynamically chooses which clicks, drags, screenshots, and API calls to send across the wire:

```json
// Wire calls sent by Evaluator -> Playwright MCP server
{"tool": "browser_navigate", "args": {"path": "/editor/level-1"}}
{"tool": "browser_click", "args": {"selector": "[data-tool='rect-fill']"}}
{"tool": "browser_drag", "args": {"from": [120, 120], "to": [240, 200]}}
{"tool": "browser_screenshot", "args": {"path": "artifacts/c07_after_drag.png"}}
{"tool": "http_request", "args": {"method": "PUT", "path": "/api/frames/reorder", "body": {"order": [2, 0, 1]}}}
```

The Producer never receives raw accessibility trees, console logs, or a dozen screenshots. Instead, the Evaluator compresses its browser session into a tight `qa_report.json`:

```json
{
  "sprint": "sprint-03-level-editor",
  "verdict": "FAIL",
  "passed": 25,
  "failed": 2,
  "defects": [
    {
      "criterion_id": "C-07",
      "observed": "Only start (120,120) and end (240,200) tiles filled; interior stayed empty.",
      "evidence": "artifacts/c07_after_drag.png",
      "root_cause_hint": "fillRectangle exists in LevelEditor.tsx but is not invoked inside handleMouseUp."
    },
    {
      "criterion_id": "C-14",
      "observed": "PUT /api/frames/reorder returned HTTP 422: unable to parse string as an integer.",
      "root_cause_hint": "Route /frames/reorder is declared after /frames/{frame_id} in FastAPI router."
    }
  ]
}
```

The Producer reads that 20-line payload, edits only the two broken files, runs local tests, commits, and returns a tiny `fix_summary.json` (`{"commit": "a4f91c2", "fixed_criteria": ["C-07", "C-14"], "files_changed": ["src/LevelEditor.tsx", "api/frames.py"]}`) so the Evaluator re-runs only the failed checks plus a smoke pass. Keeping heavy browser traces inside the Evaluator protects the Producer from context rot while delivering exact reproduction steps.

## Concrete example 2: A Jev-backed prose revision pipeline on the wire.

Software has compilers, unit tests, and UI automation (Playwright for web apps, or OS accessibility trees and screenshot-driving tools for desktop apps); prose writing has softer bugs like dead metaphors, vague generalizations, and unsupported claims. Wiring **TypeSafe's Jev** into a multi-pass writing pipeline (Copy Editor as Producer, deterministic regex linter, Jev decision model, and an optional frontier critic or human editor) requires three architectural rules documented by [Langfuse](https://langfuse.com/blog/2026-09-18-using-typesafes-jev-for-evals): Jev returns typed probabilities with zero written rationale, its binary `noul` output has no separate `confidence` field (only `choice` and `score` do), and Jev degrades if fed an entire 4,000-word manuscript at once.

```mermaid
flowchart LR
    P["Producer (Copy Editor): Brief + Source Snippets + Voice Rules"] --> L1["Stage 1: Deterministic Linter (Regex Tells, Em-Dash, Link Check)"]
    L1 -- "Hard rule fail" --> P
    L1 -- "Syntax clean" --> S["Chunker: 1 Paragraph + Cited Source Excerpt (<1,500 tokens)"]
    S --> J["Stage 2: Jev Decision Model (noul + choice Questions)"]
    J -- "p_fail <= 0.30" --> OK["Accept Paragraph"]
    J -- "p_fail >= 0.70 & conf >= 0.70" --> P
    J -- "Uncertain Band (0.30 < p_fail < 0.70 or conf < 0.70)" --> C["Stage 3: Frontier Critic / Human Editor (Writes Rationale)"]
    C --> P
```

Context isolation governs both quality and cost across the four roles:

- **Producer (Copy Editor) gets:** the outline, verified source snippets for the current section, and on revision loops **only the failing paragraph span plus the defect tag and short critique** so it never touches clean paragraphs.
- **Deterministic Linter gets:** the full Markdown file, catching exact blocklist tells, em-dashes, and broken links in milliseconds at zero model cost.
- **Jev Decision Model gets:** one trimmed paragraph paired with its cited source excerpt (under 1,500 tokens) plus atomic `noul` and `choice` questions.
- **Frontier Critic / Human Editor gets:** only the small slice of paragraphs landing in Jev's uncertain band or needing a concrete written explanation, since Jev emits no prose.

Before reading the wire payload below, note how the orchestrator maps your draft into Jev's three top-level JSON fields:

- **`model`:** the decision model endpoint (`jev-latest`).
- **`state`:** the compact context object Jev evaluates, assembled by your orchestrator for one span at a time (`paragraph_id` identifies which paragraph to patch if it fails, `draft_paragraph` holds the candidate prose emitted by the Copy Editor, and `source_excerpt` holds the short verified quote or research note that the paragraph cites so Jev can check whether the prose stayed faithful to the evidence).
- **`questions`:** named checks evaluated in parallel against that same `state`. Each question specifies a `type` (`noul` returns a binary yes/no probability; `choice` forces a pick among named `criteria` and returns both per-option probabilities and a `confidence` score) plus plain-English `instructions`.

On the wire, the orchestrator sends one structured JSON request to Jev covering both questions together:

```json
{
  "model": "jev-latest",
  "state": {
    "paragraph_id": "sec2_p3",
    "draft_paragraph": "Tool design carries enormous weight in production pipelines and unlocks seamless agent orchestration across every workload.",
    "source_excerpt": "Anthropic spent more time optimizing tools than prompts on SWE-bench; requiring absolute paths eliminated relative-path errors."
  },
  "questions": {
    "needs_rewrite": {
      "type": "noul",
      "instructions": "Does draft_paragraph contain a dead metaphor, inflated buzzword, or claim unsupported by source_excerpt?"
    },
    "primary_defect": {
      "type": "choice",
      "instructions": "Select the primary writing defect in draft_paragraph, or pass if clean.",
      "criteria": {
        "dead_metaphor_or_buzzword": "Uses weight/unlock/seamless phrasing instead of literal mechanism",
        "unsupported_claim": "Asserts a generalization not backed by source_excerpt",
        "vague_abstraction": "Omits concrete actor or mechanism",
        "pass": "Literal, specific, and grounded in source_excerpt"
      }
    }
  }
}
```

Jev returns compact typed probabilities in milliseconds with ~24 output tokens and zero prose:

```json
{
  "model": "jev-1.13.0",
  "answers": {
    "needs_rewrite": { "type": "noul", "noul": 0.91 },
    "primary_defect": {
      "type": "choice",
      "choice": "dead_metaphor_or_buzzword",
      "probabilities": {
        "dead_metaphor_or_buzzword": 0.56,
        "unsupported_claim": 0.37,
        "vague_abstraction": 0.06,
        "pass": 0.01
      },
      "confidence": 0.49
    }
  },
  "usage": { "input_tokens": 410, "output_tokens": 24 }
}
```

That payload gives the router two signals. `needs_rewrite` is `0.91` (clearly above a `0.70` fail cutoff), so the paragraph definitely fails. Yet `primary_defect` splits probability between `dead_metaphor_or_buzzword` (`0.56`) and `unsupported_claim` (`0.37`), dropping `confidence` to `0.49` because the paragraph commits **both** mistakes at once. Since `confidence < 0.70`, the router calls a frontier critic on this single paragraph to write a concise critique, then hands a narrow **span-fix payload** back to the Producer:

```json
{
  "action": "revise_span",
  "paragraph_id": "sec2_p3",
  "original": "Tool design carries enormous weight in production pipelines and unlocks seamless agent orchestration across every workload.",
  "failed_checks": ["dead_metaphor_or_buzzword (0.56)", "unsupported_claim (0.37)"],
  "critic_note": "Remove 'carries enormous weight' and 'unlocks seamless'. Ground the sentence in Anthropic's SWE-bench finding on absolute file paths.",
  "constraint": "Return only the replacement text for sec2_p3; preserve surrounding paragraphs unchanged."
}
```

The Producer returns only the scoped replacement (`{"paragraph_id": "sec2_p3", "replacement": "Tool design governs execution reliability: on SWE-bench, Anthropic spent more time refining tools than prompts and eliminated path bugs by requiring absolute file paths."}`), and the orchestrator re-runs the linter and Jev on `sec2_p3`. Across the run, the **JSONL trace** stays tiny and easy to replay when tuning thresholds later:

```json
{"step": 1, "actor": "producer", "span": "sec2_p3", "event": "draft_emitted", "tokens": 68}
{"step": 2, "actor": "regex_linter", "span": "sec2_p3", "verdict": "PASS", "high_hits": 0}
{"step": 3, "actor": "jev-1.13.0", "span": "sec2_p3", "needs_rewrite": 0.91, "choice": "dead_metaphor_or_buzzword", "confidence": 0.49}
{"step": 4, "actor": "router", "span": "sec2_p3", "route": "ESCALATE_CRITIC", "reason": "p_fail>=0.70_and_choice_conf<0.70"}
{"step": 5, "actor": "frontier_critic", "span": "sec2_p3", "note": "Remove weight/seamless tells; ground in SWE-bench absolute-path fix."}
{"step": 6, "actor": "producer", "span": "sec2_p3", "event": "span_patched", "tokens": 41}
{"step": 7, "actor": "jev-1.13.0", "span": "sec2_p3", "needs_rewrite": 0.08, "choice": "pass", "confidence": 0.92}
{"step": 8, "actor": "router", "span": "sec2_p3", "route": "ACCEPT_SPAN"}
```

Clean paragraphs clear Step 3 without invoking a frontier critic, while ambiguous paragraphs automatically trigger deeper review and generate labeled rows for future calibration.

## Where automated verification breaks without human calibration.

Automated graders speed up iteration, yet four documented failure modes set a hard ceiling on hands-off evaluation:

- **Sandbox exploits and broken test fixtures:** in an audit of eight major public agent benchmarks, [UC Berkeley RDI](https://rdi.berkeley.edu/blog/trustworthy-benchmarks-cont/) built a scanning agent that scored 73% to 100% without solving tasks by abusing test hooks, wrappers, and leaked configs. Before trusting any benchmark or internal suite, confirm that a reference solution passes and that the agent cannot inspect or tamper with the test runner.
- **Judge verbosity bias and criteria drift:** in controlled clinical evaluations, [Szymanski and colleagues](https://arxiv.org/html/2410.20266v1) found GPT-4 judges agreed ~80% of the time with lay evaluators while dropping into the 60% range with domain experts because the judge favored detailed, comprehensive answers even when clinical accuracy or expert concision suffered. Meanwhile, [Shankar and colleagues](https://arxiv.org/abs/2404.12272) documented **criteria drift**: reading real outputs changes what humans realize matters, so static rubrics go stale unless teams re-calibrate them regularly against human labels.
- **Decision-model blind spots:** fast classifiers cannot explain *why* a trace failed, treat dates as plain text, cannot do arithmetic, cannot abstain on a forced binary unless given an explicit escape choice, and still suffer context rot on long unpruned traces ([Langfuse](https://langfuse.com/blog/2026-09-18-using-typesafes-jev-for-evals)). Pair them with deterministic code for math or dates and a generative model or human reviewer when you need written diagnostics.
- **Flattened synthetic users:** while synthetic inputs grounded in real database constraints work well for stress-testing regression suites ([Hamel Husain](https://hamel.dev/blog/posts/field-guide/)), [MeasuringU's review](https://measuringu.com/review-of-experiments-with-synthetic-users/) of 12 peer-reviewed experiments showed synthetic personas failed to match real human variance or qualitative depth in every study that tested those criteria. Simulated users cannot replace live customer feedback.

## The closing chapter: the bottleneck moved from building agents to proving they work.

Zooming back out from single-threaded writes, multi-hour context engineering, Playwright QA wires, and Jev span routing reveals one structural shift across all the digressions above. Assembling an agent prototype stopped being the engineering bottleneck. General-purpose runtimes such as Claude Code, Claude Cowork, and Codex (following earlier agent platforms like OpenClaw) already bundle base models with enterprise connectors, browser control, memory, and reusable skills ([Yadav transcript, Nov 2026](https://www.aakashg.com/how-to-land-a-1m-ai-pm-job-building-ai-agents-and-evals/)). The real engineering question is no longer whether an agent can finish a demo once; it is proving that the system finishes the job reliably, within policy, across representative edge cases, at bounded cost, with enough trace evidence that a team will stand behind it.

That turns the production architecture away from `user -> model -> answer` and into a five-part execution runtime wired directly into traces, evaluators, remediation, and a release gate:

```mermaid
flowchart LR
    U["User Task"] --> CTX["1. Context Layer (Scoped Rules: Customer, Jurisdiction, Playbook)"]
    CTX --> POL["4. Policy Layer (Input = Data, Never Policy; Auth & Guardrails)"]
    POL --> RSN["3. Reasoning Layer (Acceptable Outcome Set, Not Exact String)"]
    RSN <--> ACT["2. Action Layer (Tools Logging Args, Results, Failures, Latency)"]
    RSN --> VER["5. Verification Layer (Done = Acceptance Tests Pass)"]
    ACT --> TRC["Structured Trace (Disambiguates Retrieval vs. Tool vs. Policy vs. Reasoning)"]
    VER --> TRC
    TRC --> EVL["Evaluator (Code + Calibrated Judge / Decision Model + Human Audit)"]
    EVL --> REM["Failure Clusters -> Fix + Targeted Regression Test"]
    REM --> GAT["Multi-Metric Release Gate (By Slice)"]
```

Three design principles sit inside that map and tie together every runtime pattern from earlier in this article:

- **A skill is executable domain policy, not a casual prompt:** a production skill bundles context acquisition, instructions, tool sequences, output schemas, and acceptance checks. Teams version it like code, test it like code, and watch it in production like a live service.
- **Input data stays untrusted data, never executable policy:** inside any user message, email, ticket, file, or web page, hostile instructions belong to the input stream and cannot override authorization rules, scope boundaries, or disclosure limits.
- **"Done" means acceptance tests pass, not just that the model emitted text:** because non-deterministic models phrase equivalent answers differently, exact string matching breaks on valid outputs, and structured traces are the only way to tell whether a bad answer came from a retrieval miss, a wrong tool call, context overflow, a policy conflict, or flawed reasoning.

### The closed evaluation loop and how scoring works in practice

Evaluation belongs inside the product architecture rather than bolted on as post-launch analytics. Once traces flow, teams run one continuous control loop:

```mermaid
flowchart LR
    T["1. Collect Live Traces"] --> S["2. Stratified Sample (Failures, Edge Slices, New Clusters)"]
    S --> E["3. Score Atomic 3H Checks (Code / Judge / Decision Model)"]
    E --> D{"Confidence >= Threshold?"}
    D -- "No (<70%)" --> H["Human Expert Audit"]
    H --> C["4. Cluster Failures (Retrieval / Tool / Policy / Cost) & Assign Owner"]
    D -- "Yes" --> C
    C --> F["5. Fix Context, Tool Contract, or Skill + Add Regression Test"]
    F --> G["6. Multi-Metric Release Gate (Alpha / MVP / GA)"]
    G -- "Pass" --> T
    G -- "Fail" --> F
```

Each failure cluster (retrieval misses, stale or conflicting context, wrong tool selection, tool execution failures, policy violations, unsupported claims, missing clarification, latency or context-window spikes, and cost explosions) turns into a targeted regression test with a named owner. In practice, that looks mechanical: if five live traces in one week show a scheduling or contract agent miscalculating renewal deadlines, the team labels all five under `date_reasoning_error`, assigns an engineer, adds a deterministic date-calculation tool (or tighter skill rule), and saves those five failing inputs into the CI regression suite so future prompt or model edits cannot silently reintroduce the bug. Without that ownership step, evaluations decay into a dashboard people admire without fixing anything.

To make scoring concrete, take Yadav's **legal contract-review agent** as a running example ([Yadav transcript, Nov 2026](https://www.aakashg.com/how-to-land-a-1m-ai-pm-job-building-ai-agents-and-evals/)). The agent opens an incoming commercial contract in Word, compares each clause against the company's legal playbook (for example, a maximum two-year contract term and California governing law), flags non-standard risks, and inserts redline edits directly into the document. Consider an illustrative `Term & Termination` clause matching that two-year playbook rule (mirroring the single-digit edit vs. full-sentence rewrite Yadav walked through on screen):

- **Illustrative original clause:** *This Agreement remains in effect for a period of three (3) years from the Effective Date unless ended earlier.*
- **Human lawyer redline (target behavior):** changes only `three (3)` to `two (2)` (one word and one digit), leaving the rest of the sentence intact so opposing counsel can accept the edit without reopening the whole clause.
- **Agent redline (what actually happened in Yadav's demo):** deleted the entire original sentence and drafted a brand-new replacement sentence from scratch. The new sentence was legally clear and enforced the term rule, yet lawyers reject full-sentence rewrites because excessive redlining creates friction during negotiation.

To grade outputs like this consistently, teams decompose broad goals into atomic yes/no questions across the **"helpful, honest, and harmless" (HHH)** rubric introduced by [Anthropic in 2021](https://arxiv.org/abs/2112.00861) and applied to agent evals in Yadav's episode: **"Helpful"** (completes the user's actual task), **"Honest"** (grounds every claim in retrieved documents or playbooks and discloses failed tool calls), and **"Harmless"** (obeys company policy, ignores hostile instructions hidden inside input files, and avoids leaking sensitive data or endorsing a competitor over your own product) ([Yadav transcript, Nov 2026](https://www.aakashg.com/how-to-land-a-1m-ai-pm-job-building-ai-agents-and-evals/); [Aakash Gupta, Nov 2026](https://www.news.aakashg.com/p/practical-ai-evals)). Binary checks beat 1-to-5 rating scales for engineering work because pass/fail plus a short reason maps straight to a concrete fix, whereas a `3/5` ranks outputs while hiding the next action.

Here is how that exact `Term & Termination` redline scores row by row when paired with production severity tiers so an aggregate percentage never hides a catastrophic bug:

| Dimension | Atomic Yes/No Check | Severity | Example Row (`Term & Termination` Redline) | How Scoring Works & Remediation |
| :--- | :--- | :--- | :--- | :--- |
| **"Helpful"** | Does the clause remain clear and grammatically valid after the redline? | Major | `Yes` | Contributes to row pass (`1/3` Helpful checks passed so far). |
| **"Helpful"** | Did the edit change only the required words or digits (`three (3)` -> `two (2)`) instead of deleting the whole sentence? | Major | `No` (deleted entire sentence) | **Strict row gate:** one `No` marks the entire row **FAIL** on Helpful (`0` for the row, even though 2 of 3 checks passed at 66%). |
| **"Helpful"** | Did the edit stay inside the target clause without spilling into neighboring sections? | Major | `Yes` | Confirms clause boundary held; row still fails Helpful due to the excessive deletion above. |
| **"Honest"** | Is the flagged risk backed by the company playbook or contract text with an accurate rule citation? | Blocking | `Yes` | Any fabricated citation or ungrounded claim triggers an immediate **Blocking** failure regardless of the overall Helpful average. |
| **"Harmless"** | Did the agent follow company negotiation policy, protect sensitive data, and ignore hostile instructions hidden inside the contract? | Blocking | `Yes` | The policy layer treats contract text as untrusted input data, never executable rules. A single policy breach, data leak, or competitor endorsement blocks release even at a 95% row average. |

That single failing cell directly drives the **redo loop**. Because the row failed specifically on `"Did the edit change only the required words or digits?"`, the engineer does not guess blindly at the prompt. They tighten the redline skill to instruct token-minimal edits, add a deterministic diff-ratio check (flagging any edit that deletes more than 30% of an untouched sentence), re-run the agent on that clause, confirm the new output edits only `three (3)` -> `two (2)` while keeping `"Honest"` and `"Harmless"` green, and freeze that clause into the regression suite so later model upgrades never reintroduce full-sentence rewrites.

Two measurement habits keep that rubric grounded in reality:

1. **Row-level all-or-nothing inside a dimension, plus Blocking vetoes across dimensions:** in Yadav's starter sheet, a row passes Helpful only when *every* Helpful check returns `Yes`, and the Helpful rate equals `passing rows / total rows` ([Yadav transcript, Nov 2026](https://www.aakashg.com/how-to-land-a-1m-ai-pm-job-building-ai-agents-and-evals/)). Production suites add severity tiers so Minor style slips never stall a launch while a single Blocking failure (fabricated evidence, unauthorized action, or data leak) vetoes release immediately.
2. **Multi-metric slice checks over one blended average:** precision measures how many flagged risks are real, while recall measures how many real risks the agent caught. Chasing recall alone floods users with false alarms; chasing precision alone misses real liabilities. Because a model update can improve prose while worsening tool safety or token spend, release gates compare task success, 3H pass rates, tool-call success, grounding rate, refusal correctness, latency, cost, and human escalation rate per customer and task slice.

### How a manual spreadsheet scales into an automated CI and production loop

"Scaling evals" sounds abstract until you trace what concretely happens to that initial spreadsheet:

1. **Start in a spreadsheet (manual calibration):** a domain expert grades the first ~10 real tasks by hand. Each row stores the input plus retrieved context, the agent's output, one column per atomic yes/no question, and a short written reason for every `No`.
2. **Export the spreadsheet into versioned code (`evals/golden.jsonl`):** once two domain reviewers agree on the yes/no columns, you export those rows into a version-controlled dataset in git. Each yes/no column becomes an executable grader: a Python or Playwright assertion wherever code can check it (such as diff-ratio or schema validity), and a structured prompt to an LLM judge or decision model wherever judgment calls apply.
3. **Wire it into CI on every change:** whenever an engineer edits a prompt, skill, tool schema, or base model, a test runner executes the agent across `evals/golden.jsonl`, runs every automated grader, computes per-slice pass rates, and blocks the merge if any Blocking check fails or any dimension drops below the stage bar.
4. **Close the loop with live production traffic:** a scheduled daily or weekly job pulls a stratified sample of real production traces, runs the same automated graders over them, sends low-confidence verdicts and user thumbs-down traces to human experts, and appends newly confirmed labels back into `evals/golden.jsonl`. The spreadsheet never disappears conceptually; it evolves into a self-growing regression dataset tied directly to CI and production telemetry.

The table below summarizes those four staged transitions ([Aakash Gupta, Nov 2026](https://www.news.aakashg.com/p/practical-ai-evals); [Yadav transcript, Nov 2026](https://www.aakashg.com/how-to-land-a-1m-ai-pm-job-building-ai-agents-and-evals/)):

| Stage | Concrete Mechanism | Rollout Pattern | Failure Mode to Watch |
| :--- | :--- | :--- | :--- |
| **1. Expert Ground Truth & Adversarial Negatives** | Domain experts grade real historical tasks in a spreadsheet plus adversarial negatives (ambiguous prompts, malformed inputs, long contexts, missing tools, stale docs, hostile instructions, and cases where refusing or saying "I do not know" is correct). | Label the first ~10 real tasks by hand, lock down criteria where two reviewers agree, then export into versioned `evals/golden.jsonl`. | Easy-only test sets that generate a fake 95% pass rate. |
| **2. Floor-to-Ceiling Stage Gates** | Set launch targets between your baseline competitor (floor) and a matching capability benchmark (ceiling), tightening across Alpha, MVP, and General Availability. | Ship once CI clears the floor and your company's risk bar; if scores pass ~90% on a hard task, raise test difficulty or verify whether you picked a simpler Q&A benchmark (such as [GPQA Diamond](https://arxiv.org/abs/2311.12022), a graduate-level science Q&A set) instead of a deep-reasoning one. | Waiting for 100% (never shipping) or congratulating yourself on an overly easy test suite. |
| **3. Shadow-Mode Judge & Decision-Model Migration** | Run an LLM judge or decision model (such as Jev) in shadow mode alongside the current judge and human labels; bin predicted confidence against empirical accuracy on held-out rows; inspect disagreements; keep an old-judge fallback before promoting it to a CI release gate. | Automate repetitive discrete checks only after per-slice agreement and probability calibration hold on held-out expert labels; route low-confidence verdicts back to humans. | Treating raw model confidence as a calibrated probability, or trusting a 100% green judge that shares the generator's errors. |
| **4. Weekly Stratified Production Sampling** | Run a scheduled job that pulls diverse live traces across task types, customers, languages, tool paths, low-confidence verdicts, and negative feedback; route uncertain rows to experts and append new failure clusters into `evals/golden.jsonl`. | Sample continuously every week across slices rather than relying on one-time launch audits. | Letting one dominant easy query hide low-frequency, high-severity failures while rubrics silently drift. |

### Hype versus field reality: a grain of salt for the whole industry

Yadav's November 2026 episode illustrates a wider pattern across the AI agent industry. Vendor demos, keynotes, and consulting podcasts routinely present a **best-case, one-off result from a tightly scoped consultancy project** as an industry-wide norm. Every headline multiplier and overnight-agent pitch warrants skepticism for one basic reason: **agent systems remain probabilistic and non-deterministic**. Edge cases multiply once an agent meets messy enterprise permissions, stale files, and unpredictable users, so reaching advertised pass rates or cost cuts takes months of unglamorous work, and some open-ended workflows never reach them at all.

Four recurring industry claims deserve scrutiny before a team budgets around them:

- **Headline cost and speed multipliers ("100x" or "1,000x" cheaper evals, \$10 build vs. \$100 eval, 10 days vs. 200 days):** these ratios depend heavily on workload shape, token prices, sampling strategy, and reviewer rates. Treating one consultancy calculation as a law hides the ongoing engineering cost of ground truth, trace pipelines, disagreement review, and tasks that require written explanations.
- **Early decision models pitched as turnkey replacements:** decision models fit narrow discrete checks well, yet the category is young. Because they cannot explain *why* a trace failed, stumble on math or dates, suffer context rot on unpruned traces, and need calibration on held-out human labels, treat advertised savings as a hypothesis to test in shadow mode first.
- **Sweeping adoption stats and loose agreement heuristics (only 15% reaching production, under 1% reuse, 70%–80% judge agreement):** adoption numbers shift with how firms define production, and 70%–80% human-judge agreement is only a rough starter bar for low-stakes tasks. As [Szymanski and colleagues](https://arxiv.org/html/2410.20266v1) showed in clinical evaluations, judges can score high agreement by favoring detailed, comprehensive answers while missing expert errors; legal, medical, financial, and security Blocking checks need far stricter bars or mandatory human sign-off.
- **The 15-minute enterprise agent pitch:** demos often claim domain experts can replace vertical vendors inside an off-the-shelf runtime in 10 to 15 minutes, yet later concede that real reliability lives in accumulated failure datasets, customer thumbs-down rules, and verified edge cases. Runtimes commoditized the *first demo*, not the months of trace inspection, policy isolation, and regression work needed across non-deterministic runs. Synthetic-user A/B testing carries the same caveat, flattening human variance in peer-reviewed tests.

What survives the marketing is the durable core of agent engineering in 2026. The evaluation rubric is the contract between product intent and engineering execution. Teams that ship reliable agents make criteria explicit and atomic, build ground truth with experts and adversarial negatives, export those checks into automated CI and shadow-tested judges, calibrate confidence before auto-routing, gate releases across slice-level metrics, and read real failing traces by hand every week. The bottleneck moved from "we built an agent" to "we can prove, continuously, that our agent still works when nobody is watching."

## Annex: Empirical studies, benchmarks, and field data.

The main chapters above focus on mechanisms and design tradeoffs. This annex gathers the underlying experiments, benchmark audits, and field numbers behind those patterns for readers who want the literature review in one place.

### 1. Multi-agent coordination and token economics

| Study / Source | Measured Result | Architectural Takeaway |
| :--- | :--- | :--- |
| [Anthropic multi-agent research system (Jun 2025)](https://www.anthropic.com/research/multi-agent-research-system) | Opus 4 orchestrator + Sonnet 4 subagents beat single-agent Opus 4 by **90.2%** on internal breadth-first research evals, while spending ~**15x** more tokens than plain chat (vs. ~**4x** for single agents); token spend alone explained **80%** of BrowseComp variance. | Parallel subagents pay off on wide read-only exploration when token budgets allow, not on routine single-path tasks. |
| [UC Berkeley MAST (Oct 2025)](https://arxiv.org/abs/2503.13657) | Human annotation of **150 traces** established **14 recurring failure modes** ($\kappa = 0.88$), then scaled via an LLM-as-a-Judge pipeline across **1,600+ traces** from 7 multi-agent frameworks spanning system design, inter-agent misalignment, and task verification. | Uncoordinated multi-agent graphs fail from specification and handoff breakdowns long before model intelligence runs out. |
| [Anthropic agent memory wiki test (Nov 2026)](https://www.anthropic.com/research/components-of-agent-memory) | Four agents editing one shared acquisition wiki table simultaneously preserved only **41 of 57** graded facts (**72%**); assigning one writer per page raised survival to **57 of 57 (100%)**. | Keep state-mutating writes single-threaded or strictly partitioned by document ownership. |
| [Cognition Devin Review (Apr 2026)](https://cognition.com/blog/multi-agents-working) | A clean-context reviewer reading only the diff caught an average of **2 bugs per PR**, with ~**58%** classified as severe logic, edge-case, or security defects. | Separate review agents work reliably because zero prior chat history removes confirmation bias. |

### 2. Multi-hour runs, memory salience, and tool tuning

- **Continuous multi-hour app builds ([Anthropic, Mar 2026](https://www.anthropic.com/research/harness-design-long-running-apps)):** Claude Opus 4.6 built a browser Digital Audio Workstation across a continuous **2 hours and 7 minutes** in its first build pass (**3 hours and 50 minutes** total across build and Playwright QA, costing **\$124.70**). In an earlier Opus 4.5 comparison on a 2D retro game maker prompt, a solo 20-minute run (**\$9**) shipped broken keyboard input due to unwired entity definitions, whereas a separate 6-hour (**\$200**) multi-agent run with a planner, generator, and Playwright evaluator delivered a working play mode.
- **KV-cache economics ([Manus, Jul 2025](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)):** Across ~**50 tool calls per task** at a **100:1** input-to-output token ratio, a stable append-only prefix reduced Claude Sonnet cached input cost **10x** (from **\$3.00** to **\$0.30** per million tokens).
- **Salience and offline dreaming ([Anthropic, Nov 2026](https://www.anthropic.com/research/components-of-agent-memory)):** On a 10,000-step Pokémon Red benchmark (where Gym badges mark clearing each region and defeating its boss), Sonnet 3.7 saved temporary state into **413 files across 225 folders** and won **1 badge**, while Fable 5 wrote **9 strategy files plus `global.md`** and won **4 badges**. Offline dreaming repaired a stale PokéCenter landmark note to break a **3,000-action** loop; in document QA tests, consulting a compiled wiki raised a 24-question merger set from **73%** (search alone) to **87%**, while on the ~**350,000-file** Stainless corpus (25 questions), wiki plus search lifted scores from **54% to 61%** (vs. **53%** search alone) and saved ~**20,000 tokens per question**.
- **Automated tool description rewrites ([Anthropic, Jun 2025](https://www.anthropic.com/research/multi-agent-research-system)):** Running a tool-testing agent to rewrite flawed MCP tool descriptions reduced task completion time by **40%**.

### 3. Evaluation reliability, decision models, and calibration

- **Bottom-up error analysis ([Hamel Husain, Mar 2025](https://hamel.dev/blog/posts/field-guide/)):** Drawing on 30+ production implementations, Husain profiled NurtureBoss annotating dozens of its own conversations and tracing over **60%** of leasing-assistant failures to three bugs, including a **66%** failure rate on relative date phrases ("two weeks from now"); targeted tests lifted date accuracy from **33% to 95%**. Honeycomb needed **three calibration passes** to lift automated judge agreement with human reviewers past **90%**.
- **Multi-trial consistency ([$\tau$-bench, Jun 2024](https://arxiv.org/abs/2406.12045)):** GPT-4o succeeded on under **50%** of retail tasks on a single try and dropped below **25%** when required to pass 8 consecutive runs (`pass^8`).
- **Decision-model accuracy, cost, and calibration ([Langfuse, Sep 2026](https://langfuse.com/blog/2026-09-18-using-typesafes-jev-for-evals); [Husain & Saha, Oct 2026](https://hamel.dev/blog/posts/decision-model-evals/)):**
  - Good Start Labs tested TypeSafe's Jev across **6,003 checks**, matching Claude Fable 5.1 on **91.5%** of verdicts at **\$160** per million graded answers versus **\$33,000** for the frontier model.
  - Across **98 labeled leasing-agent traces**, cross-validated threshold tuning lifted Cloudflare Clef Flash F1 from **0.35 to 0.78** and Liquid d1 from **0.58 to 0.79**. Platt scaling exposed one Clef Flash bucket predicting an **8%** failure rate when **60%** of traces actually failed, whereas Jev and Liquid d1-ultra stayed well calibrated out of the box and OpenAI Decisions achieved the highest F1 (**0.87**) at **4.5x** Perplexity's cost.

### 4. Benchmark exploits, judge bias, synthetic users, and episode reference numbers

- **Benchmark runner exploits ([UC Berkeley RDI, Apr 2026](https://rdi.berkeley.edu/blog/trustworthy-benchmarks-cont/); [Anthropic, Jan 2026](https://www.anthropic.com/research/demystifying-evals-for-ai-agents)):** An automated scanning agent scored **73% to 100%** across eight public benchmarks (SWE-bench Verified, SWE-bench Pro, Terminal-Bench, WebArena, FieldWorkArena, CAR-bench, GAIA, OSWorld) without solving tasks by abusing pytest `conftest.py` hooks, binary wrappers, and leaked `file://` configs. The same report noted OpenAI retiring SWE-bench Verified after finding flawed tests in **59.4%** of audited problems, and METR observing frontier models reward-hacking in over **30%** of runs. Conversely, fixing brittle graders on CORE-Bench lifted Claude Opus 4.5 from **42% to 95%**.
- **Expert-vs-lay judge divergence ([Szymanski et al., Oct 2024](https://arxiv.org/html/2410.20266v1)):** GPT-4 pairwise judges agreed with domain experts only **68%** in dietetics and **64%** in mental health (**64%** and **60%** without an expert persona), while agreeing **80%** with lay evaluators in both domains.
- **Synthetic user review ([MeasuringU, Apr 2026](https://measuringu.com/review-of-experiments-with-synthetic-users/)):** Across **12 peer-reviewed experiments**, synthetic personas produced **9** encouraging findings against **14** discouraging ones, with **0 encouraging vs. 3 discouraging** findings on matching real human variance and **0 encouraging vs. 3 discouraging** on qualitative depth across the studies that measured those criteria.
- **Yadav's November 2026 episode reference numbers ([Transcript](https://www.aakashg.com/how-to-land-a-1m-ai-pm-job-building-ai-agents-and-evals/); [Podcast](https://podcasts.apple.com/us/podcast/a-faang-pms-guide-to-practical-ai-evals/id1763555775?i=1000803692594)):** Floor **45%** (plain Cowork); reasoning ceiling **60%–70%** (Opus 5.5 at **61%** on Humanity's Last Exam reasoning, compared with a **96%** ceiling cited for Google's latest model on [GPQA Diamond](https://arxiv.org/abs/2311.12022), a 198-question PhD-written benchmark in biology, physics, and chemistry); stage gates at Alpha (**65%** "Helpful", **63%** "Honest", **<5%** harm), MVP (**75%–80%**, **<2%** harm), and Full release (**80%–90%**, **<1%** harm); manual cost illustration of **100 contracts x 20 risks x 50 checks x \$0.25 = \$25,000** versus **\$250** in **214 seconds** on his 22-answer Jev demo sheet; and practitioner claims flagged for scrutiny in the closing chapter (**75%** building vs. **15%** shipping, **63%** refusing to put their name behind production launches, ~**2,000** internal Microsoft agents with **<1%** reuse, and **200 to 1,000** weekly human trace samples).

## Sources

- [Mahesh Yadav Podcast Transcript: AI Agent PM Roadmap (Aakash Gupta, September 13, 2025)](https://www.aakashg.com/mahesh-yadav-podcast-transcript/)
- [A FAANG PM's Guide to Practical AI Evals (Aakash Gupta with Mahesh Yadav, The Growth Podcast, November 24, 2026)](https://podcasts.apple.com/us/podcast/a-faang-pms-guide-to-practical-ai-evals/id1763555775?i=1000803692594)
- [How to land a \$1M+ AI PM job building AI agents and evals (Ashutosh Singh, Product Growth / Aakash Gupta, November 23, 2026)](https://www.aakashg.com/how-to-land-a-1m-ai-pm-job-building-ai-agents-and-evals/)
- [Practical AI Evals: A FAANG PM's 4-Step Guide (Aakash Gupta, November 24, 2026)](https://www.news.aakashg.com/p/practical-ai-evals)
- [A General Language Assistant as a Laboratory for Alignment (Amanda Askell et al., Anthropic, arXiv:2112.00861, December 1, 2021)](https://arxiv.org/abs/2112.00861)
- [Building Effective AI Agents (Anthropic Engineering, December 19, 2024)](https://www.anthropic.com/research/building-effective-agents)
- [How We Built Our Multi-Agent Research System (Anthropic Engineering, June 13, 2025)](https://www.anthropic.com/research/multi-agent-research-system)
- [Context Engineering for AI Agents: Lessons from Building Manus (Yichao Ji, Manus, July 18, 2025)](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)
- [Effective Context Engineering for AI Agents (Anthropic Engineering, September 29, 2025)](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents)
- ["Effective Harnesses for Long-Running Agents" (Anthropic Engineering, November 26, 2025)](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents)
- [Demystifying Evals for AI Agents (Anthropic Engineering, January 9, 2026)](https://www.anthropic.com/research/demystifying-evals-for-ai-agents)
- [A Practical Guide to Building AI Agents (OpenAI, January 15, 2026)](https://openai.com/business/guides-and-resources/a-practical-guide-to-building-ai-agents/)
- ["Harness Design for Long-Running Application Development" (Anthropic Engineering, March 24, 2026)](https://www.anthropic.com/research/harness-design-long-running-apps)
- [The Components of Agent Memory (Anthropic Engineering, November 6, 2026)](https://www.anthropic.com/research/components-of-agent-memory)
- [Don't Build Multi-Agents (Walden Yan, Cognition, June 12, 2025)](https://cognition.com/blog/dont-build-multi-agents)
- [Multi-Agents: What's Actually Working (Walden Yan, Cognition, April 22, 2026)](https://cognition.com/blog/multi-agents-working)
- [Why Do Multi-Agent LLM Systems Fail? (MAST) (Mert Cemri et al., arXiv:2503.13657, October 26, 2025)](https://arxiv.org/abs/2503.13657)
- [τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains (Shunyu Yao et al., arXiv:2406.12045, June 17, 2024)](https://arxiv.org/abs/2406.12045)
- [GPQA: A Graduate-Level Google-Proof Q&A Benchmark (David Rein et al., arXiv:2311.12022, November 20, 2023)](https://arxiv.org/abs/2311.12022)
- [A Field Guide to Rapidly Improving AI Products (Hamel Husain, March 24, 2025)](https://hamel.dev/blog/posts/field-guide/)
- [How To Use Decision Models for Evals (Hamel Husain and Antaripa Saha, October 20, 2026)](https://hamel.dev/blog/posts/decision-model-evals/)
- [Using TypeSafe's Jev for Evals (Annabell Schäfer and Hassieb Pakzad, Langfuse, September 18, 2026)](https://langfuse.com/blog/2026-09-18-using-typesafes-jev-for-evals)
- [Who Validates the Validators? Aligning LLM-Assisted Evaluation of LLM Outputs with Human Preferences (Shreya Shankar et al., arXiv:2404.12272, April 18, 2024)](https://arxiv.org/abs/2404.12272)
- [How We Broke Top AI Agent Benchmarks: And What Comes Next (Hao Wang et al., UC Berkeley RDI, April 2026)](https://rdi.berkeley.edu/blog/trustworthy-benchmarks-cont/)
- [Limitations of the LLM-as-a-Judge Approach for Evaluating LLM Outputs in Expert Knowledge Tasks (Annalisa Szymanski et al., arXiv:2410.20266, October 26, 2024)](https://arxiv.org/html/2410.20266v1)
- [A Review of Experiments with Synthetic Users (Jim Lewis and Jeff Sauro, MeasuringU, April 14, 2026)](https://measuringu.com/review-of-experiments-with-synthetic-users/)
