import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router";
import { readAuthoredItem } from "../../api/content/authoring/processAuthoringApi";
import { appPaths } from "../../shared/routing/appPaths";
import { useLoad } from "../../shared/loading/useLoad";
import AuthoringPage from "./AuthoringPage";
import ItemEditForm from "./ItemEditForm";
import { EDIT_FORMS, hasEditForm } from "./itemEditForms";
import LoadStatus from "../../ui/feedback/LoadStatus";

/**
 * `/items/<item id>@<version>/edit`: a draft of the next version of a step, artifact,
 * label list or capability overrides, starting from this version (AU-5 "Edit"). Workflows are edited in
 * their graph; other kinds through the agent.
 */
export default function ItemEditPage() {
  const { t } = useTranslation();
  const { itemReference = "" } = useParams();
  const load = useCallback((signal: AbortSignal) => readAuthoredItem(itemReference, signal), [itemReference]);
  const { state, reload } = useLoad(load);
  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("common.loading")} loadingClassName="py-10" onRetry={reload} failedClassName="py-6" />;
  const item = state.value;
  const kind = item.content?.kind;
  if (hasEditForm(kind)) {
    const { tab, texts } = EDIT_FORMS[kind];
    return (
      <AuthoringPage key={item.reference} tab={tab} title={t(`${texts}.editPageTitle`, { name: item.name })} intro={t(`${texts}.intro`)}>
        {(projectId, options) => <ItemEditForm item={item} projectId={projectId} options={options} />}
      </AuthoringPage>
    );
  }
  return (
    <div className="mx-auto max-w-3xl space-y-2 py-6 text-sm">
      <h2 className="app-title text-xl font-bold">{item.name}</h2>
      <p>{t(kind === "workflow" ? "authoring.edit.inGraph" : "authoring.edit.withAgent")}</p>
      <Link to={kind === "workflow" ? appPaths.workflow(item.reference) : appPaths.item(item.reference)} className="app-link underline">
        {t(kind === "workflow" ? "authoring.edit.openWorkflow" : "authoring.edit.openItem")}
      </Link>
    </div>
  );
}
