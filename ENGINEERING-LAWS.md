The 17-Book Anti-Spaghetti & Systems-Thinking AI Kit

Drop this into your repo as ENGINEERING-LAWS.md (and reference the 5-Question Pre-Edit Gate in AGENTS.md / CLAUDE.md / .cursorrules) so your coding AI stops bolting on tactical patches, eliminates contradictions, and leaves every module simpler than it found it.

Critical rule: Keep this as a governance doc for coding agents and architects — NEVER inject it into production customer-facing LLM prompts (0 runtime token bloat).

I. Software Architecture & Fighting Complexity (6 Books + 2 Classic Papers)

A Philosophy of Software Design — John Ousterhout
Core Law — Strategic Fixes & Deep Modules: Every fix must leave the architecture simpler and clearer than before. Never bolt on a tactical exception patch ("just fix this bug fast"); rewrite the culprit rule or deep module cleanly in place. Minimize change amplification and cognitive load.

The Pragmatic Programmer — David Thomas & Andrew Hunt
Core Law — DRY Single Source of Truth & Broken Windows: Every shared classifier, policy threshold, or safety boundary lives in ONE exported module. Never duplicate regexes or business rules across two files. Fix the very first sloppy "broken window" immediately before the AI copies it everywhere.

Domain-Driven Design — Eric Evans
Core Law — Bounded Contexts & Ubiquitous Language: Draw hard walls between distinct domains (e.g., Customer Support vs Billing/Disputes vs Public Reviews vs Ops). Vocabulary, prompts, and side-effects from one context must NEVER leak across borders into another.

Refactoring — Martin Fowler
Core Law — Boy Scout Rule & Rule of Three: Leave every touched file cleaner than you found it. On the 3rd recurrence of a pattern or ad-hoc learning, fold it into its proper canonical module and delete the duplicate notes.

Out of the Tar Pit (Ben Moseley & Peter Marks) & Simple Made Easy (Rich Hickey)
Core Law — Frozen Facts → Pure Decision → Single Executor: Separate simple (de-twined, single-purpose) from easy (quick copy-paste bandage). Freeze input state first, compute decisions via pure functions (zero hidden I/O), and pass typed verdicts to one executor.

Clean Architecture (Robert C. Martin) & The Goal (Eliyahu Goldratt)
Core Law — Single Choke-Points & Theory of Constraints: Route all outbound comms through ONE gatekeeper, all money mutations through ONE ledger, and all routing through ONE classifier. Only add machinery at true system bottlenecks.

II. Systems Failure, Safety & Learning Without Drift (6 Books)

The Logic of Failure — Dietrich Dörner
Core Law — Anti-"Repair-Service" Behaviour: Smart people (and AIs) wreck complex systems by jumping straight to fix the loudest failure while ignoring 2nd-order side effects on every other case. Always ask: "If I tighten this rule for Case A, which 5 normal cases could it accidentally break?"

Thinking in Systems — Donella Meadows
Core Law — Fix the Upstream Lever, Never Downstream Bandages: Don't stack output regex blockers after an AI messes up. Find the exact upstream sentence, prompt constraint, or classifier causing the bad decision and rewrite it at the root.

Systemantics — John Gall
Core Law — Gall's Law: "A complex system that works is invariably found to have evolved from a simple system that worked; new systems breed new problems." Always ask "What can we delete, merge, or simplify?" before adding a new layer, prompt rule, or feature flag.

Engineering a Safer World (Nancy Leveson — STAMP) & Drift into Failure (Sidney Dekker)
Core Law — Control-Loop Debugging: Bad AI outputs aren't "dumb AI" — they are broken control constraints or invisible shadow flows running outside your main control loop (e.g., an old webhook/cron firing behind your gatekeeper's back, or a prompt sentence literally ordering robotic behaviour). Fix the control loop, not the symptom.

Release It! — Michael Nygard
Core Law — Bulkheads & Fail-Closed Money Locks: Isolate fast user-facing paths, background sweeps, and heavy scrapers into separate bulkheads so one jam never takes down everything. Any DB/API lookup failure on money or destructive actions MUST fail CLOSED.

