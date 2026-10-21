import { useTranslation } from "react-i18next";
import AppButton from "../../../ui/buttons/AppButton";
import CopyReference from "../../../ui/content/CopyReference";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import type { ToolApproval } from "./toolApproval";

interface ToolApprovalNoticeProps {
  approval: ToolApproval;
  /** Runs the step again; `null` when the viewer can't now. */
  onRetry: (() => void) | null;
}

/** One command to type on the host's PC, with a button that copies it. */
function Command({ text }: { text: string }) {
  const { t } = useTranslation();
  return (
    <div className="app-code-panel mt-1 flex items-center gap-2 px-2 py-1">
      <code className="min-w-0 flex-1 break-all text-xs">{text}</code>
      <CopyReference value={text} label={t("threads.toolApproval.copyCommand")} />
    </div>
  );
}

/**
 * A step that did not run because its tool version waits for the PC owner's approval
 * (web-app.md WA-3): which version, that only the owner approves it, on that PC, how, and
 * then retry. The app cannot approve it, and does not offer to.
 */
export default function ToolApprovalNotice({ approval, onRetry }: ToolApprovalNoticeProps) {
  const { t } = useTranslation();
  return (
    <div role="alert">
      <StatusMessage tone="warning" title={t("threads.toolApproval.title", { tool: approval.toolName })}>
        <p>{t("threads.toolApproval.message")}</p>
        <p className="mt-2 flex flex-wrap items-center gap-1 text-xs">
          {t("threads.toolApproval.version", { tool: approval.toolName, version: approval.shortVersion })}
          <CopyReference value={approval.toolReference} label={t("threads.toolApproval.copyVersion")} />
        </p>
        <p className="mt-3 text-xs font-semibold">{t("threads.toolApproval.inCheckout")}</p>
        <Command text={approval.approveCommand} />
        <p className="mt-2 text-xs">{t("threads.toolApproval.withoutJust")}</p>
        <Command text={approval.connectorCommand} />
        <p className="mt-3 text-xs">{t("threads.toolApproval.answer")}</p>
        {onRetry === null ? (
          <p className="app-text-muted mt-2 text-xs">{t("threads.toolApproval.retryByHost")}</p>
        ) : (
          <AppButton type="button" variant="secondary" size="sm" className="mt-3" onClick={onRetry}>
            {t("threads.toolApproval.retry")}
          </AppButton>
        )}
      </StatusMessage>
    </div>
  );
}
