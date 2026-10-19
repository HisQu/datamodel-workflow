import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router";
import { getItemVersion } from "../../api/content/itemsApi";
import ErrorNotice from "../../errors/ErrorNotice";
import { useProjects } from "../../projects/projectContext";
import { useLoad } from "../../shared/loading/useLoad";
import LoadingIndicator from "../../ui/feedback/LoadingIndicator";
import DiscussionPanel from "../discussion/DiscussionPanel";

/**
 * `/items/<item id>@<version>`: any project item at one exact version (NFR-16), with its
 * comments and issues (FR-VERSION-6). Reviews link here for connected items.
 */
export default function ItemPage() {
  const { t } = useTranslation();
  const { itemReference = "" } = useParams();
  const projectId = useProjects().selectedProjectId;
  const load = useCallback((signal: AbortSignal) => getItemVersion(itemReference, signal), [itemReference]);
  const { state, reload } = useLoad(load);
  if (state.status === "loading") {
    return <LoadingIndicator label={t("common.loading")} className="py-10" />;
  }
  if (state.status === "failed") {
    return <ErrorNotice error={state.error} onRetry={reload} />;
  }
  const item = state.value;
  return (
    <div className="mx-auto max-w-5xl space-y-4 py-4">
      <header className="space-y-1">
        <p className="app-chip inline-block px-1.5 py-0.5 text-xs">{t(`reviews.kinds.${item.kind}`)}</p>
        <h2 className="app-title text-xl font-bold">{item.name}</h2>
        <p className="app-text-muted font-mono text-xs">{item.reference}</p>
      </header>
      <pre className="app-code-panel max-h-[60vh] overflow-auto rounded p-3 text-xs">{item.text}</pre>
      {projectId !== null ? (
        <section className="app-card space-y-2 p-3">
          <h3 className="app-title text-base font-semibold">{t("discussion.title")}</h3>
          <DiscussionPanel projectId={projectId} subject={{ kind: "item", value: item.itemId }} />
        </section>
      ) : null}
    </div>
  );
}
