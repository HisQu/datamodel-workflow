import { useTranslation } from "react-i18next";
import { useDataModel } from "../../ontology/page/dataModelContext";
import ReleaseList from "./ReleaseList";

/** The Data model page's Releases tab (K-12): the project's releases, newest first, each
 * opening its release page. New ones are made with "Release…" in the page's header (F2). */
export default function ReleasesTab() {
  const { t } = useTranslation();
  const { projectId } = useDataModel();
  return (
    <section className="max-w-3xl space-y-2" aria-labelledby="releases">
      <h3 id="releases" className="app-title text-base font-semibold">{t("ontologyViewer.tabs.releases")}</h3>
      <p className="app-text-muted text-sm">{t("data.release.downloadAlways")}</p>
      <ReleaseList projectId={projectId} />
    </section>
  );
}
