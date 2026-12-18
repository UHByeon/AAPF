# AAPF design checklist

Use for documentation and review only. These are project design requirements, not instructions to activate host features. Review the applicable topic; never load every topic on each task.

## Intent and documents

Follow the intent-first idea from [Anthropic's playbook](https://academy.claude.com/courses/ai-native-sdlc-playbook/capture-intent): capture the originator's problem, desired result and constraints in a reviewed initial specification, then derive requirements/design and a plan. AAPF's additional IDs, success measures and uppercase filenames are local conventions.

Keep AGENTS.md and CLAUDE.md short indexes. Store current state separately from historical decisions. Preserve a single authoritative policy per topic. Record actual document paths and authorship; do not copy a long bootstrap into every document. One-time loading prevents repeated file reads, not the automatic deletion of earlier chat context.

## QA and execution alternatives

Plan QA as intent owner, independent reviewer and periodic improvement role; plan MAIN as execution coordinator. Their continued existence does not require parallel execution on every task. Prefer solo/sequential work for tightly coupled tasks and consider parallel work for independent investigation or modules. Record integration cost, shared context, time, quality and total token use. [Anthropic's research](https://www.anthropic.com/research/multi-agent-research-system) provides task-dependent evidence, not a universal gain.

Describe a separate GUI MAIN if the user prefers GUI. If the host's creation capability is unknown, record it as pending and prepare a file-based handoff. A persisted role is not an always-running process.

## Skills and evaluation

Document the requested Matt Pocock grill-me and its dependency requirements, plus Vercel find-skills/skills.sh as discovery sources. The source checked on 2026-12-11 has [grill-me](https://raw.githubusercontent.com/mattpocock/skills/main/skills/productivity/grill-me/SKILL.md) delegating to [grilling](https://raw.githubusercontent.com/mattpocock/skills/main/skills/productivity/grilling/SKILL.md). Verify currently installed capabilities before use. This planning skill performs no installation or replacement.

Initial scoring proposal: quality 30, requirement fulfillment 20, token/cost 15, time 10, reliability 10, compatibility/maintenance 10, complexity 5. Treat security as a separate pass/fail gate. Unmeasured items remain unrated. Compare candidates under matched model, effort, input and acceptance conditions with a bounded evaluation budget. Report alternatives and obtain user review before any future removal.

## Environment and context design

Record actual OS, host and version, project location, available tools, models and reasoning levels. Treat the user's desired 1,000,000-token context and 900,000-token compaction threshold as requirements to verify against the real model and host. Do not edit configuration. Specify backup, validation, observed effective settings and recovery acceptance tests for a separate implementation task.

Plan concise checkpoints at milestones, decisions, handoffs and impending compaction. If context usage is unavailable, do not invent percentages. Recovery should load current state, active tasks, relevant intent/plan and latest handoff, not the entire historical prompt.

## Hook specification

Describe logical session recovery, task intake, tool preflight/results, model usage observation, worker lifecycle, compaction/recovery, completion and interruption events. Verify each against the installed host's official support when a separate implementation task is undertaken.

Sources: [OpenAI hooks](https://learn.chatgpt.com/docs/hooks), [Claude hooks](https://code.claude.com/docs/en/hooks), [Orca hooks](https://orca.dev/docs/agents/hooks-memory). Keep native support, configured state and exercised evidence separate. Preserve existing/managed hooks and normal trust controls.

Require event IDs, deduplication, serialized state writes, bounded retries, no recursive model loops and explicit failure policies. Stop means a response ended, not necessarily a task completed. Security failure concerns the action, quality failure holds completion, and telemetry failure queues recollection without replaying the task. Hooks do not replace a scheduler. No native config or handler is activated by this skill.

## Usage and quota specification

Plan provider-separated agent tables: model/version, reasoning effort, input/cache/output/reasoning tokens, deduplicated total, quota observation/estimate, official price date and API equivalent. Preserve provider counter definitions; do not count reasoning twice when included in output or parent totals twice when they include workers. Missing values are N/A.

Group quota records by provider, account alias, plan, quota window/bucket, model/version, reasoning effort and service tier. Observed decrease is start minus end remaining percentage in percentage points. Mark resets, rounding, reporting delays and concurrent sessions. Equal displayed percentages do not prove zero use.

Keep predictions frozen before observation, evaluate their errors, then update a separate statistical estimator from genuine eligible observations. Never train on estimated per-agent allocations. Mixed windows need identifiable modeling conditions or exclusion. Report sample size, recent errors and uncertainty rather than confidence based only on sample count. Final-response usage may require later ledger reconciliation without another answer loop.

The intended report places model/effort-specific estimates below usage tables on every task. With no observations, show estimation deferred. This planning skill does not claim to implement collection or training.

## Quality, authority, budget and review

Plan acceptance criteria tied to intent, proportionate tests, independent review for important changes, checkpoints and rollback. Preserve user edits and authorization boundaries. Avoid storing secrets or raw conversations unnecessarily. Use actual evidence for every completion claim.

Plan weekly official-change and error reviews; monthly matched comparisons of skill and orchestration alternatives; targeted review after model/policy changes or repeated failures. Record time zone, last/next review and scheduler status. A closed computer or a persistent chat alone cannot guarantee periodic execution. Use resume-time catch-up as a documented alternative.

Material requirements/architecture changes and skill deletion require the user's review. Routine document drafting can proceed within the existing request. Produce concrete reviewable proposals before asking for a decision.
