import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { listContentVersions } from "../../../api/content/workflowsApi";
import { useLoad } from "../../../shared/loading/useLoad";
import { parseCollectionVersionRef } from "../../../shared/references/contentReferences";
import { appPaths } from "../../../shared/routing/appPaths";
import { labelOf, useVersionLabels } from "./useVersionLabels";
import { modelVersionName } from "./versionChoiceText";

/** F77: model versions use their release number, or their commit date before release. */
export default function ContentVersionName({ projectId, reference }: { projectId: string; reference: string }) {
  const { t, i18n } = useTranslation();
  const labels = useVersionLabels(projectId, { itemVersions: [], collectionVersions: [reference] });
  const load = useCallback((signal: AbortSignal) => listContentVersions(projectId, signal), [projectId]);
  const { state } = useLoad(load);
  const label = labelOf(labels, reference);
  const version = state.status === "loaded" ? state.value.find((entry) => entry.reference === reference) : undefined;
  const name = version === undefined ? label?.version ?? t("versions.unlabelled") : modelVersionName(label, version, i18n.resolvedLanguage);
  const exact = parseCollectionVersionRef(reference);
  return exact === null ? <span title={reference}>{name}</span> : <Link to={appPaths.ontology({ version: exact.commit })} title={reference} className="app-link underline">{name}</Link>;
}
