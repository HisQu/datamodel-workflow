import { useTranslation } from "react-i18next";
import type { Review } from "../../../api/content/reviewDecoders";
import CheckResultList from "../checks/CheckResultList";

/** The checks of the head: shapes, competency questions, consistency (FR-MODEL-2 to 5). */
export default function ChecksPanel({ review }: { review: Review }) {
  const { t } = useTranslation();
  const checks = review.checks;
  return (
    <section className="app-card space-y-2 p-3" aria-labelledby="review-checks">
      <h3 id="review-checks" className="app-title text-base font-semibold">{t("reviews.checks.title")}</h3>
      {checks === null ? <p className="app-text-muted text-sm">{t("reviews.checks.notRun")}</p> : <CheckResultList results={checks.results} />}
    </section>
  );
}
