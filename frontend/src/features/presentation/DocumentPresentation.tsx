import { useCallback, useEffect, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { RecordedResult } from "../../api/knowledgeData/regestApi";
import type { ThreadDisplayStatus } from "../../api/threads/liveMessages";
import { readStartAutomaticHost } from "../../api/threads/threadHostingApi";
import { newClientKey } from "../../api/threads/threadsApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { formatDateTime } from "../../shared/formatting/dateTimes";
import { useLoad } from "../../shared/loading/useLoad";
import { useRefreshWhileVisible } from "../../shared/loading/useRefreshWhileVisible";
import { appPaths } from "../../shared/routing/appPaths";
import { readStoredString, setStoredString, useStoredString, writeStoredString } from "../../shared/storage/storedString";
import { useSubmission } from "../../shared/state/useSubmission";
import { WorkspaceLink } from "../../shell/workspace";
import AppButton from "../../ui/buttons/AppButton";
import { runOnOwnConnector, startPresentation, ThreadStatusBadge, useLiveThread, useThreadOverview } from "../threads";
import PresentationFrame from "./PresentationFrame";
import { dueRenderKey, type Presentation } from "./presentationWorkflow";

/** Which view of a regest the person last chose: the project's page (absent) or DMW's own. */
const VIEW_STORAGE_KEY = "dmw.documents.regestView";
const OWN_VIEW = "own";
/** How often the followed Run is read again while it hasn't ended, for when the live socket is down. */
const FOLLOW_MILLISECONDS = 5000;
const ENDED: ReadonlySet<ThreadDisplayStatus> = new Set(["done", "closed", "failed"]);
/** What a status the badge leaves unlabelled says here: saved for a connector choice, waiting to go on, closed. */
const STATUS_LINES: Partial<Record<ThreadDisplayStatus, string>> = { offline: "presentation.saved", ready: "presentation.ready", closed: "presentation.closed" };
/** Marks a failed Run this person replaced with Try again, so a remount follows the replacement (`retry.<run>`). */
const RETRIED_PREFIX = "dmw.presentation.retried.";

interface DocumentPresentationProps {
  readonly projectId: string;
  /** The document version shown, `<item id>@<blob>`. */
  readonly shown: string;
  readonly presentation: Presentation;
  /** The document's accepted results, so a statement on the page opens its own. */
  readonly results: readonly RecordedResult[];
  readonly mayRender: boolean;
  /** Reads the project's page again, once the followed Run has ended. */
  readonly onRendered: () => void;
  /** DMW's own view of the regest, for what the page can't do. */
  readonly ownView: ReactNode;
}

/** The Run a start returned, under the request key that made it, for the due state it serves (`null`: Render again). */
interface Started {
  readonly key: string;
  readonly due: string | null;
  readonly threadId: string;
  readonly lastEntryNumber: number;
  /** Whether it went onto the person's own connector; `false`: saved for a choice. */
  readonly hosted: boolean | null;
}

const pageKey = (page: Presentation["page"]) => (page === null ? null : `${page.threadId}#${String(page.entryNumber)}`);

/**
 * The project's own page for the document version (IM-DOCUMENTS "Use Daniel's viewer itself"),
 * shown first where its presentation Workflow rendered one; one control switches to DMW's own
 * view and back, and the choice is kept. While a render is due (no page, or one older than the
 * newest acceptance) it starts by itself where hosting would run it without asking, under the
 * due state's own key, and follows the one Run the start returned; Render again renders a
 * current page on request, the old page standing until the new one is there.
 */
export default function DocumentPresentation({ projectId, shown, presentation, results, mayRender, onRendered, ownView }: DocumentPresentationProps) {
  const { t, i18n } = useTranslation();
  const submission = useSubmission();
  const [run, setRun] = useState<Started | null>(null);
  const [attempted, setAttempted] = useState<string | null>(null);
  // The page as it was when the followed Run ended: only a page read after that can say it made none.
  const [ended, setEnded] = useState(false);
  const [atEnd, setAtEnd] = useState<Presentation | null>(null);
  useEffect(() => { if (ended && atEnd === null) setAtEnd(presentation); }, [ended, atEnd, presentation]);
  const onEnded = useCallback(() => { setEnded(true); onRendered(); }, [onRendered]);
  const ownChosen = useStoredString(VIEW_STORAGE_KEY) === OWN_VIEW;
  const { page } = presentation;
  const showsPage = page !== null && !ownChosen;
  const dueKey = dueRenderKey(presentation, results.map((result) => result.acceptedAt));
  // Hosting's own decision whether a start would run without asking: no second rule here.
  const hosting = useLoad(useCallback(async (signal: AbortSignal) => {
    if (!mayRender || dueKey === null) return null;
    return { host: await readStartAutomaticHost({ projectId, workflow: presentation.workflow.reference, contentVersion: presentation.contentVersion }, signal) };
  }, [mayRender, dueKey, projectId, presentation.workflow.reference, presentation.contentVersion]));
  const start = (requested: string) => {
    setAttempted(requested);
    submission.submit(async () => {
      let key = requested;
      let thread = await startPresentation(projectId, shown, key);
      // A failed Run this person already replaced leads to its replacement: the same key returns it.
      while (readStoredString(`${RETRIED_PREFIX}${thread.threadId}`) !== null) {
        key = `retry.${thread.threadId}`;
        thread = await startPresentation(projectId, shown, key);
      }
      const { threadId } = thread;
      setRun({ key, due: dueKey, threadId, lastEntryNumber: thread.lastEntryNumber, hosted: null });
      setEnded(false);
      setAtEnd(null);
      // Hosting decides again per Run; a Run someone already hosts stays theirs.
      const hosted = await runOnOwnConnector(threadId);
      setRun((current) => (current?.threadId === threadId ? { ...current, hosted } : current));
    });
  };
  const retry = (failed: string) => {
    writeStoredString(`${RETRIED_PREFIX}${failed}`, "1");
    start(`retry.${failed}`);
  };
  const hostable = hosting.state.status === "loaded" && hosting.state.value?.host != null;
  useEffect(() => {
    if (dueKey === null || !hostable || run?.due === dueKey || submission.state.status === "submitting" || submission.state.status === "failed") return;
    start(dueKey);
  });
  const reason = dueKey === null ? null : !mayRender ? "noPermission" : hosting.state.status === "loaded" && !hostable ? "chooseHost" : null;
  const retryKey = submission.state.status === "failed" ? attempted : null;
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        {page === null ? null : (
          <>
            <AppButton size="xs" variant="secondary" aria-pressed={!showsPage} onClick={() => { setStoredString(VIEW_STORAGE_KEY, showsPage ? OWN_VIEW : null); }}>
              {t(showsPage ? "presentation.showOwn" : "presentation.showPage")}
            </AppButton>
            <span className="app-text-muted">{t("presentation.rendered", { when: formatDateTime(page.recordedAt, i18n.resolvedLanguage) })}</span>
          </>
        )}
        {mayRender ? (
          <AppButton size="xs" variant="ghost" disabled={submission.state.status === "submitting"} onClick={() => { start(retryKey ?? dueKey ?? newClientKey()); }}>
            {t(retryKey !== null ? "presentation.tryAgain" : page === null ? "presentation.render" : "presentation.refresh")}
          </AppButton>
        ) : null}
        {reason === null ? null : <span className="app-text-muted">{t(`presentation.${reason}`)}</span>}
        {run === null ? null : (
          <FollowedRun key={run.threadId} run={run} noPage={dueKey !== null && run.due === dueKey && atEnd !== null && atEnd !== presentation} onEnded={onEnded} onRetry={() => { retry(run.threadId); }} />
        )}
      </div>
      {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} compact={true} /> : null}
      {hosting.state.status === "failed" ? <ErrorNotice error={hosting.state.error} onRetry={hosting.reload} compact={true} /> : null}
      {showsPage ? <PresentationFrame key={pageKey(page)} page={page} results={results} /> : ownView}
    </div>
  );
}

