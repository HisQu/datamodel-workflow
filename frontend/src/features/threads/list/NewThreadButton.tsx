import { PlusIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import AppButton from "../../../ui/buttons/AppButton";
import { useNewThread } from "../prepare";
import NewThreadBlocked, { CoreReadOnlyReason } from "./NewThreadBlocked";

/**
 * New Run in the chosen project, where any page offers one: the Runs sidebar's, and a page
 * whose next step is a Run (the empty Data model, REV-07). The Run preparation chooses the
 * Workflow (WA-11). Never hidden without saying why (F107, P-B): where it can't start, it stays
 * and says so; a missing permission locks it and opens what would open it (GS-8).
 */
export default function NewThreadButton({ projectId, fullWidth = false }: { projectId: string; fullWidth?: boolean }) {
  const { t } = useTranslation();
  const newThread = useNewThread(projectId);
  if (newThread.status === "checking") return null;
  if (newThread.status === "failed") return <NewThreadBlocked status="failed" decision={newThread.decision} />;
  return (
    <AppButton
      variant="primary"
      size="sm"
      fullWidth={fullWidth}
      onClick={newThread.start}
      requires={newThread.status === "notPermitted" ? newThread.decision : undefined}
      unavailable={newThread.status === "coreReadOnly" ? <CoreReadOnlyReason /> : undefined}
    >
      <PlusIcon className="h-4 w-4" aria-hidden="true" />
      {t("threads.prepare.run.newThread")}
    </AppButton>
  );
}
