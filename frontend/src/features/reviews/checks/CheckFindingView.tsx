import { useTranslation } from "react-i18next";
import type { CheckFinding, FindingSeverity } from "../../../api/content/reviewDecoders";
import Chip from "../../../ui/feedback/Chip";
import { SEVERITY_TONE } from "./checkRollup";
import { Term } from "../page/TripleList";
import ItemReferenceName from "../../items/ItemReferenceName";
import { findingFocus, findingText, itemVersionReference } from "./checkFindings";

const NO_LABELS: Readonly<Record<string, string>> = {};

/**
 * One finding renderer for check results and merge blocks; old results hold only messages. A check result's finding
 * names its `severity` (#236); a merge block lists violations only, so it names none.
 */
export default function CheckFindingView({ finding, severity = null, labels = NO_LABELS, technical = false }: {
  finding: Pick<CheckFinding, "message"> & Partial<Pick<CheckFinding, "focus">>;
  severity?: FindingSeverity | null;
  labels?: Readonly<Record<string, string>>;
  technical?: boolean;
}) {
  const { t } = useTranslation();
  const focus = findingFocus(finding.focus ?? null, labels);
  // An item version no label names is named by the item name cache, not by its hash (IM-RULES).
  const unnamed = focus?.kind === "term" && focus.label === null ? itemVersionReference(finding.focus ?? null) : null;
  const shown = focus === null ? t("reviews.mergeBlocks.noFocus") : unnamed !== null ? <ItemReferenceName reference={unnamed} showVersion={false} /> : <Term term={focus} />;
  return (
    <>
      {severity !== null ? <Chip tone={SEVERITY_TONE[severity]} size="compact" className="mr-1">{t(`reviews.checks.severity.${severity}`)}</Chip> : null}
      {finding.focus !== undefined ? <>{shown}{": "}</> : null}
      <span title={finding.message}>{findingText(finding.message)}</span>
      {technical && finding.focus != null ? <span className="block"><code className="break-all font-mono text-xs">{finding.focus}</code></span> : null}
    </>
  );
}
