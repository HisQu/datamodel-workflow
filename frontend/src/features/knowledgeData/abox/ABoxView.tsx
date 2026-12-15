import type { ReactNode } from "react";
import { useCallback, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { getRegest } from "../../../api/knowledgeData/regestApi";
import { useLoad } from "../../../shared/loading/useLoad";
import { useReportShown } from "../../../shared/loading/shownToConfirm";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Tabs from "../../../ui/navigation/Tabs";
import { regestDocument, type ServedRegestView } from "../../../vendor/regest-view";
import { TextWithStatements, useSegmentNamer, useSourceDocument, type PlacedStatement } from "../../sources";
import ProvenancePanel from "../provenance/ProvenancePanel";
import ABoxTechnicalDetails from "./ABoxTechnicalDetails";
import type { ABoxSubject } from "./aboxViewModel";
import { statementOccurrence, type IssueOccurrence } from "../../../api/content/workItemsApi";
import { appPaths } from "../../../shared/routing/appPaths";
import { WorkspaceLink } from "../../../shell/workspace";

const TABS = ["overview", "provenance"] as const;
type ABoxTab = (typeof TABS)[number];

/**
 * The one view of instance data (F84 H-21, F154): its document's regest as D serves it, each
 * statement beside the part of the text that says it (`TextWithStatements`, the Documents page's
 * view), a proposal's statements drawn apart from accepted ones; the Turtle one click away; and,
 * for a recorded result, its provenance. The result's page, its review steps and an assembled
 * vita show it alike, before and after acceptance. Where it is decided is its review step's job.
 * `statementParts` shows under a statement's card, by its number; `evidenceParts.show` under one node of
 * its evidence (a mention, an attestation), by its IRI and the words it marks; `evidenceParts.open` names the
 * statements whose evidence stands open.
 */
export default function ABoxView({ subject, recorded = null, statementParts, evidenceParts }: { subject: ABoxSubject; recorded?: Extraction | null; statementParts?: (number: number) => ReactNode; evidenceParts?: EvidenceParts }) {
  const { t } = useTranslation();
  const [tab, setTab] = useState<ABoxTab>("overview");
  const { project, document, assembled = false } = subject;
  // Loaded again when the sources change, not when a caller draws the same ones in a new array.
  const sources = JSON.stringify(subject.sources);
  const load = useCallback((signal: AbortSignal) => getRegest(project, document, JSON.parse(sources) as string[], assembled, signal), [project, document, sources, assembled]);
  const { state, reload } = useLoad(load);
  // A step that asks to confirm these statements waits until they and their text are shown.
  useReportShown(state);
  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />;
  const body = state.value;
  const statements = body.results.flatMap((result) => result.statements);
  // Each tab has its own Technical details: the Turtle here, the recorded IDs with the provenance.
  const regest = <><ABoxRegest subject={subject} body={body} statementParts={statementParts} evidenceParts={evidenceParts} /><ABoxTechnicalDetails statements={statements} recorded={recorded} /></>;
  return (
    <section className="app-card space-y-3 p-3" aria-label={t("data.abox.title")}>
      <h3 className="app-title font-semibold">{t("data.abox.counts", { statements: t("data.counts.statements", { count: statements.length }), individuals: t("data.counts.individuals", { count: new Set(body.individuals.map((individual) => individual.key)).size }) })}</h3>
      {recorded === null ? regest : (
        <Tabs label={t("data.abox.title")} options={TABS.map((name) => ({ key: name, label: t(`data.abox.${name}`) }))} selected={tab} onSelect={setTab}>
          {tab === "overview" ? regest : <ProvenancePanel extraction={recorded} />}
        </Tabs>
      )}
    </section>
  );
}

interface EvidenceParts {
  readonly show: (number: number, node: string, words: string) => ReactNode;
  readonly open: ReadonlySet<number>;
}

/** The words a node of a statement's evidence marks in the text: its own mentions', else the statement's. */
function markedWords(body: ServedRegestView, node: string, placed: PlacedStatement): string {
  const own = body.individuals.find((individual) => individual.key === node)?.mentions ?? [];
  return [...new Set((own.length > 0 ? own : placed.statement.evidence).flatMap((span) => (span.quote ? [span.quote] : [])))].join(" … ");
}

/** The served statements drawn on their document's text, as the Documents page draws it. */
function ABoxRegest({ subject, body, statementParts, evidenceParts }: { subject: ABoxSubject; body: ServedRegestView; statementParts: ((number: number) => ReactNode) | undefined; evidenceParts: EvidenceParts | undefined }) {
  const { t } = useTranslation();
  // The document's own facts (its page map, its corpus); its text is the served one.
  const { state, reload } = useSourceDocument(parseDocumentVersionRef(subject.document));
  useReportShown(state);
  const source = state.status === "loaded" ? state.value : null;
  const nameSegment = useSegmentNamer(source?.corpusId);
  const projected = useMemo(() => (source === null ? null : regestDocument(body.parts, source, nameSegment)), [body.parts, source, nameSegment]);
  // Only statements D recorded as one result can be cited by a data model issue (J-XD1), by D's key: `<result>/statements/<n>`.
  const result = subject.recordedAs ?? null;
  const extra = useMemo(() => (statementParts === undefined && result === null ? undefined : (placed: PlacedStatement) => (
    <>
      {statementParts?.(placed.statement.number)}
      {result === null ? null : <AddIssueLink occurrence={statementOccurrence(result, placed.statement.number, [...placed.statement.evidence].sort((a, b) => (a.start ?? 0) - (b.start ?? 0)).flatMap((span) => (span.quote ? [span.quote] : [])))} />}
    </>
  )), [statementParts, result]);
  const evidence = useMemo(() => (evidenceParts === undefined ? undefined : (placed: PlacedStatement, node: string) => evidenceParts.show(placed.statement.number, node, markedWords(body, node, placed))), [evidenceParts, body]);
  const open = useMemo(() => (evidenceParts === undefined ? undefined : (placed: PlacedStatement) => evidenceParts.open.has(placed.statement.number)), [evidenceParts]);
  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />;
  if (projected === null) return <p>{t("data.abox.sourceUnavailable")}</p>;
  return <TextWithStatements document={projected.document} partNames={projected.names} partPaths={projected.paths} project={subject.project} regest={body} accepted={subject.accepted} annotations={null} askInProject={subject.askInProject} askWith={null} statementExtra={extra} evidenceExtra={evidence} evidenceOpen={open} reviewEachStatement={statementParts !== undefined} />;
}

/** Opens the issue form with a data model issue seen in this statement; saving it is the form's ordinary change set. */
function AddIssueLink({ occurrence }: { occurrence: IssueOccurrence }) {
  const { t } = useTranslation();
  return <WorkspaceLink route={appPaths.newArtifact({ statement: occurrence.statement, quote: occurrence.quote ?? null })} className="app-link text-xs" onClick={(event) => { event.stopPropagation(); }}>{t("data.abox.addIssue")}</WorkspaceLink>;
}
