import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { formatDateTime } from "../../../../shared/formatting/dateTimes";
import { appPaths } from "../../../../shared/routing/appPaths";
import PresentationFrame from "./PresentationFrame";
import type { Presentation } from "./presentationWorkflow";

/**
 * How the project shows its documents with what was added to them (F84 K-07, D-07): the
 * newest page its presentation Workflow rendered, with its date and its Thread, in DMW's
 * design (H-11). It is rendered in a Thread of that Workflow: the run binds the hosted
 * source the Workflow reads, which a start from here cannot bind yet, so this page offers no
 * Render of its own.
 */
export default function DocumentPresentation({ presentation }: { presentation: Presentation }) {
  const { t, i18n } = useTranslation();
  const { page, version } = presentation;
  if (page === null) return null;
  return (
    <div className="space-y-2">
      <p className="flex flex-wrap items-center gap-2 text-xs">
        <span className="app-text-muted">{t("sources.document.presentation.rendered", { when: formatDateTime(page.recordedAt, i18n.language) })}</span>
        <Link className="app-link" to={appPaths.thread(page.threadId, page.entryNumber)}>{t("sources.document.presentation.openThread")}</Link>
      </p>
      <PresentationFrame page={page} commit={version.slice(version.indexOf("@") + 1)} />
    </div>
  );
}
