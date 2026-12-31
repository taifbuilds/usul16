"use client";

import Link from "next/link";
import { useState } from "react";
import type {
  NarratorBookAppearanceCountRead,
  NarratorHadithAppearanceRead,
} from "@/lib/api/types";
import { getNarratorHadithAppearances } from "@/lib/api/books";
import { formatArabicText } from "@/lib/arabic";
import { COLLECTION_NAMES } from "@/lib/corpus-maturity";
import { amiri } from "@/lib/fonts";

const PAGE_SIZE = 30;

function appearanceLocation(appearance: NarratorHadithAppearanceRead): string {
  const page =
    appearance.page_start === appearance.page_end
      ? `p. ${appearance.page_start}`
      : `pp. ${appearance.page_start}-${appearance.page_end}`;
  return [
    `vol. ${appearance.volume_start ?? "?"}`,
    page,
    appearance.printed_number ? `no. ${appearance.printed_number}` : null,
  ]
    .filter(Boolean)
    .join(" / ");
}

function AppearanceCard({ appearance }: { appearance: NarratorHadithAppearanceRead }) {
  return (
    <article className="rounded-lg border border-border bg-surface p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <Link
            href={`/hadith/${encodeURIComponent(appearance.public_id)}`}
            className="inline-flex min-h-11 items-center font-mono text-sm text-accent hover:underline"
          >
            {appearance.public_id}
          </Link>
          <p className="mt-1 text-xs text-muted">{appearance.book_title}</p>
          <p className="mt-0.5 text-xs text-muted">{appearanceLocation(appearance)}</p>
        </div>
        <Link
          href={`/read/${appearance.book_id}/${appearance.volume_start ?? 1}/${appearance.page_start}#hadith-${appearance.hadith_id}`}
          className="inline-flex min-h-11 items-center text-xs font-medium text-accent hover:underline"
        >
          Open in reader
        </Link>
      </div>
      <div className="mt-3 flex flex-wrap gap-2 text-xs text-muted">
        <span className="rounded-full bg-badge px-2 py-0.5">chain {appearance.chain_number}</span>
        <span className="rounded-full bg-badge px-2 py-0.5">node {appearance.node_position + 1}</span>
        {appearance.confidence !== null ? (
          <span className="rounded-full bg-badge-verified px-2 py-0.5 text-accent">
            {appearance.confidence}% {appearance.resolution_method ?? "resolved"}
          </span>
        ) : null}
      </div>
      {appearance.section_title ? (
        <p dir="rtl" lang="ar" className={`${amiri.className} mt-3 text-right text-base text-muted`}>
          {formatArabicText(appearance.section_title)}
        </p>
      ) : null}
      <p dir="rtl" lang="ar" className={`${amiri.className} mt-2 text-right text-lg leading-loose`}>
        {formatArabicText(appearance.matn_excerpt)}
      </p>
    </article>
  );
}

export function NarratorAppearancesClient({
  profileId,
  counts,
  initialAppearances,
  initialTotal,
}: {
  profileId: string;
  counts: NarratorBookAppearanceCountRead[];
  initialAppearances: NarratorHadithAppearanceRead[];
  initialTotal: number;
}) {
  const [sourceBookId, setSourceBookId] = useState<string | null>(null);
  const [appearances, setAppearances] = useState(initialAppearances);
  const [total, setTotal] = useState(initialTotal);
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const selectedLabel = sourceBookId
    ? (COLLECTION_NAMES[sourceBookId] ??
      counts.find((count) => count.source_book_id === sourceBookId)?.title_original ??
      sourceBookId)
    : "all books";

  async function load(nextSourceBookId: string | null, shown: NarratorHadithAppearanceRead[]) {
    setLoading(true);
    setMessage(null);
    try {
      const page = await getNarratorHadithAppearances(profileId, {
        sourceBookId: nextSourceBookId ?? undefined,
        skip: shown.length,
        limit: PAGE_SIZE,
      });
      if (!page) throw new Error("This profile is no longer available.");
      setSourceBookId(nextSourceBookId);
      setAppearances([...shown, ...page.appearances]);
      setTotal(page.total);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not load appearances");
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="mt-8 space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="font-serif text-2xl font-semibold text-foreground">Hadith appearances</h2>
          <p className="mt-1 text-sm text-muted">
            Showing {appearances.length} of {total} resolved hadiths in {selectedLabel}, early works before later compendia.
          </p>
        </div>
      </div>

      {counts.length ? (
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => void load(null, [])}
            disabled={loading}
            className={`min-h-11 rounded-full border px-3 py-1 text-sm ${
              sourceBookId === null
                ? "border-accent bg-badge-verified text-accent"
                : "border-border text-muted hover:border-accent hover:text-accent"
            }`}
          >
            All books: {initialTotal}
          </button>
          {counts.map((count) => (
            <button
              key={count.source_book_id}
              type="button"
              onClick={() => void load(count.source_book_id, [])}
              disabled={loading}
              className={`min-h-11 rounded-full border px-3 py-1 text-sm ${
                sourceBookId === count.source_book_id
                  ? "border-accent bg-badge-verified text-accent"
                  : "border-border text-muted hover:border-accent hover:text-accent"
              }`}
            >
              {COLLECTION_NAMES[count.source_book_id] ?? count.title_original}: {count.total}
            </button>
          ))}
        </div>
      ) : null}

      {appearances.length ? (
        <div className="grid gap-3 lg:grid-cols-2">
          {appearances.map((appearance) => (
            <AppearanceCard key={appearance.public_id} appearance={appearance} />
          ))}
        </div>
      ) : (
        <p className="text-sm text-muted">No resolved hadith appearances yet.</p>
      )}

      <div className="flex flex-wrap items-center gap-3">
        {appearances.length < total ? (
          <button
            type="button"
            onClick={() => void load(sourceBookId, appearances)}
            disabled={loading}
            className="min-h-11 rounded-lg border border-border px-4 py-2 text-sm font-medium text-accent hover:border-accent disabled:opacity-50"
          >
            {loading ? "Loading..." : "Load more"}
          </button>
        ) : null}
        {message ? <p className="text-sm text-muted">{message}</p> : null}
      </div>
    </section>
  );
}
