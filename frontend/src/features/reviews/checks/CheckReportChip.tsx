import { useTranslation } from "react-i18next";
import type { CheckReport } from "../../../api/content/reviewDecoders";
import Chip from "../../../ui/feedback/Chip";
import { isProcessGraphNotChecked, rollupText, severityCounts, statusTone } from "./checkRollup";

/**
 * A check report's result in one chip, for a place that folds its results away (usability round 5, P2-3): its status
 * in the review's words and tone, and how many violations, warnings and info its checks found (#236). A status that
 * leaves the process graph out says so beside it.
 */
export default function CheckReportChip({ report }: { report: CheckReport }) {
  const { t } = useTranslation();
  const counts = severityCounts([...report.results, ...(report.processResults ?? [])]);
  return (
    <Chip tone={statusTone(report.status, counts)} size="compact">
      {rollupText(report.status, counts, t)}
      {report.processResults?.some(isProcessGraphNotChecked) ? ` · ${t("reviews.checks.processNotChecked")}` : null}
    </Chip>
  );
}
