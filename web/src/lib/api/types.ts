// Hand-maintained mirror of eshia-research's Pydantic response schemas
// (eshia-research/src/eshia_research/schemas.py). Keep in sync by hand —
// the schema is small and stable enough that generation isn't worth it yet.

export interface CategoryRead {
  id: number;
  source_id: string | null;
  name_original: string;
  name_en: string | null;
  parent_id: number | null;
  source_url: string;
}

export interface AuthorRead {
  id: number;
  name_original: string;
  name_normalised: string;
  source_url: string | null;
}

export interface BookSummary {
  id: number;
  source_book_id: string;
  title_original: string;
  title_normalised: string;
  authors: AuthorRead[];
  source_url: string;
  volume_count: number | null;
  has_content: boolean;
  segmented_hadith_count: number;
  chained_hadith_count: number;
  incoming_quote_count: number;
  outgoing_quote_count: number;
  /** four_books | 1B | 1C | collection; null where hadiths are not segmented. */
  corpus_tier: string | null;
}

export interface BookRead extends BookSummary {
  resolved_node_count: number;
  total_human_node_count: number;
  category: CategoryRead | null;
  language: string | null;
  created_at: string;
  updated_at: string;
}

export interface PageRead {
  id: number;
  book_id: number;
  volume_number: number | null;
  page_number: number;
  text_raw: string | null;
  text_normalised: string | null;
  source_url: string;
  checksum: string;
  scraped_at: string;
  text_blocks: PageTextBlock[] | null;
}

export interface PageIndexEntry {
  id: number;
  book_id: number;
  volume_number: number | null;
  page_number: number;
  source_url: string;
}

export interface PageTextBlock {
  kind: "heading" | "paragraph" | "footnote" | "divider";
  text: string | null;
}

export interface HadithFootnote {
  marker: string;
  text: string;
  volume: number | null;
  page: number | null;
}

export interface HadithTranslationRead {
  language: string;
  translation_version: string;
  rendered_isnad_en: string | null;
  matn_translation: string;
  full_translation: string | null;
  status: "human_reviewed" | "published";
  risk_level: "green";
  risk_flags: Record<string, unknown>[] | null;
  provider: string | null;
  model: string | null;
  provenance_json: Record<string, unknown> | null;
}

export interface HadithStructure {
  // Required to address a kitab unambiguously — ids restart per printed volume.
  volume: number | null;
  kitab_id: string;
  kitab_name_en: string;
  chapter_id: number;
  chapter_name_en: string;
  number_in_chapter: number | null;
  mapping_status: string;
  thaqalayn_url: string | null;
}

export interface HadithGrading {
  grader_key: string;
  author_name_en: string;
  grade_ar: string;
  grade_en: string | null;
  reference_en: string | null;
}

export interface HadithTopic {
  slug: string;
  hashtag: string;
  name_en: string;
  name_ar: string | null;
  kind: "kitab" | "chapter" | string;
  relevance: number;
  confidence: number;
  assignment_method: string;
}

export interface HadithCommentarySummaryRead {
  source_key: string;
  title_ar: string;
  author_ar: string;
  title_en: string;
  author_en: string;
  /** Short Arabic label for the disclosure row (the full title is too long). */
  label_ar: string;
  /** "text" = the sharh reprints this report; "position" = placed by its
   * number inside an independently pinned chapter. Shown to the reader. */
  evidence: "text" | "position";
  volume_start: number;
  volume_end: number;
  page_start: number;
  page_end: number;
  source_url: string;
}

export interface HadithCommentaryRead extends HadithCommentarySummaryRead {
  source_label: string | null;
  commentary_raw: string;
}

export interface TopicSummary {
  id: number;
  slug: string;
  hashtag: string;
  name_en: string;
  name_ar: string | null;
  kind: "kitab" | "chapter" | string;
  hadith_count: number;
}

export interface TopicHadithItem {
  public_id: string;
  book_id: number;
  printed_number: string | null;
  volume_start: number | null;
  page_start: number;
  page_end: number;
  matn_excerpt_ar: string;
  translation_excerpt_en: string | null;
  topics: HadithTopic[];
}

export interface TopicHadithPage {
  topic: TopicSummary;
  parent: TopicSummary | null;
  related_topics: TopicSummary[];
  total: number;
  skip: number;
  limit: number;
  items: TopicHadithItem[];
}

export interface KitabSummary {
  kitab_id: string;
  name_en: string;
  volume: number;
  chapter_count: number;
  hadith_count: number;
  first_chapter_id: number;
}

