import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { DocumentSegment } from "../../../../api/content/sourcesApi";
import type { AcceptedResult } from "../../../../api/knowledgeData/lensDecoders";
import type { DocumentVersionRef } from "../../../../shared/references/contentReferences";
import { appPaths } from "../../../../shared/routing/appPaths";
import { groupIndividuals } from "../../../knowledgeData/abox/aboxViewModel";
import { regestParts, type RegestPart } from "./regestParts";
import RegestStatementCard from "./RegestStatementCard";

interface DocumentRegestProps {
  readonly document: DocumentVersionRef;
  readonly segments: readonly DocumentSegment[];
  /** What is accepted on this version; not empty. */
  readonly results: readonly AcceptedResult[];
}

/**
 * The regest with what was accepted on it (F94, F64), in DMW's own components: each part of
 * the text that has statements, its name linking to the part, then its statements in reading
 * order, named as the instance-data view names them.
 */
export default function DocumentRegest({ document, segments, results }: DocumentRegestProps) {
  const { t, i18n } = useTranslation();
  const individuals = groupIndividuals(results.flatMap((result) => result.statements), i18n.resolvedLanguage ?? "en");
  return (
    <div className="space-y-5">
      {regestParts(segments, results).map((part) => (
        <section key={part.segmentPath} className="space-y-2" aria-label={partName(part, t)}>
          <h4 className="app-title text-sm font-semibold">
            {part.segmentPath === "" ? partName(part, t) : <Link className="app-link" to={appPaths.sourceDocument(document, part.segmentPath)}>{partName(part, t)}</Link>}
          </h4>
          <ol className="space-y-2">
            {part.statements.map((placed) => <RegestStatementCard key={placed.key} placed={placed} individuals={individuals} />)}
          </ol>
        </section>
      ))}
    </div>
  );
}

/** A part by its type and number, as the corpus's segmentation names it: "Subentry 2", "Head". */
function partName(part: RegestPart, t: (key: string, options?: Record<string, unknown>) => string): string {
  if (part.segmentPath === "") return t("sources.document.regest.wholeDocument");
  const type = part.segmentType.replace(/[_-]+/g, " ");
  const name = type.charAt(0).toUpperCase() + type.slice(1);
  return part.position === null ? name : t("sources.document.regest.numberedPart", { name, number: part.position });
}
