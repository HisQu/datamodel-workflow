import React from "react";
import { useTranslation } from "react-i18next";
import { ArtifactRef, AssessedArtifact, CheckSection, DatamodelDraft, DraftReviewDecision,
  selectedReportStage, VerificationArtifact } from "../../threads/types";
import { DraftCheckStatus, ReportDetails } from "./DraftReviewDetails";

interface Props { content: DatamodelDraft; revision?: number; reviewDecision?: DraftReviewDecision }

function RefLine({ label, value }: { label: string; value?: ArtifactRef | null }) {
  return value ? <li>{label}: {value.kind} <strong>{value.producer_id}</strong> <code title={value.sha256}>{value.sha256.slice(0, 12)}</code></li> : null;
}

function CheckLine({ label, section }: { label: string; section?: CheckSection }) {
  const { t } = useTranslation();
  return section ? <li><strong>{label}: {t(`threads.verificationCheckStatus.${section.status}`)}</strong>
    {section.detail && <> · {section.detail}</>}
    {Boolean(section.issues?.length) && <ul>{section.issues?.map((issue, index) => <li key={index}>{issue}</li>)}</ul>}
  </li> : null;
}

function CQChecks({ cqs }: { cqs: NonNullable<VerificationArtifact["contract_report"]["cqs"]> }) {
  const { t } = useTranslation();
  return <>{cqs?.flatMap(cq => [<CheckLine key={`${cq.cq_id}:execution`}
    label={`${t("threads.verificationCQ")} ${cq.cq_id} · ${t("threads.verificationExecution")}`}
    section={cq.execution} />,
  <CheckLine key={`${cq.cq_id}:comparison`}
    label={`${t("threads.verificationCQ")} ${cq.cq_id} · ${t("threads.verificationComparison")}`}
    section={cq.comparison} />])}</>;
}

export function VerificationDetails({ value }: { value: VerificationArtifact }) {
  const { t } = useTranslation();
  const report = value.contract_report;
  const sections = ["syntax", "vocabulary", "shape_syntax", "shacl", "catalogue", "robot"] as const;
  return <>
    <p className={value.status === "failed" ? "threads-error" : "threads-notice"}>
      {t("threads.verificationOutcome", { status: t(`threads.verificationStatus.${value.status}`),
        scope: t(`threads.verificationScope.${value.scope}`, { defaultValue: value.scope }) })}
    </p>
    <p className="threads-hint">{t("threads.verificationCQComparison", {
      status: t(`threads.verificationStatus.${value.current_cq_comparison_status}`),
    })}</p>
    <ul className="threads-evidence">
      <RefLine label={t("threads.artifactKind.tbox")} value={value.tbox} />
      <RefLine label={t("threads.artifactKind.abox")} value={value.abox} />
      <RefLine label={t("threads.artifactKind.shacl")} value={value.shacl} />
    </ul>
    <h4>{t("threads.verificationChecks")}</h4>
    <ul>{sections.map(name => <CheckLine key={name} label={t(`threads.verificationSection.${name}`)} section={report[name]} />)}
      <CQChecks cqs={report.cqs ?? []} /></ul>
    {Boolean(report.regressions?.length) && <>
      <h4>{t("threads.verificationRegressions")}</h4>
      {report.regressions?.map(fixture => <div key={fixture.fixture_id}>
        <strong>{fixture.fixture_id}</strong>
        <ul><CheckLine label={t("threads.verificationSection.shacl")} section={fixture.shacl} />
          <CQChecks cqs={fixture.cqs} /></ul>
      </div>)}
    </>}
    <ReportDetails title={t("threads.contractReport")} report={report} />
  </>;
}

export function AssessmentDetails({ value }: { value: AssessedArtifact }) {
  const { t } = useTranslation();
  const findings = value.assessment.findings ?? [];
  return <>
    <ul className="threads-evidence">
      <RefLine label={t("threads.assessmentTarget")} value={value.target} />
      <RefLine label={t("threads.assessmentVerification")} value={value.verification} />
    </ul>
    <p>{value.assessment.summary}</p>
    {findings.length === 0 ? <p className="threads-hint">{t("threads.assessmentNoFindings")}</p> :
      <ol>{findings.map((finding, index) => <li key={index}>
        <strong>{t(`threads.assessmentSeverity.${finding.severity}`)}: {finding.observation}</strong>
        <p>{finding.rationale}</p>
        {finding.recommendation && <p>{t("threads.assessmentRecommendation")}: {finding.recommendation}</p>}
        <h4>{t("threads.assessmentReferences")}</h4>
        <ul>{finding.citations.map((citation, citationIndex) => <li key={citationIndex}>
          {t(`threads.assessmentReferenceInput.${citation.input}`)} <code>{citation.pointer}</code>
          <blockquote>{citation.quote}</blockquote>
        </li>)}</ul>
      </li>)}</ol>}
  </>;
}

export default function ReportDraftReview({ content, revision, reviewDecision }: Props) {
  const { t } = useTranslation();
  if (content.kind !== "verification" && content.kind !== "assessment") return null;
  const stage = selectedReportStage(content);
  const proposal = stage?.proposal;
  const verification = content.kind === "verification" && proposal && "contract_report" in proposal ?
    proposal : null;
  const assessment = content.kind === "assessment" && proposal && "assessment" in proposal ?
    proposal : null;
  return <section className="threads-review threads-model-review" aria-label={t(`threads.reportDraftReview.${content.kind}`)}>
    <div className="threads-section-heading"><h3>{t(`threads.reportDraftReview.${content.kind}`)}</h3>
      {revision !== undefined && <span>{t("threads.revision", { revision })}</span>}</div>
    <p className="threads-hint">{t(`threads.reportProposalNotice.${content.kind}`)}</p>
    <DraftCheckStatus report={content.report} reviewDecision={reviewDecision}
      passedText={t(`threads.reportComputed.${content.kind}`)}
      needsWorkText={t(`threads.reportNeedsWork.${content.kind}`)} />
    {verification && <VerificationDetails value={verification} />}
    {assessment && <AssessmentDetails value={assessment} />}
  </section>;
}
