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
export default function ContentVersionName({ projectId, reference: requested }: { projectId: string; reference: string }) {
  const { t, i18n } = useTranslation();
  const requestedCommit = parseCollectionVersionRef(requested)?.commit ?? requested;
  const load = useCallback((signal: AbortSignal) => listContentVersions(projectId, signal, requestedCommit), [projectId, requestedCommit]);
  const { state } = useLoad(load);
  // Release requests carry a bare commit; the listing owns its exact collection reference.
  const version = state.status === "loaded" ? state.value.find((entry) => entry.reference === requested || entry.commit === requested) : undefined;
  const reference = version?.reference ?? (parseCollectionVersionRef(requested) === null ? null : requested);
  const labels = useVersionLabels(projectId, { itemVersions: [], collectionVersions: reference === null ? [] : [reference] });
  const label = labelOf(labels, reference);
  const name = version === undefined ? label?.version ?? t("versions.unlabelled") : modelVersionName(label, version, i18n.resolvedLanguage);
  const exact = parseCollectionVersionRef(reference ?? "");
  return exact === null ? <span title={requested}>{name}</span> : <Link to={appPaths.ontology({ version: exact.commit })} title={reference ?? requested} className="app-link underline">{name}</Link>;
}
