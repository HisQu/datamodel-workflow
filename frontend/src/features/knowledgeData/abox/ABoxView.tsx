import type { ComponentProps, MouseEvent, ReactNode } from "react";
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
import {
  TextWithStatements,
  useSegmentNamer,
  useSourceDocument,
  type PlacedStatement,
  type TextComments,
} from "../../sources";
import ProvenancePanel from "../provenance/ProvenancePanel";
import ABoxTechnicalDetails from "./ABoxTechnicalDetails";
import PinnedMention from "./PinnedMention";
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
 * `statementParts` shows under a claim's card, by its statement's number, and for a statement the card shows by a value
 * (no card of its own) on that card under its name; `entityParts` on an entity's card, with
 * the entities placed before the texts (a reading round's order); `comments`, a reader's comments on the text; `after`,
 * what a caller draws after the statements, from the served body.
 */
export default function ABoxView({
  subject,
  recorded = null,
  statementParts,
  entityParts,
  comments,
  after,
}: {
  subject: ABoxSubject;
  recorded?: Extraction | null;
  statementParts?: (number: number) => ReactNode;
  entityParts?: EntityParts;
  comments?: TextComments;
  after?: (body: ServedRegestView) => ReactNode;
}) {
  const { t } = useTranslation();
  const [tab, setTab] = useState<ABoxTab>("overview");
  const { project, document, assembled = false } = subject;
  // Loaded again when the sources change, not when a caller draws the same ones in a new array.
  const sources = JSON.stringify(subject.sources);
  const load = useCallback(
    (signal: AbortSignal) => getRegest(project, document, JSON.parse(sources) as string[], assembled, signal),
    [project, document, sources, assembled],
  );
  const { state, reload } = useLoad(load);
  // A step that asks to confirm these statements waits until they and their text are shown.
  useReportShown(state);
  if (state.status !== "loaded")
    return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />;
  const body = state.value;
  const statements = body.results.flatMap((result) => result.statements);
  // Each tab has its own Technical details: the Turtle here, the recorded IDs with the provenance.
  const regest = (
    <>
      <ABoxRegest
        subject={subject}
        body={body}
        statementParts={statementParts}
        entityParts={entityParts}
        comments={comments}
      />
      {after?.(body)}
      <ABoxTechnicalDetails statements={statements} recorded={recorded} />
    </>
  );
  return (
    <section className="app-card space-y-3 p-3" aria-label={t("data.abox.title")}>
      {/* A reading round counts its units in its own progress, one number per kind (the orchestrator, 15 Dec). */}
      {statementParts !== undefined ? null : (
        <h3 className="app-title font-semibold">
          {t("data.abox.counts", {
            statements: t("data.counts.statements", { count: statements.length }),
            individuals: t("data.counts.individuals", {
              count: new Set(body.individuals.map((individual) => individual.key)).size,
            }),
          })}
        </h3>
      )}
      {recorded === null ? (
        regest
      ) : (
        <Tabs
          label={t("data.abox.title")}
          options={TABS.map((name) => ({ key: name, label: t(`data.abox.${name}`) }))}
          selected={tab}
          onSelect={setTab}
        >
          {tab === "overview" ? regest : <ProvenancePanel extraction={recorded} />}
        </Tabs>
      )}
    </section>
  );
}

/** What an entity's card shows: at its foot, by the numbers of the statements about it, in order, and its mentions'
 * keys; under each of its mentions, by the number of the statement whose words it is, those words and its key. */
export interface EntityParts {
  readonly card: (iri: string, numbers: readonly number[], marks: readonly string[]) => ReactNode;
  readonly mention: (number: number, words: string, mark: string) => ReactNode;
}

type EntityExtra = NonNullable<ComponentProps<typeof TextWithStatements>["entityExtra"]>;
type EntityCard = Parameters<EntityExtra["card"]>[0];
type EntityMention = Parameters<EntityExtra["mention"]>[1];

/** The number a statement key (`<result>#<n>`) ends with. */
const numberOf = (key: string): number => Number(key.slice(key.lastIndexOf("#") + 1));

/** The served statements drawn on their document's text, as the Documents page draws it. */
function ABoxRegest({
  subject,
  body,
  statementParts,
  entityParts,
  comments,
}: {
  subject: ABoxSubject;
  body: ServedRegestView;
  statementParts: ((number: number) => ReactNode) | undefined;
  entityParts: EntityParts | undefined;
  comments: TextComments | undefined;
}) {
  const { t } = useTranslation();
  // The document's own facts (its page map, its corpus); its text is the served one.
  const { state, reload } = useSourceDocument(parseDocumentVersionRef(subject.document));
  useReportShown(state);
  const source = state.status === "loaded" ? state.value : null;
  const nameSegment = useSegmentNamer(source?.corpusId);
  const projected = useMemo(
    () => (source === null ? null : regestDocument(body.parts, source, nameSegment)),
    [body.parts, source, nameSegment],
  );
  // The Erwähnung a reader acts on, and its card: its text stays pinned while they work there (`PinnedMention`).
  const [pin, setPin] = useState<{ readonly number: number; readonly card: Element } | null>(null);
  const unpin = useCallback(() => {
    setPin(null);
  }, []);
  // Only statements D recorded as one result can be cited by a data model issue (J-XD1), by D's key: `<result>/statements/<n>`.
  const result = subject.recordedAs ?? null;
  // A statement the card shows by a value (the view's `absorbed`) has no card of its own: its parts stand on this one,
  // under the name of what it names, so a reading round's reader judges every statement D counts (C-B29).
  const extra = useMemo(() => {
    if (statementParts === undefined && result === null) return undefined;
    const issue = (placed: PlacedStatement) =>
      result === null ? null : (
        <AddIssueLink
          occurrence={statementOccurrence(
            result,
            placed.statement.number,
            [...placed.statement.evidence]
              .sort((a, b) => (a.start ?? 0) - (b.start ?? 0))
              .flatMap((span) => (span.quote ? [span.quote] : [])),
          )}
        />
      );
    const nameOf = (iri: string) => {
      const individual = body.individuals.find((each) => each.key === iri);
      return individual?.name ?? individual?.words ?? t("sources.document.regest.unnamed");
    };
    return (placed: PlacedStatement, absorbed: readonly PlacedStatement[]) => (
      <>
        {statementParts?.(placed.statement.number)}
        {issue(placed)}
        {absorbed.map((shown) => {
          const parts = statementParts?.(shown.statement.number) ?? null;
          return parts === null && result === null ? null : (
            <div key={shown.key} className="space-y-1">
              <p className="app-text-muted text-xs">
                {t("data.abox.shownByValue", { name: shown.statement.subjects.map(nameOf).join(", ") })}
              </p>
              {parts}
              {issue(shown)}
            </div>
          );
        })}
      </>
    );
  }, [statementParts, result, body, t]);
  const entity = useMemo(
    () =>
      entityParts === undefined
        ? undefined
        : {
            card: (card: EntityCard) =>
              entityParts.card(
                card.individual.iri,
                body.results
                  .flatMap((each) => each.statements)
                  .filter((statement) => statement.subjects.includes(card.individual.iri))
                  .map((statement) => statement.number),
                card.mentions.map((mention) => mention.key),
              ),
            mention: (_: EntityCard, mention: EntityMention) => {
              const number = numberOf(mention.key),
                shown = entityParts.mention(number, mention.words, mention.key);
              const act = (event: MouseEvent<HTMLElement>) => {
                const card = event.currentTarget.closest("li");
                if (card !== null)
                  setPin((now) => (now?.number === number && now.card === card ? now : { number, card }));
              };
              return shown === null ? null : (
                <div className="basis-full" onClickCapture={act}>
                  {shown}
                </div>
              );
            },
          },
    [entityParts, body],
  );
  if (state.status !== "loaded")
    return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} />;
  if (projected === null) return <p>{t("data.abox.sourceUnavailable")}</p>;
  const pinned = pin === null ? null : <PinnedMention body={body} number={pin.number} card={pin.card} onGone={unpin} />;
  return (
    <TextWithStatements
      document={projected.document}
      partNames={projected.names}
      partPaths={projected.paths}
      project={subject.project}
      regest={body}
      accepted={subject.accepted}
      annotations={null}
      askInProject={subject.askInProject}
      askWith={null}
      statementExtra={extra}
      pinnedExtra={pinned}
      comments={comments}
      {...(entity === undefined ? {} : { entityExtra: entity, entitiesFirst: true })}
    />
  );
}

/** Opens the issue form with a data model issue seen in this statement; saving it is the form's ordinary change set. */
function AddIssueLink({ occurrence }: { occurrence: IssueOccurrence }) {
  const { t } = useTranslation();
  return (
    <WorkspaceLink
      route={appPaths.newArtifact({ statement: occurrence.statement, quote: occurrence.quote ?? null })}
      className="app-link text-xs"
      onClick={(event) => {
        event.stopPropagation();
      }}
    >
      {t("data.abox.addIssue")}
    </WorkspaceLink>
  );
}
