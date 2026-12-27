"use client";

import { useEffect, useState } from "react";

type State = "idle" | "copied" | "blocked";

/** Copies `value`. `label` names what is copied, for readers who cannot see what the button sits beside. */
export function CopyButton({
  value,
  label,
  text,
  primary = false,
}: {
  value: string;
  label: string;
  text: Record<State, string>;
  primary?: boolean;
}) {
  const [state, setState] = useState<State>("idle");

  useEffect(() => {
    if (state === "idle") return;
    const timer = setTimeout(() => setState("idle"), 2000);
    return () => clearTimeout(timer);
  }, [state]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(value);
      setState("copied");
    } catch {
      setState("blocked");
    }
  }

  return (
    <button
      type="button"
      onClick={copy}
      aria-label={`${text.idle}: ${label}`}
      className={`inline-flex min-h-11 shrink-0 items-center gap-2 rounded-md text-sm font-semibold transition-colors ${
        primary
          ? "bg-accent px-5 text-accent-foreground hover:bg-accent-strong"
          : `px-3 hover:bg-surface-2 hover:text-accent ${state === "copied" ? "text-accent" : "text-foreground/80"}`
      }`}
    >
      <svg aria-hidden viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" className="h-4 w-4">
        {state === "copied" ? <path d="m5 12.5 4.5 4.5L19 7.5" /> : <path d="M9 9h10v11H9zM15 9V4H5v11h4" />}
      </svg>
      <span role="status">{text[state]}</span>
    </button>
  );
}
