import Image from "next/image";
import Link from "next/link";
import { amiri } from "@/lib/fonts";
import { formatArabicTitle } from "@/lib/arabic";
import type { BookSummary } from "@/lib/api/types";
import { COLLECTION_NAMES, corpusMaturity } from "@/lib/corpus-maturity";

/**
 * Cover images are scans or photographs of the edition represented by the
 * source record. Never add a designed substitute here: an honest archival
 * placeholder is preferable to a plausible but fabricated binding.
 */
const EDITION_COVERS = new Set(["11005", "11021", "10083", "11002", "71860", "11025", "14028", "71743"]);

export function getEditionCover(sourceBookId: string): string | null {
  return EDITION_COVERS.has(sourceBookId) ? `/covers/eshia/${sourceBookId}.jpg` : null;
}

export function BookCard({ book, index = 0 }: { book: BookSummary; index?: number }) {
  const title = formatArabicTitle(book.title_original);
  const cover = getEditionCover(book.source_book_id);
  const maturity = corpusMaturity(book.source_book_id, book.corpus_tier);
  const label = COLLECTION_NAMES[book.source_book_id] ?? title;
  const volumes = book.volume_count
    ? `${book.volume_count} ${book.volume_count === 1 ? "volume" : "volumes"}`
    : null;

  return (
    <Link
      href={`/books/${book.id}`}
      aria-label={`Open ${label}`}
      className="library-book group/book"
    >
      <span className="library-book__object">
        <span aria-hidden className="library-book__shadow" />
        <span aria-hidden className="library-book__page-block">
          <span className="library-book__page-lines" />
        </span>

        <span className={`library-book__cover ${cover ? "" : "library-book__cover--unavailable"}`}>
          {cover ? (
            <Image
              src={cover}
              alt={`${label} — cover of the catalogued edition`}
              fill
              priority={index < 4}
              sizes="(max-width: 639px) 78vw, (max-width: 1023px) 38vw, 18rem"
              className="library-book__cover-image"
            />
          ) : (
            <span className="library-book__unavailable">
              <span className="library-book__source-id">Source {book.source_book_id}</span>
              <span dir="rtl" lang="ar" className={`${amiri.className} library-book__unavailable-title`}>
                {title}
              </span>
              <span className="library-book__unavailable-note">Cover scan unavailable</span>
            </span>
          )}
          <span aria-hidden className="library-book__cover-sheen" />
        </span>

        <span aria-hidden className="library-book__edge" />
        <span aria-hidden className="library-book__open-cue">
          Open
          <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.5">
            <path d="M4 10h12M12 6l4 4-4 4" />
          </svg>
        </span>
      </span>

      <span className="library-book__caption">
        <span className="min-w-0">
          <span className="library-book__label">{label}</span>
          <span className="library-book__provenance">
            {cover ? "Edition cover" : "Cover not supplied"}
            {volumes ? <><span aria-hidden> · </span>{volumes}</> : null}
          </span>
          {book.segmented_hadith_count > 0 ? (
            <span className="block whitespace-normal tabular-nums">
              {book.segmented_hadith_count.toLocaleString("en")} reports
              <span aria-hidden> · </span>
              {book.chained_hadith_count > 0
                ? `${book.chained_hadith_count.toLocaleString("en")} with chains`
                : "chains not parsed"}
            </span>
          ) : null}
          {maturity ? <span className="mt-1 block whitespace-normal text-xs font-semibold text-[color:var(--stage-accent)]">{maturity.label}</span> : null}
        </span>
        <span className="library-book__open-label" aria-hidden>
          Open
          <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.5">
            <path d="M4 10h12M12 6l4 4-4 4" />
          </svg>
        </span>
      </span>
    </Link>
  );
}
