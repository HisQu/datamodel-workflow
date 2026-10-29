import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { WorkflowListing } from "../../../../api/content/workflowsApi";
import ErrorNotice from "../../../../errors/ErrorNotice";
import AppButton from "../../../../ui/buttons/AppButton";
import { mayRunStep } from "../currentStep/stepRunPermission";
import { useThreadContext } from "../threadPageContext";
import { useSwitchOptions } from "./useWorkflowSwitch";
import WorkflowSwitch from "./WorkflowSwitch";

interface WorkflowAttachProps {
  /** The content version's Workflows; `null` while they load. */
  listing: WorkflowListing | null;
  lastEntryNumber: number;
}

/**
 * A free Thread's way to a Workflow: the same switch as at any step (F126), from no Workflow,
 * so the Workflows offered are those its bindings fit. Only its host sees it.
 */
export default function WorkflowAttach({ listing, lastEntryNumber }: WorkflowAttachProps) {
  const { t } = useTranslation();
  const { threadId, overview, viewerIsHost, mayWrite } = useThreadContext();
  const [open, setOpen] = useState(false);
  const options = useSwitchOptions(threadId, open ? "open" : null);
  if (!viewerIsHost || !mayRunStep(mayWrite, overview.state, null)) return null;
  if (!open) {
    return (
      <div className="flex justify-end">
        <AppButton variant="secondary" size="xs" onClick={() => { setOpen(true); }}>{t("threads.switch.attach")}</AppButton>
      </div>
    );
  }
  return (
    <section aria-label={t("threads.switch.attach")} className="app-card space-y-2 p-3">
      {options.options === null ? (
        options.error === null ? <p className="app-text-muted text-xs">{t("threads.prepare.run.loadingWorkflows")}</p> : <ErrorNotice error={options.error} compact={true} />
      ) : (
        <WorkflowSwitch options={options.options} listing={listing} lastEntryNumber={lastEntryNumber} onClose={() => { setOpen(false); }} />
      )}
    </section>
  );
}
