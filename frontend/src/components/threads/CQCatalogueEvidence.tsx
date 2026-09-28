import React from "react";
import { useTranslation } from "react-i18next";
import { CQCatalogueMenu, CQCatalogueQuestion } from "../../threads/types";
import { ReportDetails } from "./DraftReviewDetails";

type CatalogueSource = CQCatalogueMenu["modules"][number]["source"];

/** The original pinned row is evidence for a local decision, not its local proposal. */
export default function CQCatalogueEvidence({ question, source }: {
  question: CQCatalogueQuestion; source?: CatalogueSource;
}) {
  const { t } = useTranslation();
  const expected = question.expected;
  const expectation = expected?.ask !== null && expected?.ask !== undefined ?
    t("threads.cqCatalogueExpectedAsk", { value: String(expected.ask) }) :
    expected?.rows ? t("threads.cqCatalogueExpectedRows", { count: expected.rows.length }) :
      t("threads.cqCatalogueNoExpected");
  return <details className="threads-model-detail threads-cq-catalogue-evidence">
    <summary>{t("threads.cqCatalogueOriginal")}</summary>
    <p><strong>{question.cq_id}</strong> · {question.question}</p>
    <p>{t("threads.cqCatalogueOrigin")}: {question.origin} · {t("threads.revision", {
      revision: question.revision })} · {t(`threads.cqScopeOption.${question.scope}`)}</p>
    {question.query && <p>{t("threads.cqCatalogueQuery")}: <code className="break-all">{question.query}</code></p>}
    <p>{t("threads.cqCatalogueExpectation")}: {expectation}
      {expected?.reviewed_revision && <> · {t("threads.cqCatalogueReviewed", {
        revision: expected.reviewed_revision })}</>}</p>
    {question.not_applicable_reason && <p>{t("threads.cqCatalogueNotApplicable")}: {question.not_applicable_reason}</p>}
    {question.applicability_review_revision && <p>{t("threads.cqCatalogueApplicabilityReview", {
      revision: question.applicability_review_revision })}</p>}
    <ReportDetails title={t("threads.cqCatalogueExactEvidence")}
      report={{ catalogue_source: source, catalogue_question: question }} />
  </details>;
}
