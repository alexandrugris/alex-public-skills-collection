FROM THE TRENCHES · AGENT SKILLS · 2026-11-19

# Skills that ship tests beat skills that ship prose.

For years I have kept a reading list. This list has grown so long (and it still grows) that I will probably never touch most of the entries. I still wanted to get to them, so the only choice I have is to summarize them, get the gist, and move forward. AI can help, and I want it to sound human. Not the usual AI voice: the same metaphors, the same inflated verbs, the same closing moral.

So I made the leap. For the last two months I have been listening almost exclusively to podcasts I made for myself, because I wanted content customized to what I was interested in that particular week. And it feels like the future: high-quality content, extremely customized, produced on demand. But this degree of customization, this future, only works if the agent writes in your voice and follows your rules. Hence the problem : how to write your taste down once, as files the production agent loads and evolves every time. These four skills do that for mine.

- **`anti-ai` keeps prose human:** my measured voice as 514 regex patterns plus house rules, run as code, not as a prompt.
- **`blog-writer` is the pipeline that produced this post:** research with real links, structure, voice, lint, fact-check, and a gate that waits for my approval.
- **`source-verifier` audits quotes and concepts against primary sources:** an optional adversarial pass before approval, with guardrails so verification never rewrites the essay.
- **`alexandru-style` is my site's design system:** 21 tokens and templates, so anything rendered looks like alexandrugris.ro.

## Structure: one folder, a manifest, references, code, and controls.

The layout repeats four times. A `SKILL.md` manifest carries the frontmatter (a `name`, and a `description` written as a trigger: "use when ...") plus the instructions. A `references/` directory holds the detail, which the agent reads on demand. Code does the mechanical work. A `tests/` directory holds controls in both directions: cases that must pass and cases that must fail.

```mermaid
flowchart LR
    M["SKILL.md<br/>frontmatter: name + description<br/>instructions"] -->|"always in context"| R["agent routes by description"]
    M --> REF["references/<br/>detail, loaded on demand"]
    M --> CODE["code<br/>scanner, checkers, scripts"]
    M --> T["tests/<br/>controls in both directions"]
    CODE --> W["does the mechanical work"]
    T -->|"gate"| G["run_all.sh"]
```

`anti-ai` is `check_tells.py` (753 lines) loading `patterns.json` (514 versioned patterns; 60 high, 284 medium, 170 low severity; English, Romanian, French) and printing every hit with line, severity, and a fix. Verdicts: FAIL on any HIGH, REVIEW on MEDIUM only, PASS otherwise. The scanner exempts quotes and literal contexts and reports each exemption. The house rules measure rhythm: sentence-length bands, an em-dash budget, word length. The hard rules live in `AGENTS.md`: fix the text, never the detector; when a metaphor goes, expand it into the concrete mechanism (rule 1b); the fixtures keep their declared direction. Today that means 152 MUST-FAIL rows all firing and 96 MUST-PASS rows all clean, across 248 CSV rows in three languages. The scanner also self-scans the skill's own docs: 0 HIGH, 0 MEDIUM.

`blog-writer` runs six passes in order:

- **Brief:** topic, reader, angle, and length.
- **Research:** every external claim gets a URL opened in the session, and open gaps stay flagged.
- **Structure:** the pass picks a Diataxis archetype instead of defaulting to a listicle.
- **Prose:** it writes in voice, runs `../anti-ai/check_tells.py` on the draft, and blocks on HIGH hits.
- **Fact-check:** at most 2 rounds; contradictions, dead links, and fabrications block, and you delete or recast an unverifiable claim, never give it an invented source.
- **Review gate:** it presents sources, findings, and gaps, and waits for approval.

The machine gate is `tests/validate_draft.py`; its controls are a clean draft that passes, plus a tell-laced seed and a planted-fabrication draft that must fail.

`alexandru-style` is `design-system.md`, 134 lines with a 21-token `:root` block distilled from the CSS of alexandrugris.ro. `brand/` holds the full toolkit, from the canonical `tokens.css` to eight render scripts. The bar is `tests/check_styled.py`: the sample page passes; the anti-sample (white ground, gradient headline, text shadow, dashed rules, centred copy, emoji) must fail.

The wiring between them:

```mermaid
flowchart LR
    B["Brief"] --> R["Research pass<br/>sources + open gaps"] --> P1["Pass 1<br/>structure archetype"] --> P2["Pass 2<br/>prose in voice"] --> L["anti-ai lint<br/>../anti-ai/check_tells.py"] --> F["Fact-check<br/>max 2 rounds"] --> G["Review gate<br/>waits for approval"]
    L -->|"HIGH hits block"| P2
```

