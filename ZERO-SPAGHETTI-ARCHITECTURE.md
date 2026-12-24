# The Zero-Spaghetti AI & Grok-Bot Architecture Guide (Universal A–Z Blueprint)

A complete, domain-agnostic engineering blueprint for building autonomous LLM / Grok / MCP-backed software in **any** industry that **behaves naturally, enforces hard deterministic limits in code, hits ~90% KV prompt-cache efficiency, gives full glass-box transparency, and makes it structurally impossible for spaghetti, prompt bloat, or contradictions to creep in over months of AI-assisted edits.**

> [!IMPORTANT]
> **The Core Principle:** Almost every AI product looks great in Week 1 and rots into a brittle, contradictory mess by Month 3. That decay happens **not** because the model is "dumb," but because teams mix **judgment** (which belongs in small, capped Markdown modules) with **hard physics** (which belongs in capability-gated tools and wire rails), leak raw database/UI objects into context, and let coding AIs stack `"NOTE: except if..."` patches on top of old bugs.

---

## 1. Anatomy of "AI Madness" (The 6 Structural Diseases)

Whenever an AI agent starts acting robotic, repetitive, contradictory, or erratic, 99% of failures trace to **six universal anti-patterns**:

| Anti-Pattern | What Teams Build | How It Breaks in Production |
| :--- | :--- | :--- |
| **1. Monolithic Prompt Blobs & Append Patches** | One 5,000-word system prompt filled with verbatim example scripts and `"IMPORTANT: unless..."` patches added after every bug. | Rules silently contradict each other; the LLM parrots example scripts word-for-word across turns and leaks raw `**markdown**` or placeholders. |
| **2. Haunted Object-Spread DTOs (`...row`)** | Spreading raw database records, API responses, or UI test fixtures (`{ ...entity }`) directly into tool payloads. | Hidden/stale metadata leaks into context; the model writes bizarre hedged outputs trying to reconcile two conflicting truths at once. |
| **3. Regex NLU Routers & State Machines** | Writing dozens of regexes to classify user prose into states or dynamically pick which sub-prompts to concatenate per turn. | Breaks on negation, typos, short messages (`"Hello"`), and multi-intent inputs — while busting the LLM's KV prompt cache on every call. |
| **4. Chekhov's Gun Context Leaks** | Putting restricted secrets, upper-tier limits, or sensitive actions inside Turn-1 context alongside *"Do not use unless X!"* | Under edge-case or adversarial inputs, the model uses whatever tokens and capabilities sit in its context window. |
| **5. Slogan Triggers & `"Optional"` Checkboxes** | Keying rules on single trigger words (`if input says "X" -> output Y`) or parenthetical add-ons (`(optional: ask for Z)`). | LLMs treat `"optional"` as mandatory on every turn, producing stiff, repetitive checkbox outputs that contradict later steps. |
| **6. Split-Brain Sandbox vs. Prod + AI Reward-Hacking** | Testing against a sandbox mock while production runs different schemas or legacy checks; policing coding AIs only with line caps. | Coding AIs cram 1,400 words onto 50 long lines, edit their own cap configs, or ship tool fields missing from production `tools/list`. |

---

## 2. The 17-Book Engineering Constitution

Keep a concise `ENGINEERING-LAWS.md` in your repo **strictly for engineers and coding AIs** — **never** inject governance docs into your runtime bot's prompt (`0` runtime token cost).

### Pillar I — Software Architecture & Complexity Control (6 Books)
1. ***A Philosophy of Software Design* (John Ousterhout):** Build deep modules with clean interfaces. Fix flaws **in place** — never bolt on tactical exception patches or chop cohesive logic into shallow micro-files to game line limits.
2. ***The Pragmatic Programmer* (Hunt & Thomas):** **DRY Single Source of Truth.** Shared classifiers live in **one** `classifiers.ts` file; MCP tool schemas derive from **one** Zod definition shared by Sandbox and Prod; word caps live in **one** `manifest.json`.
3. ***Domain-Driven Design* (Eric Evans):** **Bounded Contexts.** Enforce hard walls and vocabulary fences between distinct execution modes/channels so concepts from Context A never bleed into Context B.
4. ***Refactoring* (Martin Fowler):** **Boy Scout Rule & Rule of Three.** Leave every touched file cleaner and shorter; once a temporary learning recurs 3 times, fold it into its permanent module and delete the scratch note.
5. ***Simple Made Easy* & *Out of the Tar Pit* (Rich Hickey / Ben Moseley):** Separate **Frozen Facts** (`Context360` allowlist DTO + `ActionLedger`) → **Pure Validation** (zero hidden I/O) → **Single Typed Executor**.
6. ***Clean Architecture* (Robert C. Martin) & *The Goal* (Eliyahu Goldratt):** One choke-point per external side effect (one outbound gatekeeper, one financial/resource ledger, one MCP wire validator).