export interface ThaqalaynChapterSummary {
  chapter_id: number;
  name_en: string;
  hadith_count: number;
  number_min: number | null;
  number_max: number | null;
}

export interface TranslationPublicationEvidence {
  status: string;
  risk_level: string;
  risk_flags: Record<string, unknown>[] | null;
  provider: string | null;
  model: string | null;
  provenance_json: Record<string, unknown> | null;
}

export interface LineagePeer {
  public_id: string;
  book_id: number;
  source_book_id: string;
  book_title_ar: string;
  volume_start: number | null;
  page_start: number;
  page_end: number;
  printed_number: string | null;
  kind: "quotes_source" | "quoted_by" | "parallel_primary" | "internal_repeat";
  /** 0 to 1000. */
  score: number;
  containment: number;
  match_method: string;
  cited_siglum: string | null;
  matn_excerpt_ar: string | null;
}

export interface HadithLineageSummary {
  quoted_from_count: number;
  quoted_in_count: number;
  parallel_primary_count: number;
  internal_repeat_count: number;
  quoted_from_top: LineagePeer[];
  quoted_in_top: LineagePeer[];
  parallels_top: LineagePeer[];
  unresolved_cited_sources: string[];
}

export interface HadithLineageRead {
  public_id: string;
  is_derivative_compendium: boolean;
  declared_sources: string[];
  quoted_from: LineagePeer[];
  quoted_in: LineagePeer[];
  parallel_primary: LineagePeer[];
  internal_repeats: LineagePeer[];
  quoted_from_total: number;
  quoted_in_total: number;
  parallel_primary_total: number;
  internal_repeats_total: number;
}

export interface BookLineagePeerBookCount {
  book_id: number;
  source_book_id: string;
  title_original: string;
  link_count: number;
}

export interface BookHadithStatsRead {
  book_id: number;
  source_book_id: string;
  title_original: string;
  corpus_tier: string;
  is_derivative_compendium: boolean;
  segmented_hadith_count: number;
  chained_hadith_count: number;
  context_attributed_count: number;
  no_printed_chain_count: number;
  total_chains_count: number;
  total_human_nodes: number;
  resolved_human_nodes: number;
  ambiguous_human_nodes: number;
  unresolved_human_nodes: number;
  quoted_from_total: number;
  quoted_in_total: number;
  parallel_primary_total: number;
  internal_repeat_total: number;
  top_quoted_sources: BookLineagePeerBookCount[];
  top_quoting_collections: BookLineagePeerBookCount[];
  top_parallel_collections: BookLineagePeerBookCount[];
}

export interface HadithRead {
  id: number;
  public_id: string;
  book_id: number;
  page_start_id: number | null;
  page_end_id: number | null;
  sequence_in_book: number;
  sequence_in_page: number;
  printed_number: string | null;
  volume_start: number | null;
  volume_end: number | null;
  page_start: number;
  page_end: number;
  section_title: string | null;
  full_text_raw: string;
  isnad_raw: string | null;
  matn_raw: string;
  /** `matn_raw` without the edition's numbered footnote marks. */
  matn_clean: string | null;
  footnotes: HadithFootnote[] | null;
  source_url: string;
  extraction_method: string;
  extraction_confidence: number;
  review_status: string;
  translation: HadithTranslationRead | null;
  structure: HadithStructure | null;
  gradings: HadithGrading[] | null;
  topics: HadithTopic[];
  commentaries: HadithCommentarySummaryRead[];
  /** The books the entry names as its source: a source_book_id where we hold it, else the printed name. */
  declared_sources: string[];
  is_derivative_compendium: boolean;
  lineage_summary: HadithLineageSummary | null;
}

export interface NarratorSummaryRead {
  id: number;
  profile_id: string | null;
  canonical_name_ar: string;
  canonical_name_en: string | null;
  kunya: string | null;
  laqab: string | null;
  nisba: string | null;
  father_name: string | null;
  death_year_note: string | null;
  generation_layer: number | null;
  school_or_sect: string | null;
  summary_status: string | null;
}

export interface ChainNodeCandidateRead {
  rank: number;
  score: number;
  match_type: string;
  evidence_summary: string | null;
  narrator: NarratorSummaryRead;
}

export interface PersonRef {
  id: number;
  profile_id: string | null;
  canonical_name_ar: string;
  kind: string;
  narrator_id: number | null;
  generation: number | null;
  generation_method: string | null;
}

export interface MentionCandidateRead {
  rank: number;
  status: string;
  method: string | null;
  person: PersonRef | null;
  evidence_summary: string | null;
}

