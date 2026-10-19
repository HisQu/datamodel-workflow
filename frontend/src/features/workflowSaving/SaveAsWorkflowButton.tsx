import { useState } from "react";
import { useTranslation } from "react-i18next";
import { chosenProjectPermits, useProjects } from "../../projects/projectContext";
import AppButton from "../../ui/buttons/AppButton";
import SaveAsWorkflowDialog from "./SaveAsWorkflowDialog";

/** "Save as Workflow" on a Thread page, for members who may propose changes. */
export default function SaveAsWorkflowButton({ threadId }: { threadId: string }) {
  const { t } = useTranslation();
  const projects = useProjects();
  const [open, setOpen] = useState(false);
  if (!chosenProjectPermits(projects, "propose_change")) {
    return null;
  }
  return (
    <>
      <AppButton variant="secondary" size="sm" onClick={() => { setOpen(true); }}>
        {t("workflowSaving.open")}
      </AppButton>
      {open ? <SaveAsWorkflowDialog threadId={threadId} onClose={() => { setOpen(false); }} /> : null}
    </>
  );
}
