import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { newClientKey } from "../../../../api/threads/threadsApi";
import ErrorNotice from "../../../../errors/ErrorNotice";
import { formatDateTime } from "../../../../shared/formatting/dateTimes";
import { appPaths } from "../../../../shared/routing/appPaths";
import { useSubmission } from "../../../../shared/state/useSubmission";
import { useWorkspace } from "../../../../shell/workspace";
import AppButton from "../../../../ui/buttons/AppButton";
import { runOnOwnConnector } from "../../../threads/hosting/automaticHosting";
import { startPresentation } from "../../../threads/prepare/startCommands";
import PresentationFrame from "./PresentationFrame";
import type { Presentation } from "./presentationWorkflow";

interface DocumentPresentationProps {
  readonly projectId: string;
  /** The document version shown, `<item id>@<blob>`. */
  readonly document: string;
  readonly presentation: Presentation;
  /** The document's results, so a statement on the page opens its own. */
  readonly results: readonly { readonly source: string; readonly iri: string }[];
}

/**
 * How the project shows the document with what was added to it (F84 K-07, D-07): the newest
 * page its presentation Workflow rendered of the document, with its date and its Thread, in
 * DMW's design (H-11). Render starts a run of that Workflow about this document version,
 * bound to the hosted source it reads, runs it on the person's own connector and opens its
 * Thread beside; an acceptance renders the page again on its own.
 */
export default function DocumentPresentation({ projectId, document, presentation, results }: DocumentPresentationProps) {
  const { t, i18n } = useTranslation();
  const workspace = useWorkspace();
  const submission = useSubmission();
  const [requestKey, setRequestKey] = useState(newClientKey);
  const { page } = presentation;
  const render = () => {
    submission.submit(async () => {
      const thread = await startPresentation(projectId, document, requestKey);
      setRequestKey(newClientKey());
      // Runs on the person's own connector, as a start from the Thread view does (review S1).
      await runOnOwnConnector(thread.threadId);
      workspace.open(appPaths.thread(thread.threadId), { placement: "beside" });
    });
  };
  return (
    <div className="space-y-2">
      <p className="flex flex-wrap items-center gap-2 text-xs">
        {page === null ? null : (
          <>
            <span className="app-text-muted">{t("sources.document.presentation.rendered", { when: formatDateTime(page.recordedAt, i18n.language) })}</span>
            <Link className="app-link" to={appPaths.thread(page.threadId, page.entryNumber)}>{t("sources.document.presentation.openThread")}</Link>
          </>
        )}
        <AppButton size="sm" disabled={submission.state.status === "submitting"} onClick={render}>
          {t("sources.document.presentation.render")}
        </AppButton>
      </p>
      {submission.state.status === "failed" ? <ErrorNotice error={submission.state.error} compact={true} /> : null}
      {page === null ? null : <PresentationFrame page={page} results={results} />}
    </div>
  );
}
