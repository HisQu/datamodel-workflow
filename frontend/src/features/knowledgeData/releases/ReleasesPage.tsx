import { useTranslation } from "react-i18next";
import { useDataModel } from "../../ontology/page/dataModelContext";
import ReleaseList from "./ReleaseList";

/** The Data model's Releases page, opened from its header (K-12, F77): the project's
 * releases, newest first, each opening its release page. New ones are made with "Release…"
 * in the page's header (F2). */
export default function ReleasesPage() {
  const { t } = useTranslation();
  const { projectId } = useDataModel();
  return (
    <section className="max-w-3xl space-y-2" aria-label={t("ontologyViewer.pages.releases")}>
      <p className="app-text-muted text-sm">{t("data.release.downloadAlways")}</p>
      <ReleaseList projectId={projectId} />
    </section>
  );
}
