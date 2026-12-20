import { useState } from "react";
import { useTranslation } from "react-i18next";
import AppButton from "../../../ui/buttons/AppButton";
import AttachConnectorDialog from "./AttachConnectorDialog";

/** Says so before the path is asked for, with the hosting line's own Change, as a failed step's line offers it; the path typed stays. */
export default function WorkspaceAccessLine({ closedOn }: { closedOn: string }) {
  const { t } = useTranslation();
  const [changing, setChanging] = useState(false);
  return (
    <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs">
      <span className="app-status-text-warning">{t("threads.humanStep.workspaceClosed", { pc: closedOn })}</span>
      <AppButton
        variant="secondary"
        size="xs"
        onClick={() => {
          setChanging(true);
        }}
      >
        {t("threads.header.change")}
      </AppButton>
      {changing ? (
        <AttachConnectorDialog
          onClose={() => {
            setChanging(false);
          }}
        />
      ) : null}
    </div>
  );
}
