import { useCallback, useEffect, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { listConnectors } from "../../api/connectorsApi";
import { findLatestDocumentVersion } from "../../api/content/sourcesApi";
import type { RecordedResult } from "../../api/knowledgeData/regestApi";
import type { ThreadSummary } from "../../api/threads/threadDecoders";
import { newClientKey } from "../../api/threads/threadsApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { formatDateTime } from "../../shared/formatting/dateTimes";
import { useLoad } from "../../shared/loading/useLoad";
import { formatDocumentVersionRef, parseDocumentVersionRef } from "../../shared/references/contentReferences";
import { appPaths } from "../../shared/routing/appPaths";
import { setStoredString, useStoredString } from "../../shared/storage/storedString";
import { useSubmission } from "../../shared/state/useSubmission";
import { WorkspaceLink } from "../../shell/workspace";
import AppButton from "../../ui/buttons/AppButton";
import { onlineConnectors, runOnOwnConnector, startPresentation } from "../threads";
import PresentationFrame from "./PresentationFrame";
import { newestAcceptance, presentationRun, renderHold, type Presentation } from "./presentationWorkflow";

/** Which view of a regest the person last chose: the project's page (absent) or DMW's own. */
const VIEW_STORAGE_KEY = "dmw.documents.regestView";
const OWN_VIEW = "own";

interface DocumentPresentationProps {
  readonly projectId: string;
  /** The document version shown, `<item id>@<blob>`. */
  readonly shown: string;
  readonly presentation: Presentation;
  /** The document's accepted results, so a statement on the page opens its own. */
  readonly results: readonly RecordedResult[];
  readonly mayRender: boolean;
  /** The project's live Thread list, where a Run of the presentation shows working or failed. */
  readonly threads: readonly ThreadSummary[] | null;
  /** What this visit already rendered by itself, from `useRenderAttempts` where the visit lasts. */
  readonly attempts: Set<string>;
  /** DMW's own view of the regest, for what the page can't do. */
  readonly ownView: ReactNode;
}

/** A start of the presentation: its Thread, the page shown when it started, and whether it runs on the person's own connector. */
interface Started {
  readonly threadId: string;
  readonly pageBefore: string | null;
  readonly running: boolean;
}

const pageKey = (page: Presentation["page"]) => (page === null ? null : `${page.threadId}#${String(page.entryNumber)}`);

/**
 * The project's own page for the document version (IM-DOCUMENTS "Use Daniel's viewer itself"),
 * shown first where its presentation Workflow rendered one; one control switches to DMW's own
 * view and back, and the choice is kept. Without a page, or with one older than the newest
 * accepted result, it renders by itself once (IM-DOCUMENTS "There by default"); Render again
 * renders it on request, the old page standing until the new one is there.
 */
export default function DocumentPresentation({ projectId, shown, presentation, results, mayRender, threads, attempts, ownView }: DocumentPresentationProps) {
  const { t, i18n } = useTranslation();
  const submission = useSubmission();
  const [requestKey, setRequestKey] = useState(newClientKey);
  const [started, setStarted] = useState<Started | null>(null);
  const ownChosen = useStoredString(VIEW_STORAGE_KEY) === OWN_VIEW;
  const { page } = presentation;
  const showsPage = page !== null && !ownChosen;
  // Whether it may render by itself: only someone who may start it, on the newest version, with a connector online.
  const hosting = useLoad(useCallback(async (signal: AbortSignal) => {
    if (!mayRender) return null;
    const [connectors, latest] = await Promise.all([listConnectors(signal), findLatestDocumentVersion(parseDocumentVersionRef(shown)?.documentId ?? "", signal)]);
    return { online: onlineConnectors(connectors).length > 0, latest: formatDocumentVersionRef(latest) === shown };
  }, [mayRender, shown]));
  const acceptedAt = results.flatMap((result) => (result.acceptedAt === null ? [] : [result.acceptedAt]));
  const attempt = [shown, ...results.map((result) => `${result.source} ${result.acceptedAt ?? ""}`).sort()].join(" | ");
  const run = presentationRun(threads ?? [], shown, presentation.workflow.reference, newestAcceptance(acceptedAt));
  const known = hosting.state.status === "loaded" ? hosting.state.value : null;
  // Until the connectors, the newest version and the live Runs are read, nothing starts and no reason shows.
  const hold = mayRender && (known === null || threads === null) ? "unknown"
    : renderHold({ page, acceptedAt, latest: known?.latest ?? true, mayRender, connectorOnline: known?.online === true, run, attempted: attempts.has(attempt) });
  // Once a newer page is there, the start is done and says nothing more.
  const pending = started !== null && started.pageBefore === pageKey(page) ? started : null;
  const render = () => {
    // A start by hand counts as this visit's start for these results, so none follows by itself.
    attempts.add(attempt);
    submission.submit(async () => {
      const thread = await startPresentation(projectId, shown, requestKey);
      setRequestKey(newClientKey());
      // Its Run stays reachable even if putting it on the connector fails.
      const start = { threadId: thread.threadId, pageBefore: pageKey(page), running: false };
      setStarted(start);
      setStarted({ ...start, running: await runOnOwnConnector(thread.threadId) });
    });
  };
  useEffect(() => {
    if (hold !== null || attempts.has(attempt) || submission.state.status === "submitting") return;
    render();
  });
  // Hosted and not yet in the live list, or working there: either way it renders now.
  const rendering = submission.state.status === "submitting" || run?.state === "working" || (pending?.running === true && run === null);
  const waiting = run?.state === "waiting" || (pending?.running === false && run === null);
  const failed = run?.state === "failed" && !rendering;
  // The Run to open while it renders, waits for a connector to be chosen, or failed.
  const openable = rendering || waiting || failed ? run?.threadId ?? pending?.threadId ?? null : null;
  return (
    <div className="space-y-2">
      <p className="flex flex-wrap items-center gap-2 text-xs">
        {page === null ? null : (
          <>
            <AppButton size="xs" variant="secondary" aria-pressed={!showsPage} onClick={() => { setStoredString(VIEW_STORAGE_KEY, showsPage ? OWN_VIEW : null); }}>
              {t(showsPage ? "presentation.showOwn" : "presentation.showPage")}
            </AppButton>
            <span className="app-text-muted">{t("presentation.rendered", { when: formatDateTime(page.recordedAt, i18n.resolvedLanguage) })}</span>
          </>
        )}
        {mayRender ? (
          <AppButton size="xs" variant="ghost" disabled={rendering} onClick={render}>
            {t(failed || submission.state.status === "failed" ? "presentation.tryAgain" : page === null ? "presentation.render" : "presentation.refresh")}
          </AppButton>
        ) : null}
        {page === null && (hold === "noPermission" || hold === "noConnector") ? <span className="app-text-muted">{t(`presentation.${hold}`)}</span> : null}
        {failed ? <span className="app-text-muted">{t("presentation.failed")}</span> : null}
        {waiting ? <span className="app-text-muted">{t("presentation.saved")}</span> : null}
        {rendering ? <span className="app-text-muted">{t("presentation.rendering")}</span> : null}
        {openable === null ? null : <WorkspaceLink className="app-link" route={appPaths.thread(openable)} placement="beside">{t("presentation.openThread")}</WorkspaceLink>}
      </p>
      {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} compact={true} /> : null}
      {hosting.state.status === "failed" ? <ErrorNotice error={hosting.state.error} onRetry={hosting.reload} compact={true} /> : null}
      {showsPage ? <PresentationFrame key={pageKey(page)} page={page} results={results} /> : ownView}
    </div>
  );
}
