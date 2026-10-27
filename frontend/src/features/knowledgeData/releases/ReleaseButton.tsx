import { useState } from "react";
import { useTranslation } from "react-i18next";
import AppButton from "../../../ui/buttons/AppButton";
import { notifyReleasesChanged } from "./releaseChanges";
import ReleaseDialog from "./ReleaseDialog";

/** "Release…" (K-12, F2): at the top right of the Data model page, and in a project's
 * settings under Export (F11), for those who may make releases (`RELEASE_ACTION`, F17). */
export default function ReleaseButton({ projectId, canRelease }: { projectId: string; canRelease: boolean }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  if (!canRelease) return null;
  return (
    <>
      <AppButton variant="primary" size="sm" onClick={() => { setOpen(true); }}>
        {t("data.release.button")}
      </AppButton>
      {open ? <ReleaseDialog projectId={projectId} onClose={() => { setOpen(false); }} onReleased={notifyReleasesChanged} /> : null}
    </>
  );
}
