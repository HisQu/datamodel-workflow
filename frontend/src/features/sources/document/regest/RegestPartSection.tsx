import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { Individual } from "../../../knowledgeData/abox/aboxViewModel";
import { useProjects } from "../../../../projects/projectContext";
import { formatDocumentVersionRef, formatSegmentRef, type DocumentVersionRef } from "../../../../shared/references/contentReferences";
import { appPaths } from "../../../../shared/routing/appPaths";
import type { RegestPart } from "./regestParts";
import RegestStatementCard from "./RegestStatementCard";
import { SelectionToChat } from "../../../chatReferences";

interface RegestPartSectionProps {
  readonly document: DocumentVersionRef;
  readonly part: RegestPart;
  readonly individuals: readonly Individual[];
}

/**
 * One part of the regest (a head, a regest) with its statements: the one element a selection
 * of the regest's text is made in, named by its segment reference (`data-segment`, F96).
 */
export default function RegestPartSection({ document, part, individuals }: RegestPartSectionProps) {
  const { t } = useTranslation();
  const name = partName(part, t);
  const segment = part.segmentPath === "" ? null : formatSegmentRef(document, part.segmentPath);
  const { selectedProjectId } = useProjects();
  const section = (
    <section className="space-y-2" aria-label={name} data-segment={segment ?? undefined}>
      <h4 className="app-title text-sm font-semibold">
        {part.segmentPath === "" ? name : <Link className="app-link" to={appPaths.sourceDocument(document, part.segmentPath)}>{name}</Link>}
      </h4>
      <ol className="space-y-2">
        {part.statements.map((placed) => <RegestStatementCard key={placed.key} placed={placed} individuals={individuals} />)}
      </ol>
    </section>
  );
  // Selecting its text asks the agent about this part, by its segment reference (F96).
  return selectedProjectId === null ? (
    section
  ) : (
    <SelectionToChat projectId={selectedProjectId} subject={{ reference: segment ?? formatDocumentVersionRef(document), name }}>
      {section}
    </SelectionToChat>
  );
}

/** A part by its type and number, as the corpus's segmentation names it: "Subentry 2", "Head". */
function partName(part: RegestPart, t: (key: string, options?: Record<string, unknown>) => string): string {
  if (part.segmentPath === "") return t("sources.document.regest.wholeDocument");
  const type = part.segmentType.replace(/[_-]+/g, " ");
  const name = type.charAt(0).toUpperCase() + type.slice(1);
  return part.position === null ? name : t("sources.document.regest.numberedPart", { name, number: part.position });
}
