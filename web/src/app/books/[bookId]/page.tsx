import Link from "next/link";
import Image from "next/image";
import { notFound } from "next/navigation";
import { getBook, getBookHadithStats, getBookKitabs } from "@/lib/api/books";
import { formatArabicTitle } from "@/lib/arabic";
import { amiri } from "@/lib/fonts";
import { INDEXED_SOURCE_BOOK_IDS } from "@/lib/corpus";
import { ContentBadge } from "@/components/books/ContentBadge";
import { getEditionCover } from "@/components/books/BookCard";
import type { BookHadithStatsRead, BookLineagePeerBookCount } from "@/lib/api/types";
import { COLLECTION_NAMES, corpusMaturity } from "@/lib/corpus-maturity";
import type { Metadata } from "next";

export const dynamic = "force-dynamic";

export async function generateMetadata({ params }: { params: Promise<{ bookId: string }> }): Promise<Metadata> {
  const { bookId } = await params;
  const book = await getBook(Number(bookId));
  if (!book) return { title: "Collection not found" };
  const title = COLLECTION_NAMES[book.source_book_id] ?? book.title_normalised;
  return {
    title,
    description: `Read ${title} with printed-page provenance and available hadith-level research data.`,
    alternates: { canonical: `/books/${book.id}` },
  };
}

function witnessRole(stats: BookHadithStatsRead): string {
  if (stats.is_derivative_compendium) {
    return "Derivative compendium. It quotes earlier books, so its reports are never counted as separate witnesses.";
  }
  if (stats.corpus_tier === "collection") {
    return "Supporting collection. Its reports can be read and traced, but are not counted as primary witnesses.";
  }
  return "Primary witness. Its reports carry the compiler's own chains and can testify independently.";
}

function LedgerFigure({ label, value, detail }: { label: string; value: number; detail?: string }) {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-x-4 py-3">
      <dt className="text-muted">{label}</dt>
      <dd className="font-semibold tabular-nums text-foreground">
        {value.toLocaleString("en")}
        {detail ? <span className="ms-2 font-normal text-muted">{detail}</span> : null}
      </dd>
    </div>
  );
}

function LinkedBooks({ title, total, books, empty }: {
  title: string;
  total: number;
  books: BookLineagePeerBookCount[];
  empty: string;
}) {
  return (
    <div className="min-w-0">
      <h3 className="font-semibold text-foreground">
        {title} <span className="font-normal tabular-nums text-muted">{total.toLocaleString("en")}</span>
      </h3>
      {books.length > 0 ? (
        <ol className="mt-2 divide-y divide-border border-t border-border">
          {books.map((peer) => (
            <li key={peer.book_id}>
              <Link href={`/books/${peer.book_id}`} className="flex min-h-11 items-center justify-between gap-4 py-2 text-accent hover:underline">
                <span className="min-w-0 break-words">
                  {COLLECTION_NAMES[peer.source_book_id] ?? <bdi lang="ar">{formatArabicTitle(peer.title_original)}</bdi>}
                </span>
                <span className="tabular-nums text-muted">{peer.link_count.toLocaleString("en")}</span>
              </Link>
            </li>
          ))}
        </ol>
      ) : (
        <p className="mt-2 border-t border-border pt-3 leading-6 text-muted">{empty}</p>
      )}
    </div>
  );
}

