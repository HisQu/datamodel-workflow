import { useContext, useMemo } from "react";
import { useTranslation } from "react-i18next";
import { CorpusSelectionContext } from "../corpus/corpusSelectionContext";
import { segmentDisplayName, segmentLabelIn } from "./documentNames";

/**
 * Names segment paths with the corpus's own names for its kinds of segment in the reader's language
 * (`segment_labels`; Johannes, 26 Nov: "head in german kopf and subentry being regest"): `corpusId`'s first,
 * else the first of the project's corpora that names the kind; without either, the kind's own name.
 */
export function useSegmentNamer(corpusId?: string | null): (segmentPath: string) => string {
  const { i18n } = useTranslation();
  const selection = useContext(CorpusSelectionContext);
  const corpora = selection?.corpora?.status === "loaded" ? selection.corpora.value : null;
  const language = i18n.language;
  return useMemo(() => {
    const ordered = [...(corpora ?? [])].sort((a, b) => Number(b.corpusId === corpusId) - Number(a.corpusId === corpusId));
    const labelOf = (segmentType: string) => ordered.map((corpus) => segmentLabelIn(corpus.segmentLabels[segmentType], language)).find((label) => label !== undefined);
    return (segmentPath: string) => segmentDisplayName(segmentPath, labelOf);
  }, [corpora, corpusId, language]);
}
