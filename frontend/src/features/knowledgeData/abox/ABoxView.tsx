import type { ReactNode } from "react";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { useReportShown } from "../../../shared/loading/shownToConfirm";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Tabs from "../../../ui/navigation/Tabs";
import { TextWithStatements, useSourceDocument, type PlacedStatement, type RegestResult } from "../../sources";
import ProvenancePanel from "../provenance/ProvenancePanel";
import ABoxTechnicalDetails from "./ABoxTechnicalDetails";
import { groupIndividuals } from "../../../vendor/regest-view";
import type { UnrecordedInstanceData } from "./aboxViewModel";
import { statementOccurrence, type IssueOccurrence } from "../../../api/content/workItemsApi";
import { appPaths } from "../../../shared/routing/appPaths";
import { WorkspaceLink } from "../../../shell/workspace";
import { parseResultKey } from "../../../shared/references/threadReferences";

/** Instance data to show: a recorded result, or statements not recorded as one. */
export type ABoxSubject = Extraction | UnrecordedInstanceData;

const TABS = ["overview", "provenance"] as const;
type ABoxTab = (typeof TABS)[number];

/**
 * The one view of instance data (F84 H-21, F154): its document's regest, each statement beside
 * the part of the text that says it (`TextWithStatements`, the Documents page's view), a
 * proposal's statements drawn apart from accepted ones; the Turtle one click away; and, for a
 * recorded result, its provenance. The result's page, its review steps and an assembled vita
 * show it alike, before and after acceptance. Where it is decided is its review step's job, not
 * this view's.
 */
export default function ABoxView({ extraction, statementParts }: { extraction: ABoxSubject; statementParts?: (number: number) => ReactNode }) {
  const { t, i18n } = useTranslation();
  const [tab, setTab] = useState<ABoxTab>("overview");
  const recorded = "decisions" in extraction ? extraction : null;
  const individuals = useMemo(() => groupIndividuals(extraction.instanceStatements, i18n.resolvedLanguage ?? "en").length, [extraction.instanceStatements, i18n.resolvedLanguage]);
  // Each tab has its own Technical details: the Turtle here, the recorded IDs with the provenance.
  const regest = <><ABoxRegest subject={extraction} statementParts={statementParts} /><ABoxTechnicalDetails extraction={recorded ?? extraction} /></>;
  return (
    <section className="app-card space-y-3 p-3" aria-label={t("data.abox.title")}>
      <h3 className="app-title font-semibold">{t("data.abox.counts", { statements: t("data.counts.statements", { count: extraction.instanceStatements.length }), individuals: t("data.counts.individuals", { count: individuals }) })}</h3>
      {recorded === null ? regest : (
        <Tabs label={t("data.abox.title")} options={TABS.map((name) => ({ key: name, label: t(`data.abox.${name}`) }))} selected={tab} onSelect={setTab}>
          {tab === "overview" ? regest : <ProvenancePanel extraction={recorded} />}
        </Tabs>
      )}
    </section>
  );
}

/** The statements drawn on their document's text, once it is read. */
function ABoxRegest({ subject, statementParts }: { subject: ABoxSubject; statementParts: ((number: number) => ReactNode) | undefined }) {
  const { t } = useTranslation();
  const { state, reload } = useSourceDocument(parseDocumentVersionRef(subject.document));
  // A step that asks to confirm these statements waits until their text is shown.
  useReportShown(state);
  const accepted = "decisions" in subject ? subject.state === "accepted" : subject.accepted;
  const results = useMemo((): readonly RegestResult[] => [{
    source: subject.source,
    model: subject.model ?? "",
    accepted,
    statements: subject.instanceStatements,
  }], [subject.source, subject.model, accepted, subject.instanceStatements]);
  // Statements keyed by a result or the Run entry that holds them (`<key>/statements/<n>`, numbered as the server numbers them) can be cited by a data model issue (J-XD1).
  const result = parseResultKey(subject.source) === null ? null : subject.source;
  const extra = useMemo(() => (statementParts === undefined && result === null ? undefined : (placed: PlacedStatement) => (
    <>
      {statementParts?.(placed.statement.number)}
      {result === null ? null : <AddIssueLink occurrence={statementOccurrence(result, placed.statement.number, [...placed.statement.evidence].sort((a, b) => a.start - b.start).map((span) => span.quote))} />}
    </>
  )), [statementParts, result]);
  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />;
  if (state.value === null) return <p>{t("data.abox.sourceUnavailable")}</p>;
  // A recorded result belongs to its project; other statements say which they belong to.
  const project = "decisions" in subject ? subject.projectId : subject.project;
  return <TextWithStatements document={state.value} project={project} results={results} annotations={null} askInProject={subject.projectId} askWith={null} statementExtra={extra} />;
}

/** Opens the issue form with a data model issue seen in this statement; saving it is the form's ordinary change set. */
function AddIssueLink({ occurrence }: { occurrence: IssueOccurrence }) {
  const { t } = useTranslation();
  return <WorkspaceLink route={appPaths.newArtifact({ statement: occurrence.statement, quote: occurrence.quote ?? null })} className="app-link text-xs" onClick={(event) => { event.stopPropagation(); }}>{t("data.abox.addIssue")}</WorkspaceLink>;
}