```mermaid
flowchart TB
    R["bash run_all.sh"] --> A1["anti-ai fixtures + self-scan"]
    R --> A2["clean draft passes"]
    R --> A3["seed-tell draft must FAIL"]
    R --> A4["planted fabrication must FAIL"]
    R --> A5["style sample passes"]
    R --> A6["style anti-sample must FAIL"]
    R --> A7["+ 6 more controls, incl. root self-scan"]
    A1 --> G["exit 0: ALL GREEN (14/14 controls)"]
    A2 --> G
    A3 --> G
    A4 --> G
    A5 --> G
    A6 --> G
    A7 --> G
```

`AGENTS.md` does the routing for coding agents: load the skill that owns the task, never edit the scanner or the pattern file, treat everything under `*/tests/` as a control, prove every change with `run_all.sh`, which runs all fourteen controls in their declared directions and self-scans the root files. When Vibe told me `blog-writer` did not exist on the day I built these four skills, the cause was two lines of YAML. If you write your own skill, check its frontmatter with a tool: Vibe matches the `name` field against a pattern. I had written `name:` with a literal block, which keeps its trailing newline, and Vibe's name pattern rejected it: 104 warnings in the log, two skills silently skipped. A plain scalar fixed it.

## What Anthropic, OpenAI, and the spec say to do.

