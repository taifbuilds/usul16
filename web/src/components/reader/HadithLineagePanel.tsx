"use client";

import Link from "next/link";
import { useId, useState } from "react";
import { DisclosureChevron } from "@/components/ui/DisclosureChevron";
import { getHadithLineage } from "@/lib/api/books";
import type { HadithLineageRead, HadithLineageSummary, LineagePeer } from "@/lib/api/types";
import { formatArabicText, formatArabicTitle } from "@/lib/arabic";
import { COLLECTION_NAMES } from "@/lib/corpus-maturity";
import { amiri } from "@/lib/fonts";

// Where a report comes from and where it went: the earlier books it quotes, the
// later ones that quote it, and its parallels. Sources are print provenance, so
// they carry bronze; the links themselves stay green.

const GROUPS = [
  { key: "quoted_from", title: "Quoted from", note: "Earlier sources this entry takes its text from." },
  { key: "quoted_in", title: "Quoted in", note: "Later compendia that repeat this report. They add no new witness." },
  { key: "parallel_primary", title: "Parallel primary transmissions", note: "The same report in other early works." },
  { key: "internal_repeats", title: "Repeats in the same work", note: "The compiler gives this report again elsewhere." },
] as const;

function arabicDigits(value: string | number): string {
  return String(value).replace(/\d/g, (digit) => "٠١٢٣٤٥٦٧٨٩"[Number(digit)]);
}

function peerCitation(peer: LineagePeer): string {
  return [
    peer.volume_start !== null ? `ج ${arabicDigits(peer.volume_start)}` : null,
    `ص ${arabicDigits(peer.page_start)}`,
    peer.printed_number ? `ح ${arabicDigits(peer.printed_number)}` : null,
  ]
    .filter(Boolean)
    .join(" ");
}

function plural(count: number, one: string, many: string): string {
  return `${count.toLocaleString("en")} ${count === 1 ? one : many}`;
}

function PeerLink({ peer }: { peer: LineagePeer }) {
  // The edition («- ط الاسلامية») is on the book page; a citation needs the work.
  const work = formatArabicTitle(peer.book_title_ar).split(/\s*-\s*ط/)[0];
  return (
    <span className="inline-flex flex-wrap items-baseline gap-x-2">
      <Link
        href={`/hadith/${encodeURIComponent(peer.public_id)}`}
        className="inline-flex min-h-6 flex-wrap items-baseline gap-x-2 text-accent hover:underline"
      >
        <bdi dir="rtl" lang="ar" className={`${amiri.className} text-lg leading-snug`}>
          {work} · {peerCitation(peer)}
        </bdi>
        <span className="font-mono text-xs">{peer.public_id}</span>
      </Link>
      <span className="text-xs tabular-nums text-muted">{Math.round(peer.score / 10)}% match</span>
    </span>
  );
}

function PeerRow({ peer }: { peer: LineagePeer }) {
  return (
    <li className="py-3">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <PeerLink peer={peer} />
        <Link
          href={`/read/${peer.book_id}/${peer.volume_start ?? 1}/${peer.page_start}`}
          className="inline-flex min-h-6 items-center text-xs text-gold hover:underline"
        >
          Printed page
        </Link>
      </div>
      {peer.matn_excerpt_ar ? (
        <p dir="rtl" lang="ar" className={`${amiri.className} mt-1 text-right text-base leading-loose text-muted`}>
          {formatArabicText(peer.matn_excerpt_ar)}
        </p>
      ) : null}
    </li>
  );
}

export function HadithLineagePanel({
  publicId,
  summary,
  declaredSources,
  lineage = null,
}: {
  publicId: string;
  summary: HadithLineageSummary | null;
  declaredSources: string[];
  /** The full lists, where the page already holds them; otherwise loaded on demand. */
  lineage?: HadithLineageRead | null;
}) {
  const ledgerId = useId();
  const [full, setFull] = useState(lineage);
  const [open, setOpen] = useState(lineage !== null);
  const [error, setError] = useState<string | null>(null);

  const links = [
    summary?.quoted_in_count ? `Quoted in ${plural(summary.quoted_in_count, "later entry", "later entries")}` : null,
    summary?.parallel_primary_count
      ? plural(summary.parallel_primary_count, "primary parallel", "primary parallels")
      : null,
    summary?.internal_repeat_count ? plural(summary.internal_repeat_count, "repeat", "repeats") : null,
  ].filter(Boolean);
  const quotedFrom = summary?.quoted_from_count ?? 0;
  if (quotedFrom === 0 && links.length === 0 && declaredSources.length === 0) return null;

  // A named source with no traced report is still the reader's best lead.
  const untraced = summary ? summary.unresolved_cited_sources : declaredSources;

  function toggle() {
    setOpen(!open);
    if (open || full) return;
    setError(null);
    getHadithLineage(publicId)
      .then(setFull)
      .catch((reason: unknown) => {
        setError(reason instanceof Error ? reason.message : "Could not load the source links.");
      });
  }

  return (
    <section
      dir="ltr"
      lang="en"
      aria-label="Sources and parallels"
      className="mt-6 border-t border-border pt-4 text-left font-sans text-sm"
    >
      {quotedFrom > 0 ? (
        <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
          <span className="font-semibold text-gold">Quoted from</span>
          {summary?.quoted_from_top.map((peer) => <PeerLink key={peer.public_id} peer={peer} />)}
        </div>
      ) : null}

      {untraced.length > 0 ? (
        <p className="mt-1 leading-6 text-muted">
          <span className="font-semibold text-gold">Names as its source</span>{" "}
          {untraced.map((source, index) => (
            <span key={source}>
              {index > 0 ? ", " : ""}
              <bdi>{COLLECTION_NAMES[source] ?? source}</bdi>
            </span>
          ))}
          <span>. No matching report has been traced there yet.</span>
        </p>
      ) : null}

      {quotedFrom + links.length > 0 ? (
        <button
          type="button"
          onClick={toggle}
          aria-expanded={open}
          aria-controls={ledgerId}
          className="mt-1 inline-flex min-h-11 items-center gap-2 font-medium text-accent hover:underline"
        >
          {links.length > 0 ? links.join(" · ") : "Compare with the source"}
          <DisclosureChevron className={`motion-safe:transition-transform ${open ? "rotate-180" : ""}`} />
        </button>
      ) : null}

      <div id={ledgerId} hidden={!open} aria-live="polite">
        {error ? <p className="py-2 text-muted">{error}</p> : null}
        {!full && !error ? <p className="py-2 text-muted">Loading the source links…</p> : null}
        {full
          ? GROUPS.filter((group) => full[group.key].length > 0).map((group) => (
              <div key={group.key} className="border-t border-border pt-4 pb-1">
                <h3 className="font-semibold text-foreground">
                  {group.title}{" "}
                  <span className="font-normal tabular-nums text-muted">
                    {full[`${group.key}_total`].toLocaleString("en")}
                  </span>
                </h3>
                <p className="text-xs leading-6 text-muted">{group.note}</p>
                <ul className="mt-1 divide-y divide-border">
                  {full[group.key].map((peer) => (
                    <PeerRow key={peer.public_id} peer={peer} />
                  ))}
                </ul>
              </div>
            ))
          : null}
      </div>
    </section>
  );
}
