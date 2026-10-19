import { useTranslation } from "react-i18next";
import type { AppSectionId } from "../layout/appSections";
import ComingInMilestone from "./ComingInMilestone";
import type { PlannedFeature } from "./plannedFeatures";

interface PlannedSectionPageProps {
  section: AppSectionId;
  feature: PlannedFeature;
}

/**
 * A section whose views arrive with a later milestone, at its own route so that links to it
 * are stable from the start. It shows no list and no example data, only what is coming.
 */
export default function PlannedSectionPage({ section, feature }: PlannedSectionPageProps) {
  const { t } = useTranslation();

  return (
    <div className="max-w-2xl space-y-4 p-4">
      <h2 className="app-title text-xl font-bold">{t(`sections.${section}`)}</h2>
      <ComingInMilestone feature={feature} />
    </div>
  );
}