- The [Agent Skills spec](https://agentskills.io/specification): a directory with a required `SKILL.md` (frontmatter plus instructions) and optional `scripts/`, `references/`, `assets/`; frontmatter always in context, the rest on demand (progressive disclosure); keep `SKILL.md` under 500 lines; relative paths one level deep; check with `skills-ref validate`; `name` must match `^[a-z0-9]+(-[a-z0-9]+)*$`.
- [Anthropic's engineering post](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills): the format became an open standard in December 2025; skills are folders of instructions, scripts, and resources; bundled code executes without entering the model's context, so it stays deterministic and repeatable.
- [Anthropic, Building effective agents](https://www.anthropic.com/research/building-effective-agents): the systems that worked used simple composable patterns, not frameworks; routing exists for separation of concerns; start with plain workflows, add agents only where the task needs them.
- [Claude skill-authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices): the `description` field is what picks the right skill among 100 or more, so write specific triggers; test the skill on every model you plan to run; match the degree of freedom you give the agent to how hazardous the task is.
- [OpenAI's guide to evals for skills](https://developers.openai.com/blog/eval-skills): an eval is prompt, captured run, checks, score; 10 to 20 prompts per skill catch regressions; start from a small CSV and grow it; include negative controls (`should_trigger=false`); deterministic graders first.
- [Mistral Vibe docs](https://docs.mistral.ai/vibe/code/cli/skills): Vibe follows the same spec, so skills are portable; discovery from `~/.vibe/skills/`, `./.vibe/skills/`, `./.agents/skills/`; review any skill that can call write-capable tools before enabling it; keep project skills in `./.vibe/skills/` for code review; pin a commit for reproducible output.
- [Diataxis](https://diataxis.fr/start-here/): pick the documentation archetype on purpose (tutorial, how-to, reference, explanation); the compass is action versus cognition and study versus work.
- [Steve Kinney's skeptical take](https://stevekinney.com/writing/agent-skills): skills are context management, not "smarter prompts"; verification skills pay off most; build the evals before the skill, with a baseline run without it.

## My four skills against the advice.

| Best practice (source) | anti-ai | blog-writer | source-verifier | alexandru-style |
|---|---|---|---|---|
| Small `SKILL.md`, progressive disclosure ([spec](https://agentskills.io/specification)) | manifest plus 7 reference docs loaded on demand | manifest plus 4 pass files | manifest plus 2 scripts and 2 references | 134-line spec plus `brand/` references |
| `description` as trigger text ([Claude](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)) | "use when prose must read as human" | "load when asked to write or revise an article" | "audit quotes, DOIs, and concepts on a finished draft" | "load for any styled deliverable" |
| Deterministic code for the mechanical work ([Anthropic](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills)) | `check_tells.py` over `patterns.json` | `validate_draft.py` calls the scanner | `audit_sources.py` plus `guardrails.py` snapshot/check | `check_styled.py` plus 8 render scripts |
| Controls in both directions, CSV, negative cases ([OpenAI](https://developers.openai.com/blog/eval-skills)) | 248 fixture rows: 152 MUST-FAIL, 96 MUST-PASS | clean draft passes; seed and planted-fabrication fail | clean draft passes; bad citations fail; essay collapse blocked | sample passes; anti-sample fails |
| Test on every model you run ([Claude](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)) | patterns are model-agnostic regex | pipeline is model-agnostic; voice lives in references | verifier protocol is read-only and model-agnostic | tokens are model-agnostic |
| Freedom matched to hazard ([Claude](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)) | scanner advises; it never edits text | review gate waits for approval; escalation routes to Pass 1 | max 2 audit loops with a hard stop; impasses go to the author | checker advises; a human renders |
| One concern per folder ([Building effective agents](https://www.anthropic.com/research/building-effective-agents)) | linter only | pipeline only | verification only | style only |
| Doc archetypes ([Diataxis](https://diataxis.fr/start-here/)) | references are reference-type docs | Pass 1 picks the article archetype | protocol and custodian rules are reference-type docs | per-medium recipes in the manifest |
| Reviewable in code review, pin a commit ([Vibe](https://docs.mistral.ai/vibe/code/cli/skills)) | one repo, one gate script | same repo, same gate | same repo, same gate | same repo, same gate |
| Frontmatter checked by a tool ([spec](https://agentskills.io/specification)) | the literal-block `name` newline bug; plain scalar fixed it | same fix | same fix | same fix |

The gain: the mechanical parts run the same on every machine and every model, and a control that stops firing tells me a pattern broke. The cost is maintenance. Every pattern bump is a version bump with fixtures to keep green, and the regex linter overreaches by design, so REVIEW stays a human call.

## I calibrated the linter by arguing with my own agent.

The calibration was trial and error with traces. I ran the scanner on model drafts, read every hit in the trace, and fed the agent feedback until the rules matched what I object to. When a rule was wrong, I fixed the rule and versioned it: v0.12.0 repaired a dead conjunction guard (stray 0x08 bytes) and added the parallel-pair heuristic; v0.12.1 added the mirrored-summary heuristic and the clean-scan sign-off. When the text was wrong, I fixed the text.

I measured against human text. My blog gave the house rules: two eras, and the current one runs about 15 words per sentence, addresses the reader directly, and contains one em-dash in 55,700 words. Against the same blocklist, an internal memo and an unedited work doc scored 0 HIGH, while a model draft scored 3 HIGH in about a thousand words. Density, not the single hit, is the tell. That is why there are three verdicts: FAIL, REVIEW, PASS, and why good human writing often scores REVIEW.

Multilingual came from the same method: Romanian and French got their own annexes and their own fixture rows, with a recipe to recalibrate the word-length numbers, which are English-calibrated. Today a pattern that stops firing, in any of the three languages, fails the gate.

## Things broke that day, and I decided every fix.

I pushed to the wrong path at 13:25 and clobbered the root README; the gate flagged it and I cleaned up twelve commits' worth of stray copies by 14:09. A binary test came back corrupted (a 48,223-byte PNG returned as 71,444 bytes), so I measured the bytes, concluded the connector writes text only, and archived the brand snapshot as base64 in 11 parts with a SHA-256 restore. When our own docs tripped the scanner, I humanized the docs by quoting the example phrases, not by editing the detector. I decided every fix. The gate made sure it held: `run_all.sh` went in at 15:45 and has printed ALL GREEN since.

## Good editing is a set of rules you can run.

From the sources, the principles behind these skills:

- **Edit what you can measure.** Voice becomes numbers (sentence length, em-dash count, word length), then a scanner checks them. Deterministic graders first, rubric grading after. ([OpenAI evals guide](https://developers.openai.com/blog/eval-skills))
- **Check the mechanical parts with tools, not eyes.** The spec ships `skills-ref validate` for exactly the newline bug I hit. ([spec](https://agentskills.io/specification))
- **Give the agent only what it needs now.** The manifest routes, the references load on demand. ([spec](https://agentskills.io/specification))
- **Define good before you polish.** Evals and controls first, with a baseline run and negative cases. ([OpenAI](https://developers.openai.com/blog/eval-skills), [Kinney](https://stevekinney.com/writing/agent-skills))
- **Route feedback to the pass that owns it.** Structure goes back to the structural pass, wording to the copy pass, facts to research. ([Building effective agents](https://www.anthropic.com/research/building-effective-agents))
- **Did you open the link behind every external claim?** If you cannot check a claim, delete it or recast it; never invent a source.
- **Separate the mechanical from the judgment.** Code decides what it can (FAIL), the human keeps the REVIEW call, and a PASS draft still gets a human read.

## The gate is still green, and the skills run offline.

`bash run_all.sh` still exits 0 with all fourteen controls in their declared direction. A fresh session loads all four skills after the frontmatter fix. If you want to try the skills, the collection is MIT-licensed and runs offline with plain Python: no accounts, no telemetry. This post lives in the repo at `articles/skills-architecture.md`.

Colophon: I designed, built, and iterated these four skills with Mistral Large as the model, running in Vibe, across 46 commits on 2026-11-19. The patterns, gates, and numbers are mine; the format belongs to the open standard.

## Sources

- [Agent Skills specification](https://agentskills.io/specification)
- [Anthropic Engineering: Equipping agents for the real world with Agent Skills](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills)
- [Claude Platform Docs: Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- [Anthropic Research: Building effective agents](https://www.anthropic.com/research/building-effective-agents)
- [OpenAI Developers: Testing agent skills systematically with evals](https://developers.openai.com/blog/eval-skills)
- [Diataxis: Start here](https://diataxis.fr/start-here/)
- [Mistral Vibe docs: Skills](https://docs.mistral.ai/vibe/code/cli/skills)
- [Steve Kinney: Agent skills, stripped of hype](https://stevekinney.com/writing/agent-skills)
