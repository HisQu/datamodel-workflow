import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { useBlocker } from "react-router";
import AppButton from "../../../ui/buttons/AppButton";
import ModalShell from "../../../ui/overlays/ModalShell";

/**
 * Closing a form with changes asks before dropping them (AU-3): leaving the page in the
 * app opens a dialog, closing or reloading the tab the browser's own question. Render one
 * per page: a router takes one blocker at a time, so a form shown inside another leaves
 * the guarding to the outer one.
 */
export default function UnsavedDraftGuard({ changed }: { changed: boolean }) {
  const { t } = useTranslation();
  const blocker = useBlocker(({ currentLocation, nextLocation }) => changed && currentLocation.pathname !== nextLocation.pathname);

  useEffect(() => {
    if (!changed) {
      return undefined;
    }
    const warn = (event: BeforeUnloadEvent) => {
      event.preventDefault();
    };
    window.addEventListener("beforeunload", warn);
    return () => {
      window.removeEventListener("beforeunload", warn);
    };
  }, [changed]);

  if (blocker.state !== "blocked") {
    return null;
  }
  return (
    <ModalShell
      title={t("authoring.unsaved.title")}
      onClose={() => { blocker.reset(); }}
      size="md"
      footer={
        <div className="flex justify-end gap-2">
          <AppButton variant="secondary" size="sm" onClick={() => { blocker.reset(); }}>{t("authoring.unsaved.keep")}</AppButton>
          <AppButton variant="danger" size="sm" onClick={() => { blocker.proceed(); }}>{t("authoring.unsaved.drop")}</AppButton>
        </div>
      }
    >
      <p className="text-sm">{t("authoring.unsaved.body")}</p>
    </ModalShell>
  );
}
