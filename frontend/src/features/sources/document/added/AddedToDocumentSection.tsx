import { useId, useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { listDocumentAnnotationSets } from "../../../../api/content/documentAnnotationsApi";
import type { DocumentSegment } from "../../../../api/content/sourcesApi";
import { listAcceptedStatements, listDocumentResults } from "../../../../api/knowledgeData/knowledgeDataApi";
import { useLoad } from "../../../../shared/loading/useLoad";
import { formatDocumentVersionRef, type DocumentVersionRef } from "../../../../shared/references/contentReferences";
import { appPaths } from "../../../../shared/routing/appPaths";
import { formatTimeAgo } from "../../../../shared/formatting/relativeTimes";
import { WorkspaceLink } from "../../../../shell/workspace";
import AppButton from "../../../../ui/buttons/AppButton";
import EmptyState from "../../../../ui/feedback/EmptyState";
import LoadStatus from "../../../../ui/feedback/LoadStatus";
import AnnotationSetView from "../../../annotation/AnnotationSetView";
import { AskInChatButton, SelectionToChat } from "../../../chatReferences";
import CurationStateBadge from "../../../knowledgeData/extractions/CurationStateBadge";
import { proposalPath } from "../../../knowledgeData/extractions/proposalPath";
import OpenReview from "../../../knowledgeData/results/OpenReview";
import DocumentVersionName from "../DocumentVersionName";
import DocumentRegest from "../regest/DocumentRegest";
import { THREAD_LIST_LIMIT } from "../../../../api/threads/threadsApi";
import { useLiveProject } from "../../../threads/live/threadLiveContext";
import { chosenProjectPermits, useProjects } from "../../../../projects/projectContext";
import type { AnnotationSet } from "../../../../api/threads/liveMessages";
import { addedToDocument, isShownFirst, type AddedAnnotations, type AddedStatements, type AddedTarget } from "./addedItems";
import AnnotationSetEdit from "./AnnotationSetEdit";
import { documentActivity } from "./documentActivity";

interface AddedToDocumentSectionProps {
  projectId: string;
  document: DocumentVersionRef;
  /** The version's parts, which the regest's statements are placed in. */
  segments: readonly DocumentSegment[];
}

/**
 * "Added to this document" (F84 D-02, §9), the Documents lens on the data: annotations
 * first, through the one span view the Threads use, then the statements accepted on this
 * version, shown directly as the regest (F94), each other result in its state.
 * What is accepted shows; proposals and closed results wait behind one toggle. A statement
 * opens its result's one view beside the document. Nothing is decided here: a proposal is
 * accepted in its review step.
 */
export default function AddedToDocumentSection({ projectId, document, segments }: AddedToDocumentSectionProps) {
  const { t } = useTranslation();
  const headingId = useId();
  const { documentId } = document;
  const shown = formatDocumentVersionRef(document);
  const load = useCallback(async (signal: AbortSignal) => {
    const [sets, results, accepted] = await Promise.all([
      listDocumentAnnotationSets(projectId, documentId, signal),
      listDocumentResults(projectId, documentId, signal),
      listAcceptedStatements(projectId, shown, signal),
    ]);
    return { ...addedToDocument(sets, results), accepted };
  }, [projectId, documentId, shown]);
  const { state, reload, refresh } = useLoad(load);
  // A Thread about this document moved (a render, an acceptance): read what it shows again.
  const activity = documentActivity(useLiveProject(projectId, THREAD_LIST_LIMIT)?.threads ?? null, documentId);
  const seenActivity = useRef(activity);
  useEffect(() => {
    if (activity === seenActivity.current) return;
    seenActivity.current = activity;
    refresh();
  }, [activity, refresh]);
  const [showAll, setShowAll] = useState(false);
  const mayPropose = chosenProjectPermits(useProjects(), "propose_change");
  if (state.status !== "loaded") {
    return <LoadStatus state={state} loadingLabel={t("sources.document.added.loading")} onRetry={reload} />;
  }
  const { annotations, accepted } = state.value;
  // A result accepted on this version shows as the regest, not again as a line.
  const inRegest = new Set(accepted.map((result) => result.source));
  const statements = state.value.statements.filter((item) => !inRegest.has(item.source));
  const waiting = [...annotations, ...statements].filter((item) => !isShownFirst(item.state)).length;
  const shownAnnotations = showAll ? annotations : annotations.filter((item) => isShownFirst(item.state));
  const shownStatements = showAll ? statements : statements.filter((item) => isShownFirst(item.state));
  // Nothing added, and nothing the reader could add: no empty section (P-B, DR-C-11).
  if (annotations.length === 0 && statements.length === 0 && accepted.length === 0 && !mayPropose) return null;
  return (
    <section className="space-y-3" aria-labelledby={headingId}>
      <div className="flex flex-wrap items-center gap-2 px-4 sm:px-0">
        <h3 id={headingId} className="app-title text-base font-semibold">{t("sources.document.added.title")}</h3>
        {waiting === 0 ? null : (
          <AppButton size="sm" aria-pressed={showAll} onClick={() => { setShowAll(!showAll); }}>
            {t(showAll ? "sources.document.added.hideOthers" : "sources.document.added.showOthers", { count: waiting })}
          </AppButton>
        )}
      </div>
      {shownAnnotations.length === 0 && shownStatements.length === 0 && accepted.length === 0 ? (
        <EmptyState className="px-4 sm:px-0">{t(waiting === 0 ? "sources.document.added.none" : "sources.document.added.noneAccepted")}</EmptyState>
      ) : null}
      {shownAnnotations.length === 0 ? null : (
        <div className="space-y-3">
          <h4 className="app-label text-xs">{t("sources.document.added.annotations")}</h4>
          {shownAnnotations.map((item) => <AnnotationItem key={item.identity} projectId={projectId} item={item} shown={shown} />)}
        </div>
      )}
      {accepted.length === 0 && shownStatements.length === 0 ? null : (
        <div className="space-y-2">
          <h4 className="app-label text-xs">{t("sources.document.added.statements")}</h4>
          {accepted.length === 0 ? null : <DocumentRegest document={document} segments={segments} results={accepted} />}
          {shownStatements.length === 0 ? null : (
            <ul className="space-y-1">
              {shownStatements.map((item) => <StatementsItem key={item.source} item={item} shown={shown} />)}
            </ul>
          )}
        </div>
      )}
    </section>
  );
}

/**
 * One annotation set; selecting text in it asks the agent about the set by its reference, and in
 * one segment about that segment (F96). A merged content set is edited here in place (W-15); a
 * proposal is edited in its review, a recorded result in its acceptance step. The editor keeps the
 * version it opened on, so a refresh never changes what its unsaved edits are based on (Sol S4).
 */
function AnnotationItem({ projectId, item, shown }: { projectId: string; item: AddedAnnotations; shown: string }) {
  const { t } = useTranslation();
  const projects = useProjects();
  const [opened, setOpened] = useState<{ readonly reference: string; readonly name: string; readonly set: AnnotationSet } | null>(null);
  // Chat asks about the version on screen: while editing, the one the editor opened on (Sol S6).
  const subject = { reference: opened?.reference ?? item.key, name: t("chatReferences.annotations") };
  const editable = item.target.kind === "item" && chosenProjectPermits(projects, "propose_change") ? item.target : null;
  return (
    <SelectionToChat projectId={projectId} subject={subject}>
      <article className="app-card space-y-2 p-3">
        <p className="flex flex-wrap items-center gap-2 text-sm">
          <CurationStateBadge state={item.state} />
          <EarlierVersion document={item.set.document} shown={shown} />
          <TargetLink target={item.target} />
          {item.target.kind === "result" ? <OpenReview source={item.target.source} state={item.state} review={item.target.review} /> : null}
          <AskInChatButton projectId={projectId} subject={subject} />
          {editable === null || opened !== null ? null : (
            <AppButton size="xs" variant="ghost" onClick={() => { setOpened({ reference: editable.reference, name: editable.name, set: item.set }); }}>{t("sources.document.added.edit")}</AppButton>
          )}
        </p>
        {opened === null
          ? <AnnotationSetView output={item.set} askInProject={projectId} />
          : <AnnotationSetEdit projectId={projectId} {...opened} onClose={() => { setOpened(null); }} />}
      </article>
    </SelectionToChat>
  );
}

function StatementsItem({ item, shown }: { item: AddedStatements; shown: string }) {
  const { t, i18n } = useTranslation();
  return (
    <li className="app-surface flex flex-wrap items-center gap-2 rounded border p-2 text-sm">
      <CurationStateBadge state={item.state} />
      <WorkspaceLink route={proposalPath(item.source)} placement="beside" className="app-link">
        {t("sources.document.added.statementCount", { count: item.statements })}
      </WorkspaceLink>
      <EarlierVersion document={item.document} shown={shown} />
      <span className="app-text-muted text-xs">{formatTimeAgo(item.recordedAt, i18n.resolvedLanguage)}</span>
      <OpenReview source={item.source} state={item.state} review={item.review} />
    </li>
  );
}

/** v1 marked what was added on another version of the document; its name opens that version. */
function EarlierVersion({ document, shown }: { document: string; shown: string }) {
  const { t } = useTranslation();
  if (document === shown) return null;
  return (
    <span className="app-text-muted text-xs">
      {t("sources.document.added.otherVersion")} <DocumentVersionName reference={document} />
    </span>
  );
}

function TargetLink({ target }: { target: AddedTarget }) {
  const { t } = useTranslation();
  switch (target.kind) {
    case "result":
      return <WorkspaceLink route={proposalPath(target.source)} placement="beside" className="app-link text-xs">{t("sources.document.added.openResult")}</WorkspaceLink>;
    case "review":
      return (
        <>
          <Link className="app-link text-xs" to={appPaths.review(target.changeSetId)}>{t("sources.document.added.openReview")}</Link>
          {target.origin === null ? null : <Link className="app-link text-xs" to={threadEntryPath(target.origin)}>{t("sources.document.added.openThread")}</Link>}
        </>
      );
    case "item":
      return <Link className="app-link text-xs" to={appPaths.item(target.reference)}>{t("sources.document.added.openItem")}</Link>;
  }
}

function threadEntryPath(entry: string): string {
  const [threadId = "", number = ""] = entry.split("#");
  return appPaths.thread(threadId, Number(number));
}
