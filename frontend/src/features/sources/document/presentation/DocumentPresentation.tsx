import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { AcceptedResult } from "../../../../api/knowledgeData/lensDecoders";
import { newClientKey } from "../../../../api/threads/threadsApi";
import ErrorNotice from "../../../../errors/ErrorNotice";
import { formatDateTime } from "../../../../shared/formatting/dateTimes";
import { appPaths } from "../../../../shared/routing/appPaths";
import { setStoredString, useStoredString } from "../../../../shared/storage/storedString";
import { useSubmission } from "../../../../shared/state/useSubmission";
import { WorkspaceLink } from "../../../../shell/workspace";
import AppButton from "../../../../ui/buttons/AppButton";
import { runOnOwnConnector, startPresentation } from "../../../threads";
import PresentationFrame from "./PresentationFrame";
import type { Presentation } from "./presentationWorkflow";

/** Which view of a regest the person last chose: the project's page (absent) or DMW's own. */
const VIEW_STORAGE_KEY = "dmw.documents.regestView";
const OWN_VIEW = "own";

interface DocumentPresentationProps {
  readonly projectId: string;
  /** The document version shown, `<item id>@<blob>`. */
  readonly shown: string;
  readonly presentation: Presentation;
  /** The document's accepted results, so a statement on the page opens its own. */
  readonly results: readonly AcceptedResult[];
  readonly mayRender: boolean;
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
 * view and back, and the choice is kept. Without a page, DMW's own view shows and Render offers
 * the page; Refresh renders it again, the old page standing until the new one is there.
 */
export default function DocumentPresentation({ projectId, shown, presentation, results, mayRender, ownView }: DocumentPresentationProps) {
  const { t, i18n } = useTranslation();
  const submission = useSubmission();
  const [requestKey, setRequestKey] = useState(newClientKey);
  const [started, setStarted] = useState<Started | null>(null);
  const ownChosen = useStoredString(VIEW_STORAGE_KEY) === OWN_VIEW;
  const { page } = presentation;
  const showsPage = page !== null && !ownChosen;
  // Once a newer page is there, the start is done and says nothing more.
  const pending = started !== null && started.pageBefore === pageKey(page) ? started : null;
  const render = () => {
    submission.submit(async () => {
      const thread = await startPresentation(projectId, shown, requestKey);
      setRequestKey(newClientKey());
      // Its Run stays reachable even if putting it on the connector fails.
      const start = { threadId: thread.threadId, pageBefore: pageKey(page), running: false };
      setStarted(start);
      setStarted({ ...start, running: await runOnOwnConnector(thread.threadId) });
    });
  };
  return (
    <div className="space-y-2">
      <p className="flex flex-wrap items-center gap-2 text-xs">
        {page === null ? null : (
          <>
            <AppButton size="xs" variant="secondary" aria-pressed={!showsPage} onClick={() => { setStoredString(VIEW_STORAGE_KEY, showsPage ? OWN_VIEW : null); }}>
              {t(showsPage ? "sources.document.presentation.showOwn" : "sources.document.presentation.showPage")}
            </AppButton>
            <span className="app-text-muted">{t("sources.document.presentation.rendered", { when: formatDateTime(page.recordedAt, i18n.resolvedLanguage) })}</span>
          </>
        )}
        {mayRender ? (
          <AppButton size="xs" variant="ghost" disabled={submission.state.status === "submitting"} onClick={render}>
            {t(page === null ? "sources.document.presentation.render" : "sources.document.presentation.refresh")}
          </AppButton>
        ) : null}
        {pending === null ? null : (
          <>
            <span className="app-text-muted">{t(pending.running ? "sources.document.presentation.rendering" : "sources.document.presentation.saved")}</span>
            <WorkspaceLink className="app-link" route={appPaths.thread(pending.threadId)} placement="beside">{t("sources.document.presentation.openThread")}</WorkspaceLink>
          </>
        )}
      </p>
      {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} compact={true} /> : null}
      {showsPage ? <PresentationFrame key={pageKey(page)} page={page} results={results} /> : ownView}
    </div>
  );
}
