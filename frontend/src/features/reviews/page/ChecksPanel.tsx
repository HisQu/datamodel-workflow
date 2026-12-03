import { useId, useMemo } from "react";
import { useTranslation } from "react-i18next";
import type { Review } from "../../../api/content/reviewDecoders";
import { useTermCardsByCommit } from "../../ontology";
import CheckResultList from "../checks/CheckResultList";
import { isRdfNode, splitByCheck } from "../checks/checkFindings";

/** The checks of the head: shapes, competency questions, consistency (FR-MODEL-2 to 5), and
 * the process graph's shapes and questions when they ran (process-governance.md PG-3). Each
 * shapes finding with its node, linked at the head, and split by B into what the change
 * brought and what its base already had (R-3). */
export default function ChecksPanel({ review }: { review: Review }) {
  const { t } = useTranslation();
  const headingId = useId();
  const checks = review.checks;
  const split = useMemo(() => splitByCheck(review.mergeBlocks.shapeViolations), [review.mergeBlocks.shapeViolations]);
  // The head's term cards name and link the nodes; read only where a finding names one.
  const focused = [...(checks?.results ?? []), ...(checks?.processResults ?? [])].some((result) => result.findings.some((finding) => isRdfNode(finding.focus)));
  const cards = useTermCardsByCommit(review.changeSet.projectId, focused ? [review.head] : []).get(review.head) ?? null;
  const terms = { commit: review.head, cards };
  return (
    <section className="app-card space-y-2 p-3" aria-labelledby={headingId}>
      <h3 id={headingId} className="app-title text-base font-semibold">{t("reviews.checks.title")}</h3>
      {checks === null ? <p className="app-text-muted text-sm">{t("reviews.checks.notRun")}</p> : <CheckResultList results={checks.results} split={split} terms={terms} />}
      {checks?.processResults ? (
        <div className="space-y-2 border-t pt-2">
          <h4 className="app-title text-sm font-semibold">{t("reviews.checks.process")}</h4>
          <p className="app-text-muted text-xs">{t("reviews.checks.processNote")}</p>
          <CheckResultList results={checks.processResults} split={split} terms={terms} />
        </div>
      ) : null}
    </section>
  );
}
