import { useId } from "react";
import { useTranslation } from "react-i18next";
import type { Review } from "../../../api/content/reviewDecoders";
import CheckReportChip from "../checks/CheckReportChip";
import CheckResultList from "../checks/CheckResultList";
import { isProcessGraphNotChecked } from "../checks/checkRollup";
import { useReviewChecks } from "../checks/reviewChecks";

/** The checks of the head: shapes, competency questions, consistency (FR-MODEL-2 to 5), and
 * the process graph's shapes and questions when they ran (process-governance.md PG-3). Each
 * shapes finding with its node, linked at the head, and split by B into what the change
 * brought and what its base already had (R-3). `inFold`: inside a fold that carries its title. */
export default function ChecksPanel({ review, inFold = false }: { review: Review; inFold?: boolean }) {
  const { t } = useTranslation();
  const headingId = useId();
  const checks = review.checks;
  const { split, terms } = useReviewChecks(review);
  return (
    <section
      className={inFold ? "space-y-2" : "app-card space-y-2 p-3"}
      aria-labelledby={inFold ? undefined : headingId}
    >
      {inFold ? null : (
        <h3 id={headingId} className="app-title text-base font-semibold">
          {t("reviews.checks.title")}
        </h3>
      )}
      {checks === null ? (
        <p className="app-text-muted text-sm">{t("reviews.checks.notRun")}</p>
      ) : (
        <CheckResultList results={checks.results} split={split} terms={terms} />
      )}
      {checks?.processResults ? (
        <div className="space-y-2 border-t pt-2">
          <h4 className="app-title text-sm font-semibold">{t("reviews.checks.process")}</h4>
          {checks.processResults.some(isProcessGraphNotChecked) ? (
            <CheckReportChip report={{ ...checks, summary: null }} />
          ) : (
            <>
              <p className="app-text-muted text-xs">{t("reviews.checks.processNote")}</p>
              <CheckResultList results={checks.processResults} split={split} terms={terms} />
            </>
          )}
        </div>
      ) : null}
    </section>
  );
}
