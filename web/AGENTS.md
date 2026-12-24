<!-- BEGIN:nextjs-agent-rules -->
# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` before writing any code. Heed deprecation notices.
<!-- END:nextjs-agent-rules -->

## Engineering Laws (Abdi, 23 Dec 2026)

Before editing ANY code, prompt, or workflow file, read `ENGINEERING-LAWS.md` at the repository root (`../ENGINEERING-LAWS.md` from `web/`) and pass its 5-Question Pre-Edit Gate below. ENGINEERING-LAWS.md is governance for coding agents and architects only: NEVER inject it into production customer-facing LLM prompts (clinician chat, support reply prompts, ad copy prompts, reply banks). Also read the whole of `ZERO-SPAGHETTI-ARCHITECTURE.md` at the repository root; like ENGINEERING-LAWS.md, it is governance for coding agents and architects only and must never be injected into production customer-facing LLM prompts.

## Anti-Spaghetti & Root-Cause Protocol

Before editing ANY code, prompt, or workflow file, pass the 5-Question Pre-Edit Gate:

1. Culprit Sentence / Control Loop (Meadows + Leveson + Ousterhout): Find and rewrite the exact upstream sentence, classifier, or control flaw in place. NEVER append "NOTE: except if...", "IMPORTANT: unless...", or stack a downstream regex bandage.

2. MECE & Single Truth (Minto + Evans + Pragmatic Programmer): Keep shared classifiers in ONE file (zero duplicate regexes) and verify sibling workflows never claim the same symptom or leak across bounded contexts.

3. 2nd-Order Side Effects & Inversion (Dörner + Munger + Duke): Check how this edit could accidentally break 5 normal happy-path cases before touching disk.

4. Gall's Subtraction & 1-Page Caps (Gall + Gawande + Zinsser): Simplify/prune first (one-in, one-out under strict line caps) and cut cluttered wording. Aim for zero or negative net line growth when fixing bugs.

5. Regression Proof (Dalio + Fowler): Lock every fixed boundary with a targeted unit test (positive case + sibling negative case) before committing.
