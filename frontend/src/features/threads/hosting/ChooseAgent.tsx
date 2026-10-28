import { useState } from "react";
import { useTranslation } from "react-i18next";
import AppButton from "../../../ui/buttons/AppButton";
import { useThreadContext } from "../page/threadPageContext";
import AttachConnectorDialog from "./AttachConnectorDialog";

/**
 * No agent chosen for the Thread yet (F67): its host chooses one in the hosting form, which
 * also leads to connecting a PC; anyone else reads whose choice it is.
 */
export default function ChooseAgent() {
  const { t } = useTranslation();
  const { overview, viewerIsHost, nameOf } = useThreadContext();
  const [choosing, setChoosing] = useState(false);
  if (!viewerIsHost) {
    return <span>{t("threads.composer.hostChoosesAgent", { name: nameOf(overview.host) })}</span>;
  }
  return (
    <>
      <AppButton variant="primary" size="xs" onClick={() => { setChoosing(true); }}>{t("threads.composer.chooseAgent")}</AppButton>
      {choosing ? <AttachConnectorDialog lastEntryNumber={overview.lastEntryNumber} onClose={() => { setChoosing(false); }} /> : null}
    </>
  );
}
