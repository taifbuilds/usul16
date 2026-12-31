import Link from "next/link";
import { notFound } from "next/navigation";
import type { NarratorDetailRead, RijalEntryRead } from "@/lib/api/types";
import { getNarrator, getNarratorTransmissionEdges } from "@/lib/api/books";
import { formatArabicText } from "@/lib/arabic";
import { amiri } from "@/lib/fonts";
import { NarratorAppearancesClient } from "@/components/narrator/NarratorAppearancesClient";
import { NarratorTransmissionEdgesClient } from "@/components/narrator/NarratorTransmissionEdgesClient";

export const dynamic = "force-dynamic";

const ENTRY_PREVIEW_CHARS = 6000;

function locationLabel(item: {
  volume_start: number | null;
  page_start: number | null;
  volume_end?: number | null;
  page_end?: number | null;
}): string | null {
  if (item.volume_start === null || item.page_start === null) return null;
  if (
    item.volume_end !== undefined &&
    item.page_end !== undefined &&
    item.volume_end !== null &&
    item.page_end !== null &&
    (item.volume_end !== item.volume_start || item.page_end !== item.page_start)
  ) {
    return `vol. ${item.volume_start}, pp. ${item.page_start}-${item.page_end}`;
  }
  return `vol. ${item.volume_start}, p. ${item.page_start}`;
}

function entryPreview(entry: RijalEntryRead): string {
  if (entry.text_raw.length <= ENTRY_PREVIEW_CHARS) return entry.text_raw;
  return `${entry.text_raw.slice(0, ENTRY_PREVIEW_CHARS)}\n\n[Entry preview truncated in the interface.]`;
}

/** What kind of record this profile stands on, so a reader can weigh it. */
function identityBadge(narrator: NarratorDetailRead): { label: string; meaning: string } | null {
  if (narrator.person_kind === "masum") {
    return { label: "Ma'sum", meaning: "One of the Fourteen Infallibles. Reports end with him; he is not graded as a narrator." };
  }
  if (narrator.person_kind === "bare_form_proxy") {
    return { label: "Bare-form proxy", meaning: "A short name that several men share. This page gathers mentions of the name, not one man's life." };
  }
  if (narrator.person_kind === "latent") {
    return { label: "Latent kinship", meaning: "Known only through a relative named in a chain. No rijal book has an entry for him." };
  }
  switch (narrator.person_origin) {
    case "mujam_entry":
      return { label: "Mu'jam entry", meaning: "Has his own entry in al-Khu'i's Mu'jam Rijal al-Hadith." };
    case "namazi_entry":
      return { label: "Namazi entry", meaning: "Recorded in al-Namazi's Mustadrakat, and not in the Mu'jam under this name." };
    case "external_rijal":
      return { label: "Early rijal entry", meaning: "Recorded in the early rijal books, and not in the Mu'jam under this name." };
    default:
      return null;
  }
}

function Figure({ label, value, note }: { label: string; value: number; note?: string }) {
  return (
    <div className="py-2">
      <dt className="text-sm text-muted">{label}</dt>
      <dd className="mt-1 text-2xl font-semibold tabular-nums text-foreground">{value.toLocaleString("en")}</dd>
      {note ? <dd className="mt-1 text-xs leading-5 text-muted">{note}</dd> : null}
    </div>
  );
}

