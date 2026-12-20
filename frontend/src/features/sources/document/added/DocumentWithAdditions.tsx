import { useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { listDocumentAnnotationSets } from "../../../../api/content/documentAnnotationsApi";
import { listDocumentQuestions, type DocumentQuestion } from "../../../../api/content/documentQuestionsApi";
import type { SourceDocument } from "../../../../api/content/sourcesApi";
import { listDocumentResults } from "../../../../api/knowledgeData/knowledgeDataApi";
import { getRegest } from "../../../../api/knowledgeData/regestApi";
import type { AnnotationSet } from "../../../../api/threads/liveMessages";
import { isAllowed } from "../../../../api/access/decisions";
import { chosenProjectDecision, useProjects } from "../../../../projects/projectContext";
import { formatTimeAgo } from "../../../../shared/formatting/relativeTimes";
import { useLoad } from "../../../../shared/loading/useLoad";
import { formatDocumentVersionRef } from "../../../../shared/references/contentReferences";
import { appPaths } from "../../../../shared/routing/appPaths";
import { parseThreadEntryRef } from "../../../../shared/references/threadReferences";
import { WorkspaceLink } from "../../../../shell/workspace";
import AppButton from "../../../../ui/buttons/AppButton";
import LoadStatus from "../../../../ui/feedback/LoadStatus";
import { FORM_SELECT_CLASS } from "../../../../ui/styles/formStyles";
import SegmentedControl from "../../../../ui/navigation/SegmentedControl";
import type { AnnotationLabelOption } from "../../../annotation/annotationLabels";
import { groupByDocument } from "../../../annotation/annotationPlacement";
import { useLabelListNames } from "../../../annotation/useLabelListNames";
import { AskInChatButton, SelectionToChat } from "../../../chatReferences";
import CurationStateBadge from "../../../knowledgeData/extractions/CurationStateBadge";
import { proposalPath } from "../../../knowledgeData/extractions/proposalPath";
import OpenReview from "../../../knowledgeData/results/OpenReview";
import { useProjectThreads } from "../../../threads";
import DocumentVersionName from "../DocumentVersionName";
import { regestDocument, type ServedRegestView, type ServedStatement } from "../../../../vendor/regest-view";
import TextWithStatements from "../regest/TextWithStatements";
import { DetailLevelContext } from "../../../knowledgeData";
import ConnectedQuestions from "../representations/ConnectedQuestions";
import { availableRepresentations, type Representation } from "../representations/documentRepresentations";
import { useRepresentationChoice } from "../representations/useRepresentationChoice";
import {
  addedToDocument,
  isShownFirst,
  type AddedAnnotations,
  type AddedStatements,
  type AddedTarget,
} from "./addedItems";
import AnnotationSetEdit from "./AnnotationSetEdit";
import { documentActivity } from "./documentActivity";
import { useSegmentNamer } from "../useSegmentNamer";

interface DocumentWithAdditionsProps {
  projectId: string;
  document: SourceDocument;
}

/** A merged set open in the editor, on the version it opened on (Sol S4). */
interface OpenedSet {
  readonly reference: string;
  readonly name: string;
  readonly set: AnnotationSet;
}

/**
 * A document's text with what the project added to it (F84 D-02, F94, O-1), the Documents lens
 * on the data: the text once, part by part, with the spans of one annotation set (v1's span
 * view) and, beside each part, the statements accepted on it. A statement and its words lead to
 * each other: pointing at either highlights both, clicking keeps them. What is accepted shows;
 * proposals and closed results wait behind one toggle. Nothing is decided here: a proposal is
 * accepted in its review step.
 */
export default function DocumentWithAdditions({ projectId, document }: DocumentWithAdditionsProps) {
  const { t } = useTranslation();
  const shown = formatDocumentVersionRef(document.ref);
  const { documentId } = document.ref;
  const load = useCallback(
    async (signal: AbortSignal) => {
      const [sets, results, projection] = await Promise.all([
        listDocumentAnnotationSets(projectId, documentId, signal),
        listDocumentResults(projectId, documentId, signal),
        getRegest(projectId, shown, null, false, signal),
      ]);
      return { ...addedToDocument(sets, results), projection };
    },
    [projectId, documentId, shown],
  );
  const { state, reload, refresh } = useLoad(load);
  // The questions apart: a failure there leaves the text and its data (it says so in the control row).
  const questionsLoad = useLoad(
    useCallback((signal: AbortSignal) => listDocumentQuestions(projectId, documentId, signal), [projectId, documentId]),
  );
  // A Thread about this document moved (an acceptance): read what it shows again.
  // The live list, read over HTTP while the socket's list is not current.
  const projectThreads = useProjectThreads(projectId).state;
  const threads = projectThreads.status === "loaded" ? projectThreads.value : null;
  const activity = documentActivity(threads, documentId);
  const seenActivity = useRef(activity);
  useEffect(() => {
    if (activity === seenActivity.current) return;
    seenActivity.current = activity;
    refresh();
  }, [activity, refresh]);
  const [showAll, setShowAll] = useState(false);
  const [opened, setOpened] = useState<OpenedSet | null>(null);
  const projects = useProjects();
  const mayPropose = isAllowed(chosenProjectDecision(projects, "propose_change"));

  const loaded = state.status === "loaded" ? state.value : null;
  const annotations = loaded?.annotations ?? NO_ANNOTATIONS;
  // A set on another version of the document can't be drawn on this text; it is listed instead.
  const drawable = useMemo(
    () => annotations.filter((item) => item.set.document === shown && (showAll || isShownFirst(item.state))),
    [annotations, shown, showAll],
  );
  const accepted = loaded?.projection.results ?? NO_RESULTS;
  const questions = questionsLoad.state.status === "loaded" ? questionsLoad.state.value : NO_QUESTIONS;
  // Statements where there are any, else annotations, the other one click away, the choice remembered (document-view.md §1).
  const available = availableRepresentations({
    statements: accepted.length > 0,
    annotations: drawable.length > 0,
    questions: questions.length > 0,
  });
  const representation = useRepresentationChoice(projectId, available);
  const { shown: showing, target: address, setTarget } = representation;
  // The set on screen is the address's, so a shared address opens the same one.
  const chosen = drawable.find((item) => item.identity === address.set) ?? drawable[0] ?? null;
  const labels = useLabelListNames(chosen?.set.label_list ?? null);
  const drawn = useMemo(
    () =>
      chosen === null
        ? null
        : {
            annotations: groupByDocument(chosen.set).get(shown) ?? [],
            labelNames: labels?.labels ?? NO_LABEL_NAMES,
            labelOptions: labels?.options ?? NO_LABEL_OPTIONS,
          },
    [chosen, shown, labels],
  );
  const nameSegment = useSegmentNamer(document.corpusId);
  const projected = useMemo(
    () => (loaded === null ? null : regestDocument(loaded.projection.parts, document, nameSegment)),
    [loaded, document, nameSegment],
  );

  if (opened !== null) {
    // Chat asks about the version on screen: while editing, the one the editor opened on (Sol S6).
    const subject = { reference: opened.reference, name: t("chatReferences.annotations") };
    return (
      <SelectionToChat projectId={projectId} subject={subject}>
        <div className="space-y-3">
          <AskInChatButton projectId={projectId} subject={subject} />
          <AnnotationSetEdit
            projectId={projectId}
            {...opened}
            onClose={() => {
              setOpened(null);
            }}
          />
        </div>
      </SelectionToChat>
    );
  }

  const inRegest = new Set(accepted.map((result) => result.source));
  const statements = (loaded?.statements ?? NO_STATEMENTS).filter((item) => !inRegest.has(item.source));
  const waiting = [...annotations, ...statements].filter((item) => !isShownFirst(item.state)).length;
  const elsewhere = annotations.filter((item) => item.set.document !== shown && (showAll || isShownFirst(item.state)));
  const otherResults = statements.filter((item) => showAll || isShownFirst(item.state));
  const target = chosen?.target ?? null;
  const editable = target?.kind === "item" && mayPropose ? target : null;
  const resultSources = [...inRegest];
  // A selection in the text asks with the data on screen: the annotation set, or the statements' one result.
  const askWith =
    showing === "annotations" && chosen !== null
      ? { reference: chosen.key, name: t("chatReferences.annotations") }
      : showing === "statements" && resultSources.length === 1
        ? { reference: resultSources[0] ?? "", name: t("chatReferences.statements") }
        : null;
  const setControls =
    showing !== "annotations" || chosen === null ? null : (
      <>
        {drawable.length > 1 ? (
          <select
            className={`${FORM_SELECT_CLASS} !w-auto`}
            aria-label={t("sources.document.added.annotations")}
            value={chosen.identity}
            onChange={(event) => {
              setTarget({ set: event.target.value });
            }}
          >
            {drawable.map((item) => (
              <option key={item.identity} value={item.identity}>
                {setName(item, t)}
              </option>
            ))}
          </select>
        ) : null}
        {isShownFirst(chosen.state) ? null : <CurationStateBadge state={chosen.state} />}
        <AskInChatButton
          projectId={projectId}
          subject={{ reference: chosen.key, name: t("chatReferences.annotations") }}
        />
        {editable === null ? null : (
          <AppButton
            size="xs"
            variant="ghost"
            onClick={() => {
              setOpened({ reference: editable.reference, name: editable.name, set: chosen.set });
            }}
          >
            {t("sources.document.added.edit")}
          </AppButton>
        )}
        <TargetLink target={chosen.target} />
        {chosen.target.kind === "result" ? (
          <OpenReview source={chosen.target.source} state={chosen.state} review={chosen.target.review} />
        ) : null}
      </>
    );
  const resultLinks =
    showing !== "statements"
      ? null
      : resultSources.map((source, index) => (
          <WorkspaceLink
            key={source}
            route={proposalPath(source)}
            placement="content"
            className="app-link text-xs"
            title={t("sources.document.added.openResultHint")}
          >
            {resultSources.length === 1
              ? t("sources.document.added.openResult")
              : t("sources.document.added.openResultNumbered", { number: index + 1 })}
          </WorkspaceLink>
        ));
  const label = (key: Representation) => t(`sources.document.added.${key}`);
  // One control for what shows beside the text, then what belongs to it; with one representation, its name.
  const controls =
    available.length === 0 && questionsLoad.state.status !== "failed" ? null : (
      <div className="flex flex-wrap items-center gap-2 text-sm">
        {available.length > 1 || (showing === null && available.length > 0) ? (
          <SegmentedControl<Representation>
            label={t("sources.document.added.representation")}
            size="small"
            options={available.map((key) => ({ key, label: label(key) }))}
            selected={showing}
            onSelect={representation.choose}
          />
        ) : showing === null ? null : (
          <span className="app-label text-xs">{label(showing)}</span>
        )}
        {setControls}
        {resultLinks}
        {questionsLoad.state.status === "failed" ? (
          <LoadStatus
            state={questionsLoad.state}
            loadingLabel={t("sources.document.added.loading")}
            onRetry={questionsLoad.reload}
            compact
          />
        ) : null}
      </div>
    );
  const textView =
    loaded === null || projected === null ? null : (
      <TextWithStatements
        document={projected.document}
        partNames={projected.names}
        partPaths={projected.paths}
        // On the Documents page a part's name opens the part here, where its work starts (F27, #104).
        segmentLinks="local"
        project={projectId}
        regest={loaded.projection}
        accepted
        annotations={drawn}
        representation={showing ?? "annotations"}
        after={showing === "questions" ? <ConnectedQuestions questions={questions} /> : undefined}
        target={address.statement}
        // A chosen record writes its representation too, so a shared address opens it whatever the reader chose before.
        onTarget={(statement, jump) => {
          setTarget({ shown: "statements", statement }, jump);
        }}
        span={address.span}
        onSpan={(span) => {
          setTarget({ shown: "annotations", span });
        }}
        anchorWarnings
        controls={controls}
        askInProject={projectId}
        askWith={askWith}
        statementExtra={(placed) => <AnchorOutcomes anchors={placed.statement.anchors} />}
      />
    );
  return (
    <div className="space-y-2">
      {state.status === "loaded" ? null : (
        <LoadStatus state={state} loadingLabel={t("sources.document.added.loading")} onRetry={reload} compact />
      )}
      {waiting === 0 ? null : (
        // Folded, it says what is folded away, then the way to it: a state, not an instruction (#209 1.3). Bordered, so
        // the way to the proposals reads as the button it is, not as bold text (usability round 6).
        <div className="flex flex-wrap items-center gap-2 text-sm">
          {showAll ? null : (
            <span className="app-text-muted text-xs">
              {t("sources.document.added.othersHidden", { count: waiting })}
            </span>
          )}
          <AppButton
            size="xs"
            variant="secondary"
            aria-pressed={showAll}
            onClick={() => {
              setShowAll(!showAll);
            }}
          >
            {t(showAll ? "sources.document.added.hideOthers" : "sources.document.added.showOthers")}
          </AppButton>
        </div>
      )}
      {elsewhere.length === 0 && otherResults.length === 0 ? null : (
        <ul className="space-y-1 text-sm">
          {elsewhere.map((item) => (
            <ElsewhereItem key={item.identity} item={item} />
          ))}
          {otherResults.map((item) => (
            <StatementsItem key={item.source} item={item} shown={shown} />
          ))}
        </ul>
      )}
      {textView}
    </div>
  );
}

const NO_ANNOTATIONS: readonly AddedAnnotations[] = [];
const NO_RESULTS: ServedRegestView["results"] = [];
const NO_QUESTIONS: readonly DocumentQuestion[] = [];
const NO_STATEMENTS: readonly AddedStatements[] = [];
const NO_LABEL_NAMES: ReadonlyMap<string, string> = new Map();
const NO_LABEL_OPTIONS: AnnotationLabelOption[] = [];

/** A set in the chooser: its name, and its state unless it is accepted. */
function setName(item: AddedAnnotations, t: (key: string) => string): string {
  const name = item.target.kind === "item" ? item.target.name : t("chatReferences.annotations");
  return isShownFirst(item.state) ? name : `${name} · ${t(`data.states.${item.state}`)}`;
}

/** A set on another version of the document: v1 marked it so; its name opens that version. */
function ElsewhereItem({ item }: { item: AddedAnnotations }) {
  const { t } = useTranslation();
  return (
    <li className="flex flex-wrap items-center gap-2">
      {isShownFirst(item.state) ? null : <CurationStateBadge state={item.state} />}
      <span className="app-label text-xs">{t("sources.document.added.annotations")}</span>
      <span className="app-text-muted text-xs">
        {t("sources.document.added.otherVersion")} <DocumentVersionName reference={item.set.document} />
      </span>
      <TargetLink target={item.target} />
    </li>
  );
}

function StatementsItem({ item, shown }: { item: AddedStatements; shown: string }) {
  const { t, i18n } = useTranslation();
  return (
    <li className="flex flex-wrap items-center gap-2">
      <CurationStateBadge state={item.state} />
      <WorkspaceLink route={proposalPath(item.source)} placement="content" className="app-link">
        {t("sources.document.added.statementCount", { count: item.statements })}
      </WorkspaceLink>
      {item.document === shown ? null : (
        <span className="app-text-muted text-xs">
          {t("sources.document.added.otherVersion")} <DocumentVersionName reference={item.document} />
        </span>
      )}
      <span className="app-text-muted text-xs">{formatTimeAgo(item.recordedAt, i18n.resolvedLanguage)}</span>
      <OpenReview source={item.source} state={item.state} review={item.review} />
    </li>
  );
}

function TargetLink({ target }: { target: AddedTarget }) {
  const { t } = useTranslation();
  switch (target.kind) {
    case "result":
      return (
        <WorkspaceLink
          route={proposalPath(target.source)}
          placement="content"
          className="app-link text-xs"
          title={t("sources.document.added.openResultHint")}
        >
          {t("sources.document.added.openResult")}
        </WorkspaceLink>
      );
    case "review": {
      const originEntry = target.origin === null ? null : parseThreadEntryRef(target.origin);
      return (
        <>
          <WorkspaceLink className="app-link text-xs" route={appPaths.review(target.changeSetId)}>
            {t("sources.document.added.openReview")}
          </WorkspaceLink>
          {originEntry === null ? null : (
            <WorkspaceLink
              className="app-link text-xs"
              route={appPaths.thread(originEntry.threadId, originEntry.number)}
            >
              {t("sources.document.added.openThread")}
            </WorkspaceLink>
          )}
        </>
      );
    }
    case "item":
      return (
        <WorkspaceLink
          className="app-link text-xs"
          route={appPaths.item(target.reference)}
          title={t("sources.document.added.openItemHint")}
        >
          {t("sources.document.added.openItem")}
        </WorkspaceLink>
      );
  }
}

/** Where each of a statement's anchors landed in the graph's text, at the technical level only. */
function AnchorOutcomes({ anchors }: { anchors: ServedStatement["anchors"] }) {
  if (useContext(DetailLevelContext) !== "technical") return null;
  return (
    <ul className="app-text-muted break-all text-xs">
      {anchors.map((anchor, index) => (
        <li key={index}>
          <code>
            {[
              anchor.status,
              anchor.source,
              anchor.start === null ? null : `${String(anchor.start)}–${String(anchor.end)}`,
              anchor.target,
            ]
              .filter((part) => part !== null)
              .join(" ")}
          </code>
        </li>
      ))}
    </ul>
  );
}
