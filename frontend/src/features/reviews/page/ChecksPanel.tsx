import { useTranslation } from "react-i18next";
import type { CheckStatus, Review } from "../../../api/content/reviewDecoders";

const STATUS_CLASS: Readonly<Record<CheckStatus, string>> = {
  pass: "app-chip-success",
  fail: "app-chip-danger",
  cannot_run: "app-chip-warning",
};

/** The checks of the head: shapes, competency questions, consistency (FR-MODEL-2 to 5). */
export default function ChecksPanel({ review }: { review: Review }) {
  const { t } = useTranslation();
  const checks = review.checks;
  return (
    <section className="app-card space-y-2 p-3" aria-labelledby="review-checks">
      <h3 id="review-checks" className="app-title text-base font-semibold">{t("reviews.checks.title")}</h3>
      {checks === null ? (
        <p className="app-text-muted text-sm">{t("reviews.checks.notRun")}</p>
      ) : (
        <ul className="space-y-1 text-sm">
          {checks.results.map((result) => (
            <li key={result.checkId} className="flex flex-wrap items-start gap-2">
              <span className={`app-chip ${STATUS_CLASS[result.status]} px-1.5 py-0.5 text-xs`}>{t(`reviews.checks.status.${result.status}`)}</span>
              <span className="min-w-0 flex-1">
                <span className="app-text-muted text-xs">{t(`reviews.checks.kinds.${result.kind}`, { defaultValue: result.kind })}</span>{" "}
                {result.summary}
                {result.findingMessages.length > 0 ? (
                  <ul className="app-text-muted list-disc pl-5 text-xs">
                    {result.findingMessages.slice(0, 5).map((message) => (
                      <li key={message}>{message}</li>
                    ))}
                  </ul>
                ) : null}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