function CorpusLedger({ stats }: { stats: BookHadithStatsRead }) {
  const share = (count: number) => `${Math.round((count / stats.total_human_nodes) * 100)}%`;
  const linked =
    stats.quoted_from_total + stats.quoted_in_total + stats.parallel_primary_total + stats.internal_repeat_total;
  return (
    <section aria-labelledby="ledger-heading" className="mt-12 border-t border-border pt-8 text-sm">
      <h2 id="ledger-heading" className="font-serif text-2xl font-semibold text-foreground">
        Collection corpus and quotation ledger
      </h2>
      <p className="mt-2 max-w-2xl leading-7 text-muted">{witnessRole(stats)}</p>

      <div className="mt-6 grid gap-x-12 gap-y-8 md:grid-cols-2">
        <div>
          <h3 className="font-semibold text-foreground">Reports</h3>
          <dl className="mt-2 divide-y divide-border border-y border-border">
            <LedgerFigure label="Segmented reports" value={stats.segmented_hadith_count} />
            <LedgerFigure label="With a printed chain" value={stats.chained_hadith_count} />
            {stats.context_attributed_count > 0 ? (
              <LedgerFigure label="Attributed from context" value={stats.context_attributed_count} />
            ) : null}
            <LedgerFigure label="No chain parsed" value={stats.no_printed_chain_count} />
          </dl>
        </div>
        <div>
          <h3 className="font-semibold text-foreground">Names in the chains</h3>
          {stats.total_human_nodes > 0 ? (
            <dl className="mt-2 divide-y divide-border border-y border-border">
              <LedgerFigure label="Chains" value={stats.total_chains_count} />
              <LedgerFigure label="Identified" value={stats.resolved_human_nodes} detail={share(stats.resolved_human_nodes)} />
              <LedgerFigure label="Several possible men" value={stats.ambiguous_human_nodes} detail={share(stats.ambiguous_human_nodes)} />
              <LedgerFigure label="Not identified" value={stats.unresolved_human_nodes} detail={share(stats.unresolved_human_nodes)} />
            </dl>
          ) : (
            <p className="mt-2 border-t border-border pt-3 leading-6 text-muted">No chains have been parsed in this collection yet.</p>
          )}
        </div>
      </div>

      {linked > 0 ? (
        <>
          <div className="mt-10 grid gap-x-12 gap-y-8 md:grid-cols-3">
            <LinkedBooks title="Where this book quotes from" total={stats.quoted_from_total} books={stats.top_quoted_sources} empty="No quotation from an earlier held book has been traced." />
            <LinkedBooks title="Collections quoting this book" total={stats.quoted_in_total} books={stats.top_quoting_collections} empty="No later collection has been found quoting it." />
            <LinkedBooks title="Parallel primary collections" total={stats.parallel_primary_total} books={stats.top_parallel_collections} empty="No parallel in another early work has been traced." />
          </div>
          {stats.internal_repeat_total > 0 ? (
            <p className="mt-6 text-muted">
              Links between repeated reports within this book: {stats.internal_repeat_total.toLocaleString("en")}.
            </p>
          ) : null}
        </>
      ) : (
        <p className="mt-8 leading-7 text-muted">Quotation links between this collection and others have not been traced yet.</p>
      )}
    </section>
  );
}

