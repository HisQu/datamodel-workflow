import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { formatDateTime } from "../../../../shared/formatting/dateTimes";
import type { DocumentVersionRef } from "../../../../shared/references/contentReferences";
import { appPaths } from "../../../../shared/routing/appPaths";
import AppButton from "../../../../ui/buttons/AppButton";
import EmptyState from "../../../../ui/feedback/EmptyState";
import { useHerePath, useThreadPreparation } from "../../../threads/prepare";
import PresentationFrame from "./PresentationFrame";
import type { Presentation } from "./presentationWorkflow";

/**
 * How the project shows this document with what was added to it (F84 K-07, D-07): the
 * newest page its presentation Workflow rendered, with its date and its Thread, in DMW's
 * design (H-11). "Render…" prepares a run of that Workflow for this document.
 */
export default function DocumentPresentation({ projectId, document, label, presentation }: {
  projectId: string;
  document: DocumentVersionRef;
  label: string;
  presentation: Presentation;
}) {
  const { t, i18n } = useTranslation();
  const preparation = useThreadPreparation();
  const here = useHerePath();
  const { page, version, workflow } = presentation;
  const render = () => {
    preparation.prepare({ kind: "run", projectId, workflow: workflow.reference, entries: [{ document, label }], contentVersion: version, returnTo: here });
  };
  return (
    <div className="space-y-2">
      <p className="flex flex-wrap items-center gap-2 text-xs">
        {page === null ? <EmptyState>{t("sources.document.presentation.none")}</EmptyState> : (
          <>
            <span className="app-text-muted">{t("sources.document.presentation.rendered", { when: formatDateTime(page.recordedAt, i18n.language) })}</span>
            <Link className="app-link" to={appPaths.thread(page.threadId, page.entryNumber)}>{t("sources.document.presentation.openThread")}</Link>
          </>
        )}
        <AppButton variant="secondary" size="sm" onClick={render}>{t("sources.document.presentation.render")}</AppButton>
      </p>
      {page === null ? null : <PresentationFrame page={page} commit={version.slice(version.indexOf("@") + 1)} />}
    </div>
  );
}