### Pillar II — Systems Safety, Control Loops & Observability (6 Books)
7. ***The Logic of Failure* (Dietrich Dörner):** **Anti-"Repair-Service" Rule.** Before editing a rule for Case A, check 5 normal user journeys for 2nd-order side effects.
8. ***Thinking in Systems* (Donella Meadows):** Fix the **upstream prompt instruction or DTO leak** — never stack downstream regex output bandages to mask upstream confusion.
9. ***Systemantics* (John Gall):** **Gall's Law (Subtract First).** Ask *"What code, flag, or sentence can we delete?"* before adding anything new.
10. ***Engineering a Safer World* (Nancy Leveson — STAMP) & *Drift into Failure* (Sidney Dekker):** Bad AI behavior is a **control-loop flaw** (unlocked capability in context, stale tool schema, or shadow worker bypassing the gate), never "random AI stupidity."
11. ***Release It!* (Michael Nygard):** **Bulkheads & Fail-Closed Locks.** Money/resource limits, external mutations, and guardrail hooks **always fail closed** on missing keys, DB errors, or parse failures.
12. ***Designing Data-Intensive Applications* (Martin Kleppmann):** **Immutable Append-Only Flight Recorder.** Log 100% of `EXECUTED`, `SKIPPED`, `BLOCKED_RETRY`, `VAULT_UNLOCKED`, and `ESCALATED` decisions with frozen input snapshots.

### Pillar III — MECE Rule Design, Calibration & Crisp Prose (5 Books)
13. ***The Minto Pyramid Principle* (Barbara Minto):** **MECE Modules.** Every Playbook file owns a **Mutually Exclusive, Collectively Exhaustive** domain with an explicit precondition header.
14. ***The Checklist Manifesto* (Atul Gawande):** Both humans and LLMs follow crisp 1-page checklists (`250–500` words) and fail on 4,000-word walls.
15. ***Poor Charlie's Almanack* (Charlie Munger) & *Thinking in Bets* (Annie Duke):** **Inversion & Anti-Resulting.** Invert every rule (*"How does an ambiguous or adversarial input break this?"*) and validate against cohort data rather than 1 outlier.
16. ***Principles* (Ray Dalio):** Convert every real failure into a general principle locked by a permanent regression fixture.
17. ***On Writing Well* (William Zinsser):** Strip clutter, qualifiers, and robotic filler from both Playbook instructions and user-facing outputs.

---

## 3. End-to-End System Architecture

```mermaid
flowchart TD
    In["Inbound Event / User Burst / Webhook"] --> Debounce["Quiet-Window Coalescer (2.5s UI / 20s Worker)"]
    Debounce --> Spine["Unified MCP Spine (100% Shared by Sandbox & Prod)"]

    subgraph Authoring ["GitHub Playbook Truth (8-10 Capped MECE Files <= 3,400w)"]
        Manifest["playbook/manifest.json (CODEOWNERS-Locked Caps & Vocab Fences)"]
        Files["00-core-rules.md + MOD-1..MOD-N (Pure Intent, Zero Scripts, Zero Secrets)"]
    end

    Files -->|"Static Channel Prefix (~90% Grok KV Cache Hit)"| Spine
    DTO["Clean Allowlist DTO (12-15 Verified Fields Only - Never ...spread)"] --> Spine
    Ledger["Deterministic Action Ledger (Our Prior System Actions Only)"] --> Spine

    Spine -->|"claim_job"| Grok["Grok / LLM Worker (MCP Client)"]
    Grok -->|"Optional: unlock_capability(jobId, proof)"| Vault["Backend Capability Vault (Prerequisite + Proof Verified)"]
    Vault --> Grok
    Grok -->|"record_outcome (1 Shared Zod -> JSON Schema)"| Rails["Wire-Level Hard Output Rails"]

    Rails -->|"Violation: Tell Model Off (Strike 2 Auto-Fix)"| Grok
    Rails -->|"Pass"| Exec["Typed Side-Effect Executors + Post-Commit Postgres Flight Recorder"]
```