Designing Data-Intensive Applications — Martin Kleppmann
Core Law — Immutable Append-Only Flight-Recorder: Log 100% of EXECUTED, SKIPPED, BLOCKED_RETRY, and ESCALATED decisions with frozen input snapshots to an append-only log so every failure can be replayed deterministically without guessing.

III. Decision Calibration, MECE Rules & Crisp Prompts (5 Books)

The Minto Pyramid Principle — Barbara Minto
Core Law — MECE Rule Boundaries: Prompts, workflows, and routers must be Mutually Exclusive, Collectively Exhaustive (MECE) — zero two workflow docs may claim the same trigger/symptom.

The Checklist Manifesto — Atul Gawande
Core Law — 1-Page Caps & One-In, One-Out Pruning: Both humans and LLMs obey concise 1-page checklists (35–75 lines) and hallucinate over 4,000-word prompt blobs. Enforce hard line caps in CI and apply one-in, one-out pruning whenever a doc nears its cap.

Poor Charlie's Almanack (Charlie Munger) & Thinking in Bets (Annie Duke)
Core Law — Inversion & Anti-Resulting: Invert every proposed change ("How could this fail catastrophically on an edge case?"). Never rewrite policy off one weird noisy outlier ("resulting") — validate changes against a real historical replay set.

Principles — Ray Dalio
Core Law — Pain + Reflection = Progress: Turn every real production mistake into ONE crisp general principle (never a one-off anecdote) and lock it permanently with a 1-line regression test.

On Writing Well — William Zinsser
Core Law — Zero-Clutter Prose: Strip corporate padding, filler qualifiers, and redundant disclaimers from both your AI instructions and user-facing copy. Every sentence must earn its place.

Copy-Paste Block for Your AI (AGENTS.md / CLAUDE.md / .cursorrules)

markdown

Anti-Spaghetti & Root-Cause Protocol

Before editing ANY code, prompt, or workflow file, pass the 5-Question Pre-Edit Gate:

Culprit Sentence / Control Loop (Meadows + Leveson + Ousterhout): Find and rewrite the exact upstream sentence, classifier, or control flaw in place. NEVER append "NOTE: except if...", "IMPORTANT: unless...", or stack a downstream regex bandage.

MECE & Single Truth (Minto + Evans + Pragmatic Programmer): Keep shared classifiers in ONE file (zero duplicate regexes) and verify sibling workflows never claim the same symptom or leak across bounded contexts.

2nd-Order Side Effects & Inversion (Dörner + Munger + Duke): Check how this edit could accidentally break 5 normal happy-path cases before touching disk.

Gall's Subtraction & 1-Page Caps (Gall + Gawande + Zinsser): Simplify/prune first (one-in, one-out under strict line caps) and cut cluttered wording. Aim for zero or negative net line growth when fixing bugs.

Regression Proof (Dalio + Fowler): Lock every fixed boundary with a targeted unit test (positive case + sibling negative case) before committing.

How to Mechanically Enforce It (So the AI Can't Ignore It!)

Prompt instructions alone slowly fade in long sessions. Pair the .md above with 3 mechanical locks:

Pre-Edit / Post-Edit Hook (PreToolUse / PostToolUse): A tiny Node/Python script that hard-blocks any AI edit that: 

Appends bolted-on patch phrases ("NOTE: except if", "OVERRIDE:", "IMPORTANT: unless")

Exceeds a file's strict line cap (e.g., 65–75 lines per workflow doc)

Leaks forbidden strings (internal names, secrets, retired IDs)

Duplicates a shared classifier regex outside your single classifiers.ts file

CI Unit Tests on Prompt/Playbook Files: Treat prompt/workflow .md files like real code — assert line caps, banned phrases, required boundaries, and zero overlapping triggers on every commit.

Periodic "Zero-Growth" Contradiction Audit: Once a month (or every ~10 learnings), have a separate reasoning model read ALL workflow docs side-by-side (~350 lines total) specifically to hunt MECE overlaps, fold repeated learnings into canonical steps, and delete obsolete guards.
