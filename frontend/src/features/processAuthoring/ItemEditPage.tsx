import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router";
import { readAuthoredItem } from "../../api/content/authoring/processAuthoringApi";
import { appPaths } from "../../shared/routing/appPaths";
import { useLoad } from "../../shared/loading/useLoad";
import ArtifactForm from "./artifacts/ArtifactForm";
import AuthoringPage from "./AuthoringPage";
import CapabilityOverridesForm from "./capabilities/CapabilityOverridesForm";
import LabelListForm from "./labelLists/LabelListForm";
import StepForm from "./steps/StepForm";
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
  const content = item.content;
  if (content?.kind === "step") {
    return (
      <AuthoringPage key={item.reference} tab="steps" title={t("authoring.step.editPageTitle", { name: item.name })} intro={t("authoring.step.intro")}>
        {(projectId, options) => <StepForm projectId={projectId} options={options} base={{ reference: item.reference, itemId: item.itemId, definition: content.definition }} />}
      </AuthoringPage>
    );
  }
  if (content?.kind === "label_list") {
    return (
      <AuthoringPage key={item.reference} tab="labelLists" title={t("authoring.labelList.editPageTitle", { name: item.name })} intro={t("authoring.labelList.intro")}>
        {(projectId) => <LabelListForm projectId={projectId} base={{ reference: item.reference, itemId: item.itemId, content: content.definition }} />}
      </AuthoringPage>
    );
  }
  if (content?.kind === "artifact") {
    return (
      <AuthoringPage key={item.reference} tab="artifacts" title={t("authoring.artifact.editPageTitle", { name: item.name })} intro={t("authoring.artifact.intro")}>
        {(projectId, options) => <ArtifactForm projectId={projectId} options={options} base={{ reference: item.reference, itemId: item.itemId, content: content.definition }} />}
      </AuthoringPage>
    );
  }
  if (content?.kind === "capability_overrides") {
    return (
      <AuthoringPage key={item.reference} tab="capabilities" title={t("authoring.capabilities.editPageTitle", { name: item.name })} intro={t("authoring.capabilities.intro")}>
        {(projectId) => (
          <CapabilityOverridesForm projectId={projectId} base={{ reference: item.reference, itemId: item.itemId, content: content.definition }} initial={content.definition} />
        )}
      </AuthoringPage>
    );
  }
  return (
    <div className="mx-auto max-w-3xl space-y-2 py-6 text-sm">
      <h2 className="app-title text-xl font-bold">{item.name}</h2>
      <p>{t(content?.kind === "workflow" ? "authoring.edit.inGraph" : "authoring.edit.withAgent")}</p>
      <Link to={content?.kind === "workflow" ? appPaths.workflow(item.reference) : appPaths.item(item.reference)} className="app-link underline">
        {t(content?.kind === "workflow" ? "authoring.edit.openWorkflow" : "authoring.edit.openItem")}
      </Link>
    </div>
  );
}
