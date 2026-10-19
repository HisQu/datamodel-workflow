import { useTranslation } from "react-i18next";
import StatusMessage from "../ui/feedback/StatusMessage";
import { milestoneOf, type PlannedFeature } from "./plannedFeatures";

interface ComingInMilestoneProps {
  feature: PlannedFeature;
  /** One line, for sidebars and small panes. */
  compact?: boolean;
  className?: string;
}

/**
 * The state of a view whose data the v2 server does not serve yet. Says which milestone
 * brings it and what it will do. Never shows placeholder data.
 */
export default function ComingInMilestone({ feature, compact = false, className }: ComingInMilestoneProps) {
  const { t } = useTranslation();
  const milestone = milestoneOf(feature);
  const title = t("milestones.comingIn", { milestone });

  if (compact) {
    return (
      <p className={className ?? "app-text-muted px-2 py-3 text-xs"}>
        <span className="font-semibold">{title}.</span> {t(`milestones.features.${feature}.summary`)}
      </p>
    );
  }

  return (
    <StatusMessage tone="info" title={title} className={className}>
      <p>{t(`milestones.features.${feature}.summary`)}</p>
      <p className="mt-2">{t(`milestones.features.${feature}.details`)}</p>
    </StatusMessage>
  );
}