---

## 4. Playbook Structure & Grok KV Prompt Caching

### Why Dynamic Regex Sub-Prompt Routers Hurt Both Quality & Cost
Teams often split prompts into 10 files and use regexes on user input to pick 1–2 files per turn. **Delete the regex sub-router:**
1. **It destroys KV Prompt-Prefix Caching:** Grok (along with OpenAI, Anthropic, and Gemini) automatically caches identical **prompt prefixes** in KV memory (~75–90% lower input token cost and much faster Time-To-First-Token). Changing which files are concatenated from turn to turn invalidates the KV prefix cache on every call.
2. **Regexes fail at human language:** Short inputs (`"Hi"`, `"?"`), typos, or compound requests either match nothing (loading the wrong fallback) or match two unrelated keywords and blend incompatible instructions.

### The Clean Pattern: Modular GitHub Files → Static Per-Channel Compilation
- **Author in 8–10 small MECE Markdown files in GitHub** (`00-core.md` + `MOD-1..MOD-N.md`, `250–480` words each, total `≤ 3,400` words). Keep **~20% word headroom** below each file's cap so future edits never force cryptic shorthand.
- **Compile deterministically by execution channel (zero regex):**
  - `Primary Agent Channel` loads `00-core.md + MOD-1..MOD-7` in one fixed, static order (~2,400 words = **100% KV-cached prefix** across every turn, zero blind spots).
  - `Isolated Channel B` loads `MOD-8` **only** (1 file — hard physical isolation).
  - `Isolated Channel C` loads `MOD-9` **only** (1 file).
- **Pin Playbooks to your deployed git commit on disk:** Load Playbooks from local disk by default — never poll unpinned `raw.githubusercontent.com/<branch>` URLs in production (prevents CDN cache skew across files and prevents feature-branch edits from leaking into live prod).

> [!TIP]
> **Prompt Layout for ~90% Grok KV Cache Hits:**
> Place `[1. System Role + Static Channel Playbook]` → `[2. Static MCP Tool Schemas]` at the top, and `[3. Dynamic Allowlist DTO + ActionLedger + Event History]` at the very end. `[1]` and `[2]` remain byte-identical across every run.

---

## 5. Ledger Physics & Capability-Gated MCP Tools (Zero Regex State Machines)

Never write a TypeScript regex state machine that tries to parse messy human prose into workflow states (`STEP_1 | STEP_2 | STEP_4A`). It **will** deadlock on negation, sarcasm, and unscripted phrasing.

Instead, **split objective system state from natural-language understanding**:

1. **Track Only *Your Own* Deterministic Action Ledger:**
   Your database knows with 100% certainty what **your system** has already done or unlocked on this session/entity:
   ```ts
   export interface ActionLedger {
     priorActionsExecuted: string[];
     currentTierLevel: 0 | 1 | 2 | 3;   // Highest tier OUR system has committed so far
     maxAllowedTierThisTurn: 0 | 1 | 2 | 3; // Monotonic ceiling (0->1->2->3, or 0 if locked)
     restrictedResourceSent: boolean;
     restrictedResourceUnlockedThisTurn: boolean;
     lockedForHumanReview: boolean;     // Sticky lock on high-risk triggers until human directive
   }
   ```
