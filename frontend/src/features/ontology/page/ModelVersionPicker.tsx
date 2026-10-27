import { useTranslation } from "react-i18next";
import { useLocation, useNavigate } from "react-router";
import type { ContentVersion } from "../../../api/content/workflowsApi";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { shortReference } from "../../../shared/references/shortReferences";
import VersionSelector from "../../../ui/controls/VersionSelector";
import { resolveModelVersion, versionName } from "../modelVersions";
import { dataModelTabPath, type VersionedTab } from "./dataModelTabs";

interface ModelVersionPickerProps {
  tab: VersionedTab;
  /** Newest first. */
  versions: readonly ContentVersion[];
  chosenVersion: string | null;
}

/** The header's model version picker, as GitHub's branch picker above the content: it applies
 * to Model and Checks, and every choice pins an exact version in the address (NFR-16). */
export default function ModelVersionPicker({ tab, versions, chosenVersion }: ModelVersionPickerProps) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const { search } = useLocation();
  const resolved = resolveModelVersion(versions, chosenVersion);
  if (resolved === null) return null;
  const label = (version: ContentVersion, index: number) =>
    `${versionName(version.message)} (${formatDateTime(version.committedAt, i18n.language)})${index === 0 ? ` · ${t("ontologyViewer.latestVersion")}` : ""}`;
  return (
    <div className="w-full max-w-md">
      <VersionSelector
        id="data-model-version"
        label={t("ontologyViewer.version")}
        value={resolved.commit}
        options={[
          ...versions.map((version, index) => ({ value: version.commit, label: label(version, index) })),
          // A pinned version older than the listed page stays choosable.
          ...(resolved.listed === undefined ? [{ value: resolved.commit, label: shortReference("gitObject", resolved.commit) }] : []),
        ]}
        onChange={(version) => {
          // Model keeps its view (display, pane, module); a term of another version may not exist.
          if (version !== "") void navigate(`${dataModelTabPath(tab, version)}${tab === "model" ? search : ""}`);
        }}
        placeholder={t("ontologyViewer.chooseVersion")}
      />
    </div>
  );
}
