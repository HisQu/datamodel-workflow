import { useTranslation } from "react-i18next";
import type { DocumentSegment } from "../../../../api/content/sourcesApi";
import type { AcceptedResult } from "../../../../api/knowledgeData/lensDecoders";
import type { DocumentVersionRef } from "../../../../shared/references/contentReferences";
import { groupIndividuals } from "../../../knowledgeData/abox/aboxViewModel";
import { regestParts } from "./regestParts";
import RegestPartSection from "./RegestPartSection";

interface DocumentRegestProps {
  readonly document: DocumentVersionRef;
  readonly segments: readonly DocumentSegment[];
  /** What is accepted on this version; not empty. */
  readonly results: readonly AcceptedResult[];
}

/**
 * The regest with what was accepted on it (F94, F64), in DMW's own components: each part of
 * the text that has statements, in text order, named as the instance-data view names them.
 */
export default function DocumentRegest({ document, segments, results }: DocumentRegestProps) {
  const { i18n } = useTranslation();
  const individuals = groupIndividuals(results.flatMap((result) => result.statements), i18n.resolvedLanguage ?? "en");
  return (
    <div className="space-y-5">
      {regestParts(segments, results).map((part) => <RegestPartSection key={part.segmentPath} document={document} part={part} individuals={individuals} />)}
    </div>
  );
}
