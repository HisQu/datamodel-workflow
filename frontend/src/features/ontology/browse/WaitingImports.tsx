import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { listWaitingImports } from "../../../api/content/ontologyApi";
import { WorkspaceLink } from "../../../shell/workspace";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import StatusMessage from "../../../ui/feedback/StatusMessage";

/**
 * The imports that wait for review, each a link to its review, newest first: the page that starts an import leads to the
 * one to merge (16 Dec 19:51/19:54: "where is that? We have the old run open still"; "Just from the datamodel page
 * alone how to do that"). Nothing while none waits or the list cannot be read; the check below still works.
 */
export default function WaitingImports({ projectId }: { readonly projectId: string }) {
  const { t, i18n } = useTranslation();
  const { state } = useLoad(useCallback((signal: AbortSignal) => listWaitingImports(projectId, signal), [projectId]));
  if (state.status !== "loaded" || state.value.length === 0) return null;
  return (
    <StatusMessage tone="info" className="max-w-prose text-xs">
      <p>{t("ontologyViewer.upstream.waiting")}</p>
      <ul className="list-disc pl-5">
        {state.value.map((waiting) => (
          <li key={waiting.changeSetId}>
            <WorkspaceLink route={appPaths.review(waiting.changeSetId)} className="app-link underline">
              {waiting.title}
            </WorkspaceLink>
            {" · "}
            {t("ontologyViewer.upstream.waitingOpened", {
              when: formatTimeAgo(waiting.openedAt, i18n.resolvedLanguage),
            })}
            {waiting.state === "sent_back" ? (
              <>
                {" · "}
                {t("ontologyViewer.upstream.waitingSentBack")}
              </>
            ) : null}
          </li>
        ))}
      </ul>
    </StatusMessage>
  );
}