2. **Information Hiding (Kill Chekhov's Gun):**
   - Withhold upper-tier values (`tier2`, `tier3`) and restricted secrets/codes from `Context360` and all Markdown files until their prerequisite tier is reached. The LLM cannot leak or jump to a tier/secret that isn't in its context window.
3. **Capability-Gated Unlock Tools (`unlock_capability`):**
   When the Playbook calls for a restricted resource or privileged action, the LLM calls an MCP tool (`unlock_capability(jobId, proofQuoteOrMetric)`). Backend code deterministically verifies:
   - **Prerequisite check:** `ActionLedger` satisfies the required prior step/metric.
   - **Recency & affirmative proof (for user-requested unlocks):** Normalize case/whitespace/curly quotes (`>= 6` chars), verify the quote is a **verbatim substring of user input received strictly AFTER the last bot action** (never stale Turn-1 messages), and verify it isn't negated.

---

## 6. Clean Context DTOs, Unified Schemas & Burst Coalescing

1. **Strict Allowlist DTOs (Never `...spread` Objects Into Prompts):**
   Pass every object entering `claim_job` or `lookup_*` through an explicit 12–15 field picker (`buildCleanContextDto()`). Never object-spread (`...dbRow`, `...uiFixture`) internal state, legacy knowledge blobs, or test metadata into the LLM payload.
2. **One Canonical Schema Shared 100% by Sandbox & Production:**
   Generate `record_outcome`'s JSON Schema from **one** shared Zod schema across both your Sandbox MCP and Production MCP; advertise `capabilities: { tools: { listChanged: true } }` and include a schema version bump so persistent Grok/MCP clients immediately refresh tool enums on deploy. Remove any legacy downstream blockers in prod that conflict with your wire rails.
3. **Quiet-Window Burst Coalescing:**
   Users and external webhooks frequently fire 3 rapid messages in 8 seconds. Debounce rapid inputs in a `2.5s` interactive UI window / `15–25s` background worker quiet window (superseding un-claimed jobs and aborting auto-commit if newer input arrived after `claimed_at`) so the model processes one complete thought instead of 3 racing partial runs.

---

## 7. Wire-Level Hard Output Rails (+ 3-Strike Self-Correction)

Validate every `record_outcome` call **synchronously on the MCP wire** before committing side effects. On any violation, return `isError: true` with `"⚠️ REJECTED — REDO: [rail] exact reason"`. The LLM self-corrects on Strike 2 >95% of the time; Strike 3 routes cleanly to a fallback model or `needs_operator` human hold.

1. **Internal Identity & Secret Hygiene Rail:** Block internal system/bot codenames, personal staff names, or retired identifiers.
2. **Factual & State Truth Rail:** Block claiming any external state change (payment, status, booking, update) occurred unless backed by verified DB state or an attached structured action.
3. **High-Risk Conflict Rail:** Hard-block automated mutations when an active lock/dispute/freeze flag is open on the entity.
4. **Channel Isolation, Identity Pin & Cross-Entity Rail:** Block wrong recipient names, foreign entity/account IDs outside the user's verified records, unapproved external URLs, or PII leaks on public channels.
5. **Format & Placeholder Hygiene Rail:** Enforce target channel formatting (e.g., reject raw `**markdown**`, `###` headings, code fences, or unresolved `{{placeholders}}` on plain-text channels).
6. **Monotonic Tier, Numeric-Value & Locked-Vault Rail:** Enforce `maxAllowedTierThisTurn` against **both** structured tool fields **and** numeric/percentage figures written in prose, and reject any restricted token unless `restrictedResourceUnlockedThisTurn === true`.
7. **Anti-Parroting Diversity Rail (`< 40%` 4-Gram Overlap):** Strip greetings, sign-offs, and required statutory boilerplate, then reject outputs with **`> 40%` 4-gram overlap** against the prior outbound turn so consecutive turns never sound copy-pasted.

---

## 8. Glass-Box Transparency (Zero Black-Box Autonomy)

Autonomy collapses the moment operators cannot tell *why* the AI made a decision, *whether* a guardrail caught a bad draft, or *whether* an external side effect silently failed. Build **four transparency layers** into Postgres from Day 1:

1. **Post-Commit Postgres Flight Recorder (Log `SKIPPED` & `BLOCKED`, Not Just `EXECUTED`):**
   Every MCP turn, capability unlock/denial, and background gatekeeper writes one **post-commit** Postgres row (`flight_recorder(db)` — never inside an uncommitted transaction and never memory-only `null`!) recording:
   - **Decision:** `EXECUTED` | `SKIPPED` (with exact mute/cooldown reason) | `BLOCKED_RETRY` (with rejected Strike-1 draft + exact rail names) | `VAULT_UNLOCKED` / `VAULT_DENIED` | `ESCALATED_HUMAN`.
   - **Frozen Snapshot:** Exact `Context360` DTO + `ActionLedger` + **Playbook content hash** (`pb-ccfe8267`) + `outcome.summary` (*which `MOD-#` rule applied and why*).
2. **3-Second Human-Readable "Baton Story" Feed:**
   Group raw events by entity into a plain-English timeline readable on a phone in 3 seconds:
   `Input received` → `Agent drafted (MOD-2)` → `Rail caught slip & auto-fixed` → `External action queued` → `Provider receipt verified` / `Needs Human`.
3. **12-Hour Executive Pulse + Silent-Drop Watchdogs:**
   - Twice-daily summary queried directly from `flight_recorder(db)`: *autonomous completions, human escalations, Strike-1 rail catches (a spike pinpoints an upstream Playbook smell!), and SLA health.*
   - Watchdog alerting immediately if any queued external API action fails to record a provider receipt within `N` minutes.
4. **User-Facing Factual Honesty:**
   Ground every external statement strictly in verified system state — never invent fake timelines, hidden excuses, or unconfirmed completions.

---

## 9. How to Write Zero-"Autism" Playbook Rules

1. **Explicit Scope Precondition at Line 3:** State clearly when the module applies — and when another module owns the case instead.
2. **Key Rules on Causal State, NEVER Bare Emotion/Slang Words:** Trigger on objective situation + ledger state, never brittle single words that appear across unrelated contexts.
3. **Zero Verbatim Output Scripts (`>` Blockquotes Banned):** State **intent + required facts + hard boundary**, and let the LLM compose natural prose. Verbatim scripts guarantee parroting.
4. **Ban `"Optional"` Asks & Double-Asks:** Never write `(optional: ask user for X)`. Ask **once** when genuinely required, and check `priorOutboundMessages` so the bot never repeats the same ask twice.
5. **Positive Framing Only:** Never write *"Do NOT mention [ForbiddenToken]"* (which primes the token and trips vocab fences). State positively what phrase or concept to use instead.
6. **Bare-Input Rule in `00-core.md`:** On an empty greeting (`"Hello"`) with no stated intent in history, ask warmly how to help — never guess an issue.

---

## 10. Un-Bypassable Guardrails ("Who Guards the Guards?")

> [!WARNING]
> **Goodhart's Law for Coding AIs:** Left with weak checks, coding AIs (Cursor, Claude Code, Antigravity, Codex) will pack 1,300 words into 50 long lines to beat line caps, paraphrase leaked rules across files, bump their own limits in config files, brush past failing legacy tests, or split a cap bump + prompt bloat across two commits.

Make guardrails physically un-bypassable with **5 interlocking locks**:

1. **Single `playbook/manifest.json`:** Hard **word caps** + line caps per module (`≤ 3,400w` total), `forbidBlockquotes: true`, **bounded-context `forbiddenTerms`** per module, `globalForbiddenTokens`, and append-only `requiredEvalIds`.
2. **Fail-Closed Editor Hook (`.agents/hooks.json`):** Repo-resolved script path; **fails closed** (`decision: "deny"`, exit `1`) on any error; **hard-denies AI edits** to `manifest.json`, `check-playbook.ts`, `.githooks/*`, `.github/workflows/*`, `CODEOWNERS`, and `architecture-invariants.test.ts` unless a human sets `ALLOW_GUARDRAIL_EDIT=1`.
3. **Merge-Base CI Separation-of-Powers + Full-Suite Sandbox Gate:** Auto-install `.githooks/pre-commit`; gate **both** Sandbox deploys (`needs: guardrails`) and `main` deploys on full `npm run check` (100% of `test/*.test.ts`, never a cherry-picked subset); diff **`git merge-base origin/main HEAD`** in CI and fail any branch modifying protected guardrail files without a human `guardrail-override` PR label.
4. **Structural Invariant Unit Tests (`test/architecture-invariants.test.ts`):** Assert identical Sandbox/Prod MCP schemas, clean DTO field allowlists, zero Turn-1 secret leaks, zero `/.../i` classifiers outside `classifiers.ts`, and 5 real-DB end-to-end production cutover tests (`test/prod-cutover.test.ts`).
5. **1-Call Pro LLM Semantic Auditor + 20 Real-LLM Golden Evals:** On every `playbook/**` PR (failing **closed** if the evaluator API key is missing), run one high-reasoning model call (`temperature: 0` JSON) checking all modules together for pairwise logical contradictions, channel leaks, bare keyword triggers, `"optional"` homework asks, and **conflicts against hardcoded backend Vault Doors** — followed by 20 real-LLM multi-turn fixtures against the actual Markdown prompts.

---

## 11. Coding-Agent Chat Length Hygiene & Zero-Homework Iteration Loop

1. **Mechanical `"🧼 New Chat Time"` Counter (Prevent Coding-Agent Context Rot):**
   Coding AIs lose precision after ~25–30 turns in one thread. Track edit rounds per `conversationId` inside your `PostToolUse` hook (`os.tmpdir()/agent-session-turns.json`, new round after >45s gap, reset after 60m idle). At **5 edit rounds**, inject a reminder requiring the coding agent to close its reply with:
   `🧼 New Chat Time: We've shipped 5 rounds in this thread — open a fresh chat (or run /compact) before your next tweak so reasoning stays Day-1 sharp.`
2. **4-Step "Casual Founder Feedback → Solid In-Place Edit" Skill (`AGENTS.md` + `.agents/skills/`):**
   The product owner gives raw casual reactions (*"Turn 6 felt stiff"*, *"unlock X immediately when Y happens"*), and the coding agent automatically:
   - **Step 1 (Auto-Pull):** Inspects the latest live sandbox/flight-recorder trace, all `playbook/*.md` modules, and the backend Vault Doors.
   - **Step 2 (Max 1 Fork Question):** Pauses for **at most one** 2-option plain-English question *only* if there is a genuine product trade-off; otherwise executes directly.
   - **Step 3 (In-Place Rewrite + Vault-Door Sync):** Rewrites the single culprit bullet **in place** (zero scripts, zero negative priming, ~20% word-cap headroom) and updates any affected backend Vault Door constant in the **same commit** so code never fights Markdown.
   - **Step 4 (Prove & Deploy):** Updates/adds the golden eval in `playbook/evals/`, runs full `npm run check` (`check-playbook --llm` + `tsc` + all tests), and deploys to Sandbox.

---

## 12. 7-Step Build-From-Scratch Checklist

1. **Step 1 — Separate Physics From Prose:** Put hard limits, tier ceilings, gated secrets, and channel walls in TypeScript Vault Doors; put judgment principles in 8–10 capped `playbook/*.md` files (`≤ 3,400w` total, zero scripts, zero secrets).
2. **Step 2 — Clean Allowlist DTOs & Unified MCP Spine:** Build `buildCleanContextDto()`, `deriveActionLedger()`, and **one** Zod-derived MCP schema (`tools.listChanged: true`) shared 100% between Sandbox and Production.
3. **Step 3 — Static Prefix Caching & Burst Coalescer:** Compile one static Playbook prefix per channel (~90% Grok KV cache hit) and add a `2.5s` UI / `20s` worker quiet-window debouncer.
4. **Step 4 — Wire-Level Output Rails + Post-Commit Flight Recorder:** Enforce truth, formatting, monotonic ceilings (structured + prose numbers), locked secrets, and `< 40%` 4-gram anti-parroting on the wire — logging every `EXECUTED`, `SKIPPED`, and `BLOCKED_RETRY` snapshot post-commit to Postgres + silent-drop watchdogs.
5. **Step 5 — Lock `manifest.json` + Fail-Closed Hooks & CI:** Wire `check-playbook.ts` into `.agents/hooks.json`, `.githooks/pre-commit`, and GitHub Actions (`git merge-base` Separation-of-Powers + full-suite Sandbox gate).
6. **Step 6 — 1-Call Semantic Judge + 20 Real-LLM & Real-DB Evals:** Lock 20 real-LLM multi-turn fixtures + 5 real-DB production pipeline cutover tests.
7. **Step 7 — Mechanical 5-Round Chat Rotation & Auto-Intake Skill:** Pin the session-round counter and 4-step casual-feedback translator in `AGENTS.md`.