export interface NodePersonResolution {
  status: string;
  resolved_person: PersonRef | null;
  primary_dalil: string | null;
  candidates: MentionCandidateRead[];
}

export interface PersonResolutionStatusCount {
  status: string;
  total: number;
}

export interface PersonResolutionNodeTypeCount {
  node_type: string;
  status: string;
  total: number;
}

export interface PersonResolutionMethodCount {
  method: string | null;
  status: string;
  total: number;
}

export interface PersonResolutionAuditSummary {
  source_book_id: string;
  total_nodes: number;
  with_rank1_resolution: number;
  without_rank1_resolution: number;
  open_nodes: number;
  status_counts: PersonResolutionStatusCount[];
  node_type_counts: PersonResolutionNodeTypeCount[];
  method_counts: PersonResolutionMethodCount[];
}

export interface PersonResolutionDecisionCount {
  key: string;
  total: number;
}

export interface PersonResolutionDecisionSummary {
  source_book_id: string;
  reviewer: string;
  total_decisions: number;
  decision_counts: PersonResolutionDecisionCount[];
  confidence_counts: PersonResolutionDecisionCount[];
}

export interface PersonResolutionAuditCandidate {
  rank: number;
  status: string;
  method: string | null;
  person: PersonRef | null;
  evidence_summary: string | null;
  score: number | null;
  winner_score: number | null;
  margin_to_winner: number | null;
}

export interface PersonResolutionAdminDecision {
  decision_type: string;
  confidence_tier: string;
  reviewer: string;
  selected_person: PersonRef | null;
  summary: string | null;
  external_verdict: string | null;
  external_case_id: string | null;
  source_reference: string | null;
}

export interface PersonResolutionEffectiveResult {
  source: string;
  status: string;
  label: string;
  person: PersonRef | null;
  reason: string | null;
}

export interface PersonResolutionAuditItem {
  hadith_id: number;
  public_id: string;
  sequence_in_book: number;
  section_title: string | null;
  volume_start: number | null;
  page_start: number;
  page_end: number;
  chain_id: number;
  chain_number: number;
  node_id: number;
  position: number;
  raw_token: string;
  token_normalised: string;
  node_type: string;
  relation_kind: string | null;
  status: string;
  method: string | null;
  resolved_person: PersonRef | null;
  admin_decision: PersonResolutionAdminDecision | null;
  effective_resolution: PersonResolutionEffectiveResult | null;
  primary_dalil: string | null;
  candidates: PersonResolutionAuditCandidate[];
  candidate_count: number;
  top_score: number | null;
  top_margin: number | null;
  risk_flags: string[];
  isnad_excerpt: string | null;
  matn_excerpt: string;
}

export interface PersonResolutionAuditPage {
  source_book_id: string;
  status: string;
  node_type: string | null;
  risk: string | null;
  q: string | null;
  total: number;
  skip: number;
  limit: number;
  items: PersonResolutionAuditItem[];
}

export interface ChainNodeRead {
  id: number;
  position: number;
  raw_token: string;
  token_normalised: string;
  transmission_phrase: string | null;
  node_type: string;
  relation_kind: string | null;
  narrator: NarratorSummaryRead | null;
  confidence: number | null;
  resolution_method: string | null;
  resolution_reason: string | null;
  review_status: string;
  candidates: ChainNodeCandidateRead[];
  person_resolution: NodePersonResolution | null;
}

/** Something the surrounding text establishes about a chain; never a printed link. */
export interface ContextAssertionRead {
  assertion_kind: string;
  evidence_field: string;
  evidence_raw: string | null;
  node_position: number | null;
  antecedent_uid: string | null;
  antecedent_chain_number: number | null;
  person: PersonRef | null;
  candidates: PersonRef[];
  inherited_persons: PersonRef[];
  resolved_source_book_ids: string[];
  rule_id: string;
  confidence: number;
  status: string;
}

export interface ChainRead {
  id: number;
  chain_number: number;
  raw_isnad: string;
  parser_version: string;
  node_count: number;
  flags: string | null;
  review_status: string;
  nodes: ChainNodeRead[];
  context_assertions: ContextAssertionRead[];
}

export interface HadithChainsRead {
  hadith_id: number;
  public_id: string;
  chains: ChainRead[];
  report_context_assertions: ContextAssertionRead[];
  declared_sources: string[];
  is_derivative_compendium: boolean;
}

export interface NarratorAliasRead {
  id: number;
  alias_raw: string;
  alias_type: string;
  source_note: string | null;
  confidence: number;
}