export default async function BookDetailPage({ params }: { params: Promise<{ bookId: string }> }) {
  const { bookId } = await params;
  const book = await getBook(Number(bookId));
  if (!book) notFound();
  const title = formatArabicTitle(book.title_original);
  const englishTitle = COLLECTION_NAMES[book.source_book_id] ?? "Library volume";
  const maturity = corpusMaturity(book.source_book_id, book.corpus_tier);
  const cover = getEditionCover(book.source_book_id);
  const hasStructuredContents = ["11005", "11021"].includes(book.source_book_id);
  const [kitabs, stats] = await Promise.all([
    hasStructuredContents ? getBookKitabs(book.id) : [],
    // The ledger is a supplement: a slow count must not take the book page down.
    book.segmented_hadith_count > 0 ? getBookHadithStats(book.id).catch(() => null) : null,
  ]);
  const firstKitab = kitabs.find((kitab) => kitab.first_chapter_id !== null);
  const chapterReaderHref = firstKitab
    ? `/read/${book.id}/kitab/${encodeURIComponent(firstKitab.kitab_id)}/${firstKitab.first_chapter_id}?v=${firstKitab.volume}`
    : `/read/${book.id}/bab/1`;

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 sm:py-12">
      <nav className="text-sm text-muted" aria-label="Breadcrumb">
        <Link href="/books" className="hover:text-accent">Library</Link>
        <span className="mx-2 text-border-strong">/</span>
        <span>{englishTitle}</span>
      </nav>

      <div className="mt-6 grid gap-8 border-t border-border pt-8 lg:grid-cols-[12rem_minmax(0,1fr)_16rem] lg:gap-10">
        <figure className="mx-auto w-full max-w-44 lg:mx-0">
          <div className="relative aspect-[0.72] overflow-hidden rounded-sm border border-border bg-surface-2">
            {cover ? (
              <Image
                src={cover}
                alt={`${englishTitle} - cover of the catalogued edition`}
                fill
                priority
                sizes="(max-width: 1023px) 11rem, 12rem"
                className="object-contain"
              />
            ) : (
              <div className="flex h-full flex-col items-center justify-center p-4 text-center">
                <span className="font-mono text-[10px] text-muted">SOURCE {book.source_book_id}</span>
                <span className="mt-3 text-xs font-semibold text-foreground">Cover scan unavailable</span>
              </div>
            )}
          </div>
          <figcaption className="mt-2 text-xs leading-5 text-muted">
            {cover ? "Catalogued edition cover" : "Archival placeholder"}
          </figcaption>
        </figure>

        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-3">
            <ContentBadge hasContent={book.has_content} />
            {maturity ? <Link href="/methodology" className="inline-flex min-h-6 items-center rounded-full border border-accent/30 bg-badge-verified px-3 text-xs font-semibold text-accent hover:underline">{maturity.label}</Link> : null}
            <span className="font-mono text-xs text-muted">SOURCE {book.source_book_id}</span>
          </div>
          <h1 className="mt-5 max-w-full break-words font-serif text-3xl font-semibold sm:text-4xl">{englishTitle}</h1>
          <p dir="rtl" lang="ar" className={`${amiri.className} mt-4 max-w-full overflow-hidden break-words text-right text-3xl leading-relaxed text-accent sm:text-4xl`}>
            {title}
          </p>

          {book.authors.length > 0 ? (
            <div className="mt-5 border-y border-border py-3">
              <p className="text-xs font-semibold text-muted">Author</p>
              <p dir="rtl" lang="ar" className={`${amiri.className} mt-1 max-w-full overflow-hidden break-words text-left text-xl text-foreground`}>
                {book.authors.map((author) => formatArabicTitle(author.name_original)).join(" — ")}
              </p>
            </div>
          ) : null}

          <div className="mt-7 flex flex-wrap items-center gap-3">
            {book.has_content && hasStructuredContents ? (
              <>
                <Link href={`/books/${book.id}/contents`} className="rounded-md bg-accent px-5 py-3 font-semibold text-accent-foreground hover:bg-accent-strong">
                  Browse contents
                </Link>
                <Link href={chapterReaderHref} className="rounded-md border border-border bg-surface px-5 py-3 font-medium text-foreground hover:border-accent hover:text-accent">
                  Read by chapter
                </Link>
                <Link href={`/read/${book.id}/1/1`} className="rounded-md border border-border bg-surface px-5 py-3 font-medium text-foreground hover:border-accent hover:text-accent">
                  Printed pages
                </Link>
              </>
            ) : book.has_content && INDEXED_SOURCE_BOOK_IDS.has(book.source_book_id) ? (
              <>
                <Link href={`/read/${book.id}/bab/1`} className="rounded-md bg-accent px-5 py-3 font-semibold text-accent-foreground hover:bg-accent-strong">
                  Read by chapter
                </Link>
                <Link href={`/read/${book.id}/1/1`} className="rounded-md border border-border bg-surface px-5 py-3 font-medium text-foreground hover:border-accent hover:text-accent">
                  Browse printed pages
                </Link>
              </>
            ) : book.has_content ? (
              <Link href={`/read/${book.id}/1/1`} className="rounded-md bg-accent px-5 py-3 font-semibold text-accent-foreground hover:bg-accent-strong">Start reading</Link>
            ) : (
            <p className="border border-border bg-surface px-4 py-3 text-sm leading-7 text-muted">
              Full text has not been digitised here yet. <a href={book.source_url} target="_blank" rel="noopener noreferrer" className="font-semibold text-accent hover:underline">View the original source.</a>
            </p>
          )}
          </div>
          {maturity ? <p className="mt-5 max-w-2xl text-sm leading-7 text-muted">{maturity.summary} <Link href="/methodology" className="font-semibold text-accent hover:underline">Review live corpus counts.</Link></p> : null}
        </div>

        <aside className="border-t border-border pt-5 lg:border-l lg:border-t-0 lg:pl-7 lg:pt-0">
          <h2 className="text-xs font-semibold text-foreground">Bibliographic record</h2>
          <dl className="mt-5 divide-y divide-border text-sm">
            <div className="grid grid-cols-[6rem_1fr] gap-3 py-3">
              <dt className="text-muted">Volumes</dt>
              <dd>{book.volume_count ?? "Not recorded"}</dd>
            </div>
            <div className="grid grid-cols-[6rem_1fr] gap-3 py-3">
              <dt className="text-muted">Language</dt>
              <dd>{book.language ?? "Arabic"}</dd>
            </div>
            {book.category ? (
              <div className="grid grid-cols-[6rem_1fr] gap-3 py-3">
                <dt className="text-muted">Category</dt>
                <dd dir="rtl" lang="ar" className={amiri.className}>{book.category.name_original}</dd>
              </div>
            ) : null}
            <div className="grid grid-cols-[6rem_1fr] gap-3 py-3">
              <dt className="text-muted">Edition</dt>
              <dd>eShia digital source</dd>
            </div>
          </dl>
          <a href={book.source_url} target="_blank" rel="noopener noreferrer" className="mt-5 inline-flex text-sm font-semibold text-accent hover:underline">Open source record ↗</a>
        </aside>
      </div>

      {stats ? <CorpusLedger stats={stats} /> : null}
    </div>
  );
}
