import { SEGMENTED_COLLECTIONS } from "@/lib/corpus";

export type CorpusMaturity = {
  label: string;
  tone: "audited" | "review" | "preview" | "reference";
  summary: string;
};

const SEGMENTED = "Its reports are separated by machine from the printed pages and can be read and cited one by one.";

/** An early work with its own chains, which can testify to a report. */
function chainedWork(about = ""): CorpusMaturity {
  return {
    label: "Hadith index · chains linked",
    tone: "review",
    summary: `${about} ${SEGMENTED} Printed chains are parsed and linked to narrators, without a full hand check yet.`.trim(),
  };
}

/** A later gathering of reports, useful for tracing them but not a new witness. */
function compendium(about: string): CorpusMaturity {
  return {
    label: "Later compendium · hadith index",
    tone: "preview",
    summary: `${about} ${SEGMENTED} It quotes earlier books, so its entries are never counted as separate witnesses.`,
  };
}

const COLLECTION: CorpusMaturity = {
  label: "Hadith index",
  tone: "preview",
  summary: `${SEGMENTED} It is not counted among the primary chained witnesses.`,
};

const CORPUS_MATURITY: Record<string, CorpusMaturity> = {
  "11005": {
    label: "Al-Kafi research beta",
    tone: "audited",
    summary: "Hadith boundaries reconciled; parsed chains currently have no outstanding review flags.",
  },
  "11021": {
    label: "Graph-ready · reader beta",
    tone: "review",
    summary: "Arabic hadiths, English coverage, topics, and resolved chains are published; grading coverage and one English boundary case remain.",
  },
  "10083": {
    label: "Graph-ready · reader coverage limited",
    tone: "review",
    summary: "Literal chains are published to the graph, with source-linked Mashyakha proposals kept as separate evidence; translations, gradings, topics, and full section structure remain limited.",
  },
  "11002": {
    label: "Graph-ready · reader coverage limited",
    tone: "review",
    summary: "Literal chains are published to the graph, with source-linked Mashyakha proposals kept as separate evidence; translations, gradings, topics, and full section structure remain limited.",
  },
  "71860": {
    label: "Research preview",
    tone: "preview",
    summary: "Large parsed corpus with substantial chain review still outstanding.",
  },
  "11025": compendium("Al-Hurr al-'Amili's arrangement of legal reports by topic."),
  "11015": compendium("Al-Nuri's supplement to Wasa'il al-Shi'a."),
  "10565": compendium("The legal reports gathered under al-Burujirdi's direction."),
  "71660": compendium("Al-Fayd al-Kashani's joining of the Four Books, with his comments."),
  "71664": compendium("Al-Bahrani's tafsir through transmitted reports."),
  "12024": compendium("Al-Huwayzi's tafsir through transmitted reports."),
  "71405": compendium("Al-Hurr al-'Amili's reports on the proofs of the Imams."),
  "27045": chainedWork("Al-Saduq on the occultation of the Twelfth Imam."),
  "15220": chainedWork("Al-Nu'mani's early work on the occultation."),
  "15084": chainedWork("Al-Tusi's defence of the occultation."),
  "14032": chainedWork("Al-Saduq's reports about and from Imam al-Rida."),
  "10107": chainedWork("Al-Saduq on the reasons given for beliefs and rulings."),
  "15339": chainedWork("Al-Saduq's reports arranged by number."),
  "15033": chainedWork("Al-Saduq's dictated sessions."),
  "15035": chainedWork("Al-Mufid's dictated sessions."),
  "27725": chainedWork("Al-Tusi's dictated sessions."),
  "15046": chainedWork("Al-Saduq on divine unity."),
  "15257": chainedWork("Al-Saduq on the meanings of difficult reports."),
  "15136": chainedWork("Al-Saffar on the knowledge and standing of the Imams."),
  "15101": chainedWork("Al-Barqi's early collection on conduct and law."),
  "27041": chainedWork("Al-Himyari's reports through short chains."),
  "86827": chainedWork("Ibn Qulawayh on visitation of the holy shrines."),
  "14036": {
    label: "Rijal reference",
    tone: "reference",
    summary: "Reference pages and narrator evidence support identity research; not a hadith collection.",
  },
};

export const COLLECTION_NAMES: Record<string, string> = {
  ...SEGMENTED_COLLECTIONS,
  "10241": "Rijal al-Kashshi",
  "12146": "Rijal al-Tusi",
  "12147": "Rijal al-Allama al-Hilli",
  "13341": "Rijal Ibn Dawud",
  "14010": "Al-Fihrist",
  "14028": "Rijal al-Najashi",
  "14036": "Mu'jam Rijal al-Hadith",
  "27182": "Kulliyat fi Ilm al-Rijal",
  "71743": "Ayat al-Ahkam",
  "86758": "Rijal al-Barqi",
};

/** `tier` is the book's `corpus_tier`; it describes collections with no note of their own. */
export function corpusMaturity(sourceBookId: string, tier?: string | null): CorpusMaturity | null {
  const described = CORPUS_MATURITY[sourceBookId];
  if (described) return described;
  if (tier === "1B" || tier === "1C") return chainedWork();
  return tier ? COLLECTION : null;
}
