import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { appPaths } from "../../../app/appPaths";
import { useProjects } from "../../../projects/projectContext";
import { ReviewList } from "./ReviewsIndexPage";

/** The Reviews section's sidebar: the change sets waiting for the user's decision. */
export default function ReviewsSidebar() {
  const { t } = useTranslation();
  const projectId = useProjects().selectedProjectId;
  if (projectId === null) {
    return <p className="app-text-muted px-4 py-3 text-xs">{t("threads.list.chooseProject")}</p>;
  }
  return (
    <div>
      <p className="app-text-muted px-4 pt-3 text-xs font-semibold">{t("reviews.index.views.to_review")}</p>
      <ReviewList
        projectId={projectId}
        view="to_review"
        compact={true}
        emptyAction={
          <Link to={appPaths.reviews()} className="app-link underline">
            {t("reviews.index.seeOpen")}
          </Link>
        }
      />
    </div>
  );
}
