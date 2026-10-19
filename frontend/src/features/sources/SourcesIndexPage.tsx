import { useTranslation } from "react-i18next";
import ComingInMilestone from "../../milestones/ComingInMilestone";

/** `/sources` with no document open: says what to do next (UX-3). */
export default function SourcesIndexPage() {
  const { t } = useTranslation();

  return (
    <div className="max-w-2xl space-y-4 p-4">
      <h2 className="app-title text-xl font-bold">{t("sections.sources")}</h2>
      <p className="app-text-muted text-sm">{t("sources.index.intro")}</p>
      <ComingInMilestone feature="sourceDocuments" />
    </div>
  );
}