export interface RijalEntryRead {
  id: number;
  source_title: string;
  content_status: "metadata_only" | "full_text";
  entry_kind: string;
  entry_number: number | null;
  title_raw: string;
  volume_start: number | null;
  page_start: number | null;
  volume_end: number | null;
  page_end: number | null;
  text_raw: string;
  source_url: string | null;
  review_status: string;
}

export interface RijalStatementRead {
  id: number;
  source_name: string;
  statement_type: string;
  quote_raw: string;
  evidence_text_raw: string | null;
  confidence: number;
}

export interface RijalOccurrenceRead {
  id: number;
  direction: string;
  related_name_raw: string;
  source_ref_raw: string | null;
  evidence_text_raw: string;
  confidence: number;
}

export interface NarratorBookAppearanceCountRead {
  book_id: number;
  source_book_id: string;
  title_original: string;
  total: number;
}

export interface NarratorHadithAppearanceRead {
  hadith_id: number;
  public_id: string;
  book_id: number;
  source_book_id: string;
  book_title: string;
  section_title: string | null;
  sequence_in_book: number;
  printed_number: string | null;
  volume_start: number | null;
  page_start: number;
  page_end: number;
  chain_id: number;
  chain_number: number;
  node_id: number;
  node_position: number;
  raw_token: string;
  confidence: number | null;
  resolution_method: string | null;
  matn_excerpt: string;
}

export interface NarratorHadithAppearancePage {
  narrator_id: number;
  total: number;
  skip: number;
  limit: number;
  source_book_id: string | null;
  appearances: NarratorHadithAppearanceRead[];
}

export interface NarratorTransmissionBookCountRead {
  book_id: number;
  source_book_id: string;
  title_original: string;
  total: number;
}

export interface NarratorTransmissionSampleRead {
  hadith_id: number;
  public_id: string;
  book_id: number;
  source_book_id: string;
  book_title: string;
  section_title: string | null;
  sequence_in_book: number;
  printed_number: string | null;
  volume_start: number | null;
  page_start: number;
  page_end: number;
  chain_id: number;
  chain_number: number;
  node_id: number;
  node_position: number;
  related_node_id: number;
  related_node_position: number;
  raw_token: string;
  related_raw_token: string;
  confidence: number | null;
  related_confidence: number | null;
  matn_excerpt: string;
}

export interface NarratorTransmissionEdgeRead {
  related_narrator: NarratorSummaryRead;
  total: number;
  book_counts: NarratorTransmissionBookCountRead[];
  samples: NarratorTransmissionSampleRead[];
}

export interface NarratorTransmissionEdgesRead {
  narrator_id: number;
  source_book_id: string | null;
  teachers: NarratorTransmissionEdgeRead[];
  students: NarratorTransmissionEdgeRead[];
}

export interface NarratorDetailRead extends NarratorSummaryRead {
  person_id: number | null;
  person_kind: string | null;
  person_origin: string | null;
  primary_appearances_total: number;
  secondary_appearances_total: number;
  aliases: NarratorAliasRead[];
  rijal_entries: RijalEntryRead[];
  statements: RijalStatementRead[];
  occurrences: RijalOccurrenceRead[];
  occurrences_total: number;
  appearance_counts: NarratorBookAppearanceCountRead[];
  appearances: NarratorHadithAppearanceRead[];
  appearances_total: number;
}

export interface HadithSplitReviewRead {
  id: number;
  hadith_id: number;
  approved_isnad_raw: string | null;
  approved_matn_raw: string | null;
  review_status: "approved" | "needs_review" | "rejected" | "unreviewed";
  reviewer: string | null;
  notes: string | null;
  split_version: string;
  created_at: string;
  updated_at: string;
}

export interface HadithSplitReviewItem {
  hadith: HadithRead;
  review: HadithSplitReviewRead | null;
  active_isnad_raw: string | null;
  active_matn_raw: string;
  suspicion_flags: string[];
}

export interface HadithSplitReviewSave {
  approved_isnad_raw: string | null;
  approved_matn_raw: string;
  review_status: "approved" | "needs_review" | "rejected";
  reviewer: string | null;
  notes: string | null;
}

export interface HadithSplitReviewStats {
  source_book_id: string;
  total_hadiths: number;
  reviewed: number;
  approved: number;
  needs_review: number;
  rejected: number;
  unreviewed: number;
  suspicious_unreviewed: number;
}

export interface HadithSplitFlagCount {
  flag: string;
  total: number;
  unreviewed: number;
  approved: number;
  needs_review: number;
  rejected: number;
  examples: string[];
}

