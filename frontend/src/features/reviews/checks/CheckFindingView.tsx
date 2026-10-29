import { useTranslation } from "react-i18next";
import type { CheckFinding } from "../../../api/content/reviewDecoders";
import { Term } from "../page/TripleList";
import { findingFocus } from "./checkFindings";

const NO_LABELS: Readonly<Record<string, string>> = {};

/** One finding renderer for check results and merge blocks; old results hold only messages. */
export default function CheckFindingView({ finding, labels = NO_LABELS, technical = false }: {
  finding: Pick<CheckFinding, "message"> & Partial<Pick<CheckFinding, "focus">>;
  labels?: Readonly<Record<string, string>>;
  technical?: boolean;
}) {
  const { t } = useTranslation();
  const focus = findingFocus(finding.focus ?? null, labels);
  return (
    <>
      {finding.focus !== undefined ? <>{focus === null ? t("reviews.mergeBlocks.noFocus") : <Term term={focus} />}{": "}</> : null}
      {finding.message}
      {technical && finding.focus != null ? <span className="block"><code className="break-all font-mono text-xs">{finding.focus}</code></span> : null}
    </>
  );
}