export default async function NarratorPage({
  params,
}: {
  params: Promise<{ narratorId: string }>;
}) {
  const { narratorId } = await params;
  const narrator = await getNarrator(decodeURIComponent(narratorId));
  if (!narrator) notFound();
  const profileId = narrator.profile_id ?? String(narrator.id);
  const identity = identityBadge(narrator);
  // The network page and its ids know Mu'jam narrators only.
  const inNetwork = narrator.person_id === null || narrator.id !== narrator.person_id || narrator.person_origin === "mujam_entry";
  const aliases = narrator.aliases ?? [];
  const statements = narrator.statements ?? [];
  const rijalEntries = narrator.rijal_entries ?? [];
  const occurrences = narrator.occurrences ?? [];
  const appearanceCounts = narrator.appearance_counts ?? [];
  const appearances = narrator.appearances ?? [];
  const appearancesTotal = narrator.appearances_total ?? appearances.length;
  const occurrencesTotal = narrator.occurrences_total ?? occurrences.length;
  const initialTransmissionSourceBookId =
    appearanceCounts.find((count) => count.source_book_id === "11005")?.source_book_id ??
    appearanceCounts[0]?.source_book_id ??
    null;
  const transmissionEdges = await getNarratorTransmissionEdges(profileId, {
    sourceBookId: initialTransmissionSourceBookId ?? undefined,
    limit: 25,
    sampleLimit: 3,
  });

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 sm:py-14">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link href="/books" className="inline-flex min-h-11 items-center text-sm font-medium text-accent hover:underline">
          Back to library
        </Link>
        {inNetwork ? (
          <Link
            href={`/graph?narrator=${narrator.id}`}
            className="inline-flex min-h-11 items-center text-sm font-medium text-accent hover:underline"
          >
            View in the network →
          </Link>
        ) : null}
      </div>

      <header className="mt-5 border-b border-border pb-5">
        <p className="text-sm text-muted">Narrator profile</p>
        <h1 dir="rtl" lang="ar" className={`${amiri.className} mt-2 text-right text-4xl font-semibold text-foreground sm:text-5xl`}>
          {formatArabicText(narrator.canonical_name_ar)}
        </h1>
        <div className="mt-4 flex flex-wrap gap-2 text-sm text-muted">
          {identity ? (
            <span className="rounded-full border border-border-strong px-3 py-1 font-semibold text-foreground">
              {identity.label}
            </span>
          ) : null}
          {narrator.kunya ? <span className="rounded-full bg-badge px-3 py-1">{narrator.kunya}</span> : null}
          {narrator.nisba ? <span className="rounded-full bg-badge px-3 py-1">{narrator.nisba}</span> : null}
          {narrator.death_year_note ? (
            <span className="rounded-full bg-badge px-3 py-1">{narrator.death_year_note}</span>
          ) : null}
          {narrator.summary_status ? (
            <span className="rounded-full bg-badge-verified px-3 py-1 text-accent">
              {narrator.summary_status}
            </span>
          ) : null}
        </div>
        {identity ? <p className="mt-3 max-w-2xl text-sm leading-6 text-muted">{identity.meaning}</p> : null}
      </header>

      <dl className="grid grid-cols-2 gap-x-8 border-b border-border py-5 sm:grid-cols-4">
        <Figure
          label="Primary witness hadiths"
          value={narrator.primary_appearances_total}
          note="In the Four Books and other early works"
        />
        <Figure
          label="Secondary compendium citations"
          value={narrator.secondary_appearances_total}
          note="Later collections; not separate witnesses"
        />
        <Figure label="Rijal statements" value={statements.length} />
        <Figure label="Transmission notes" value={occurrencesTotal} />
      </dl>

      <NarratorTransmissionEdgesClient
        key={`edges-${profileId}`}
        profileId={profileId}
        counts={appearanceCounts}
        initialEdges={transmissionEdges}
        initialSourceBookId={initialTransmissionSourceBookId}
      />

      <NarratorAppearancesClient
        key={`appearances-${profileId}`}
        profileId={profileId}
        counts={appearanceCounts}
        initialAppearances={appearances}
        initialTotal={appearancesTotal}
      />

      <section className="mt-8 space-y-4">
        <h2 className="font-serif text-2xl font-semibold text-foreground">Names he is known by</h2>
        {aliases.length ? (
          <div dir="rtl" lang="ar" className={`${amiri.className} flex flex-wrap gap-2 text-right`}>
            {aliases.map((alias) => (
              <span key={alias.id} className="rounded-full border border-border px-3 py-1 text-lg">
                {formatArabicText(alias.alias_raw)}
                <span dir="ltr" className="ms-2 font-sans text-xs text-muted">
                  {[alias.alias_type.replaceAll("_", " "), alias.source_note].filter(Boolean).join(" · ")}
                </span>
              </span>
            ))}
          </div>
        ) : (
          <p className="text-sm text-muted">No other names have been recorded yet.</p>
        )}
      </section>

      <section className="mt-8 space-y-4">
        <h2 className="font-serif text-2xl font-semibold text-foreground">Rijal statements</h2>
        {statements.length ? (
          <div className="grid gap-3 lg:grid-cols-2">
            {statements.map((statement) => (
              <div key={statement.id} className="rounded-md border border-border bg-surface p-4">
                <p className="text-xs text-muted">
                  {statement.source_name} / {statement.statement_type} / confidence {statement.confidence}
                </p>
                <p dir="rtl" lang="ar" className={`${amiri.className} mt-2 text-right text-xl leading-loose`}>
                  {formatArabicText(statement.quote_raw)}
                </p>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-muted">No extracted rijal statements yet.</p>
        )}
      </section>

      <section className="mt-8 space-y-4">
        <h2 className="font-serif text-2xl font-semibold text-foreground">Rijāl source entries</h2>
        {rijalEntries.length ? (
          rijalEntries.map((entry) => (
            <details key={entry.id} className="rounded-md border border-border bg-surface">
              <summary className="flex cursor-pointer list-none flex-wrap items-center justify-between gap-3 px-5 py-4">
                <span>
                  <span className="block text-sm font-medium text-foreground">{entry.source_title}</span>
                  <span className="mt-1 block text-xs text-muted">
                    Record {entry.entry_number ?? "?"}
                    {locationLabel(entry) ? ` / ${locationLabel(entry)}` : ""}
                    {entry.content_status === "metadata_only" ? " / index witness" : ""}
                  </span>
                </span>
                {entry.source_url ? (
                  <a
                    href={entry.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex min-h-11 items-center text-sm font-medium text-accent hover:underline"
                  >
                    Source
                  </a>
                ) : null}
              </summary>
              <div className="border-t border-border px-5 py-4">
                {entry.title_raw ? (
                  <h3 dir="rtl" lang="ar" className={`${amiri.className} text-right text-2xl text-accent`}>
                    {formatArabicText(entry.title_raw)}
                  </h3>
                ) : null}
                {entry.content_status === "metadata_only" ? (
                  <p className="mt-3 text-sm leading-relaxed text-muted">
                    This source currently contributes a title-level index witness; no biography text was imported.
                  </p>
                ) : (
                  <p
                    dir="rtl"
                    lang="ar"
                    className={`${amiri.className} mt-3 whitespace-pre-wrap text-right text-xl leading-loose`}
                  >
                    {formatArabicText(entryPreview(entry))}
                  </p>
                )}
              </div>
            </details>
          ))
        ) : (
          <p className="text-sm text-muted">No rijāl source entry is attached to this narrator yet.</p>
        )}
      </section>

      <section className="mt-8 space-y-4">
        <details className="rounded-md border border-border bg-surface">
          <summary className="flex cursor-pointer list-none items-center justify-between px-5 py-4">
            <h2 className="font-serif text-2xl font-semibold text-foreground">Transmission notes</h2>
            <span className="text-xs text-muted">
              showing {occurrences.length} of {occurrencesTotal}
            </span>
          </summary>
          <div className="grid gap-2 border-t border-border p-4 sm:grid-cols-2">
            {occurrences.map((occurrence) => (
              <div key={occurrence.id} className="rounded-md border border-border bg-background p-3">
                <p className="text-xs text-muted">{occurrence.direction}</p>
                <p dir="rtl" lang="ar" className={`${amiri.className} mt-1 text-right text-lg`}>
                  {formatArabicText(occurrence.related_name_raw)}
                </p>
                {occurrence.source_ref_raw ? (
                  <p className="mt-1 text-xs text-muted">{occurrence.source_ref_raw}</p>
                ) : null}
              </div>
            ))}
            {!occurrences.length ? (
              <p className="text-sm text-muted">No transmission occurrence notes yet.</p>
            ) : null}
          </div>
        </details>
      </section>
    </div>
  );
}
