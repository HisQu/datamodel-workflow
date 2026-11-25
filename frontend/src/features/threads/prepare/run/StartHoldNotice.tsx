import { useTranslation } from "react-i18next";
import type { StartHold } from "../../../../api/threads/startHoldApi";
import { appPaths } from "../../../../shared/routing/appPaths";
import { WorkspaceLink } from "../../../../shell/workspace";
import StatusMessage from "../../../../ui/feedback/StatusMessage";

/**
 * What holds every new Run in the project, said where a start is prepared, before anyone presses Start (the image
 * review of 25 Nov, E2-V2; V21): its curators' items to change first, or the update's change set to merge, with the
 * way to it. Its review says who may merge it.
 */
export default function StartHoldNotice({ hold }: { hold: StartHold }) {
  const { t } = useTranslation();
  return (
    <StatusMessage tone="warning" title={t("threads.prepare.hold.title")}>
      <p>{hold.waitsForCurators ? t("threads.prepare.hold.curators", { items: hold.items }) : t("threads.prepare.hold.move")}</p>
      {hold.changeSetId === null ? null : (
        <p className="mt-2"><WorkspaceLink route={appPaths.review(hold.changeSetId)} className="app-link underline">{t("threads.prepare.hold.changeSet")}</WorkspaceLink></p>
      )}
    </StatusMessage>
  );
}
