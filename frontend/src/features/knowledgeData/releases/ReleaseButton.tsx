import { useTranslation } from "react-i18next";
import AppButton from "../../../ui/buttons/AppButton";
import { useHerePath, useThreadPreparation } from "../../threads/prepare";

/** "Release…" (K-12, F2): at the top right of the Data model page, and in a project's
 * settings under Export (F11), for those who may make releases (`RELEASE_ACTION`, F17). It
 * opens the Thread view in preparation for the release Workflow beside this page (Johannes,
 * 27 Oct: release is a Thread step). */
export default function ReleaseButton({ projectId, canRelease }: { projectId: string; canRelease: boolean }) {
  const { t } = useTranslation();
  const preparation = useThreadPreparation();
  const here = useHerePath();
  if (!canRelease) return null;
  return (
    <AppButton variant="primary" size="sm" onClick={() => { preparation.prepare({ kind: "release", projectId, returnTo: here }); }}>
      {t("data.release.button")}
    </AppButton>
  );
}