export interface HadithSplitAudit {
  source_book_id: string;
  total_hadiths: number;
  flagged_hadiths: number;
  flags: HadithSplitFlagCount[];
}

export interface ChapterSummary {
  index: number;
  title: string | null;
  volume: number | null;
  page_start: number;
  hadith_count: number;
  start_sequence: number;
  end_sequence: number;
}

export interface SearchResult {
  page: PageRead;
  book: BookSummary;
  snippet: string;
  match_type: "arabic" | "english" | "book" | "topic";
  hadith_public_id: string | null;
  hadith_printed_number: string | null;
  translation_evidence: TranslationPublicationEvidence | null;
  matched_topic: HadithTopic | null;
}

export interface SearchResponse {
  query: string;
  count: number;
  results: SearchResult[];
}

export interface LibraryStats {
  books_readable: number;
  books_catalogued: number;
  pages_digitized: number;
  authors: number;
}

export interface CorpusBookStatus {
  book_id: number;
  source_book_id: string;
  title_original: string;
  pages_digitized: number;
  visible_hadiths: number;
  parsed_chains: number;
  chains_needing_review: number;
  public_english_translations: number;
  approved_split_reviews: number;
}

export interface CorpusStatusResponse {
  books: CorpusBookStatus[];
}

export type ReliabilityVerdict =
  | "authenticated"
  | "weakened"
  | "imam_companion"
  | "praised"
  | "unknown";

export type NodeRole = "prophet" | "imam" | "compiler" | "narrator";

export interface TransmissionGraphNode {
  id: number;
  label: string;
  kind: "imam" | "narrator";
  // Finer-grained identity for display (al-Kulayni is a compiler, not just a narrator).
  role: NodeRole;
  generation: number | null;
  // True only when the generation rests on a real anchor. A propagated-only
  // value is an inference and is often wrong — never present it as established.
  generation_anchored: boolean;
  narrator_id: number | null;
  hadith_count: number;
  merged_person_ids: number[];
  // Optional while an older API process is being replaced during deploy.
  merged_labels?: string[];
  // Per-book footprint: {source_book_id: distinct charted hadiths}.
  books: Record<string, number>;
  // al-Khoei reliability verdict (Phase 2); null until the layer fills it.
  reliability: ReliabilityVerdict | null;
  // True when this narrator only appears via ambiguous best-guess resolutions.
  uncertain: boolean;
}

export interface NarratorDirectoryEntry {
  narrator_id: number;
  person_id: number | null;
  canonical_name_ar: string;
  kunya: string | null;
  laqab: string | null;
  nisba: string | null;
  generation: number | null;
  reliability: ReliabilityVerdict | null;
  charted_hadith_count: number;
}

export interface NarratorDirectoryPage {
  query: string | null;
  total: number;
  limit: number;
  offset: number;
  entries: NarratorDirectoryEntry[];
}

export type EdgeQualityVerdict =
  | "corroborated"
  | "contradicted"
  | "under_documented"
  | "no_mujam";

export interface TransmissionGraphEdge {
  source: number;
  target: number;
  count: number;
  quality?: EdgeQualityVerdict | null;
  gen_violation?: boolean | null;
  uncertain?: boolean;
}

export interface TransmissionGraphRead {
  source_book_id: string;
  book_ids: string[];
  min_count: number;
  max_nodes: number;
  total_nodes_unfiltered: number;
  total_edges_unfiltered: number;
  decisions_applied: number;
  computed_at: string | null;
  quality: boolean;
  include_uncertain: boolean;
  nodes: TransmissionGraphNode[];
  edges: TransmissionGraphEdge[];
}

export interface TransmissionEdgeEvidenceItem {
  public_id: string;
  sequence_in_book: number;
  volume_start: number | null;
  page_start: number | null;
  isnad_excerpt: string | null;
}

export interface TransmissionEdgeEvidenceRead {
  source_person_id: number;
  target_person_id: number;
  source_book_id: string;
  total: number;
  items: TransmissionEdgeEvidenceItem[];
}

export interface TransmissionPathNode {
  id: number;
  label: string;
  kind: "imam" | "narrator";
  generation: number | null;
  narrator_id: number | null;
}

export interface TransmissionPathHop {
  source: number;
  target: number;
  count: number;
}

export interface TransmissionPath {
  nodes: TransmissionPathNode[];
  hops: TransmissionPathHop[];
  length: number;
  min_count: number;
}

export interface TransmissionPathsRead {
  from_person_id: number;
  to_person_id: number;
  book_ids: string[];
  found: boolean;
  reversed: boolean;
  paths: TransmissionPath[];
}