/**
 * The one Run a start returned, by its ID: its own status as module C projects it, read live and
 * again while it hasn't ended; once it ends the page is read again. Ended with the render still
 * due, it made no page; failed, Try again starts one replacement.
 */
function FollowedRun({ run, noPage, onEnded, onRetry }: { run: Started; noPage: boolean; onEnded: () => void; onRetry: () => void }) {
  const { t } = useTranslation();
  const overview = useThreadOverview(run.threadId, useLiveThread(run.threadId, run.lastEntryNumber));
  const projection = overview.state.status === "loaded" ? overview.state.value.projection : null;
  const ended = projection !== null && ENDED.has(projection.display_status);
  // Read again until it ends, a failed read too: the socket may be down.
  useRefreshWhileVisible(overview.refresh, ended ? null : FOLLOW_MILLISECONDS);
  const line = projection === null ? null : run.hosted === false && !ended ? "presentation.saved" : STATUS_LINES[projection.display_status] ?? null;
  useEffect(() => { if (ended) onEnded(); }, [ended, onEnded]);
  return (
    <>
      {projection === null ? null : <ThreadStatusBadge status={projection.display_status} waiting={projection.open_human_step ?? null} compact={true} />}
      {line === null ? null : <span className="app-text-muted">{t(line)}</span>}
      {overview.state.status === "failed" ? <ErrorNotice error={overview.state.error} onRetry={overview.reload} compact={true} /> : null}
      {projection?.display_status === "done" && noPage ? <span className="app-text-muted">{t("presentation.noPageProduced")}</span> : null}
      {projection?.display_status === "failed" ? <AppButton size="xs" variant="ghost" onClick={onRetry}>{t("presentation.tryAgain")}</AppButton> : null}
      <WorkspaceLink className="app-link" route={appPaths.thread(run.threadId)} placement="beside">{t("presentation.openThread")}</WorkspaceLink>
    </>
  );
}
