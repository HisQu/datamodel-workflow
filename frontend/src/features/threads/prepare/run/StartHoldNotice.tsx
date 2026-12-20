import { useTranslation } from "react-i18next";
import type { StartHold } from "../../../../api/threads/startHoldApi";
import { appPaths } from "../../../../shared/routing/appPaths";
import { WorkspaceLink } from "../../../../shell/workspace";
import AppButton from "../../../../ui/buttons/AppButton";
import StatusMessage from "../../../../ui/feedback/StatusMessage";

/**
 * What holds every new Run in the project, said where a start is prepared, before anyone presses Start (the image
 * review of 25 Nov, E2-V2; V21): its curators' items to change first, or the update's change set to merge, left open
 * for the project's curators, with the way to it. A merge elsewhere ends it: "Check again" reads it afresh.
 */
export default function StartHoldNotice({ hold, onRecheck }: { hold: StartHold; onRecheck: () => void }) {
  const { t } = useTranslation();
  const waitingFor = hold.waitsForCurators
    ? t("threads.prepare.hold.curators", { items: hold.items })
    : t(hold.changeSetId === null ? "threads.prepare.hold.move" : "threads.prepare.hold.moveForCurators");
  return (
    <StatusMessage tone="warning" title={t("threads.prepare.hold.title")}>
      <p>{waitingFor}</p>
      <p className="mt-2 flex flex-wrap items-center gap-3">
        {hold.changeSetId === null ? null : (
          <WorkspaceLink route={appPaths.review(hold.changeSetId)} className="app-link underline">
            {t("threads.prepare.hold.changeSet")}
          </WorkspaceLink>
        )}
        <AppButton variant="secondary" size="sm" onClick={onRecheck}>
          {t("threads.prepare.hold.recheck")}
        </AppButton>
      </p>
    </StatusMessage>
  );
}
