import { useTranslation } from "react-i18next";
import AppButton from "../../../ui/buttons/AppButton";
import CopyReference from "../../../ui/content/CopyReference";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import { shortReference } from "../../../shared/references/shortReferences";
import type { ToolApproval } from "./toolApproval";
import { useApprovalTarget } from "./useApprovalPage";
import ButtonLink from "../../../ui/buttons/ButtonLink";

interface ToolApprovalNoticeProps {
  approval: ToolApproval;
  /** Brings the failed step into view, which runs it again (OW-08); `null` once it isn't failed. */
  onReturnToStep: (() => void) | null;
  /** The Thread's connector, when the viewer hosts it: its approval page is offered. */
  hostConnectorId: string | null;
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
 * (web-app.md WA-3): which version, that only the owner approves it, on which PC, how, and
 * then back to the failed step, which runs it again (OW-08). The host's PC is named; the
 * connector's own approval page is linked only when no other PC's app could answer the link
 * (OW-06). The web app cannot approve it, and does not offer to.
 */
export default function ToolApprovalNotice({ approval, onReturnToStep, hostConnectorId }: ToolApprovalNoticeProps) {
  const { t } = useTranslation();
  const target = useApprovalTarget(hostConnectorId);
  return (
    <div role="alert">
      <StatusMessage tone="warning" title={t("threads.toolApproval.title", { tool: approval.toolName })}>
        <p>{t("threads.toolApproval.message")}</p>
        {target === null ? null : target.link === null ? (
          <p className="mt-3 text-xs font-semibold">{t("threads.toolApproval.openOnPc", { pc: target.pc })}</p>
        ) : (
          <p className="mt-3 flex flex-wrap items-center gap-2 text-xs">
            <ButtonLink href={target.link} variant="primary">
              {t("threads.toolApproval.approveOn", { pc: target.pc })}
            </ButtonLink>
            <span>{t("threads.toolApproval.pageHint")}</span>
          </p>
        )}
        <p className="mt-2 flex flex-wrap items-center gap-1 text-xs">
          {t("threads.toolApproval.version", { tool: approval.toolName, version: shortReference("version", approval.toolReference) })}
          <CopyReference value={approval.toolReference} label={t("threads.toolApproval.copyVersion")} />
        </p>
        <p className="mt-3 text-xs font-semibold">{t("threads.toolApproval.inTerminal")}</p>
        <Command text={approval.connectorCommand} />
        <p className="mt-2 text-xs">{t("threads.toolApproval.withConfig")}</p>
        <p className="mt-2 text-xs">{t("threads.toolApproval.inCheckout")}</p>
        <Command text={approval.approveCommand} />
        <p className="mt-3 text-xs">{t("threads.toolApproval.answer")}</p>
        {onReturnToStep === null ? null : (
          <AppButton type="button" variant="secondary" size="sm" className="mt-3" onClick={onReturnToStep}>
            {t("threads.toolApproval.returnToStep")}
          </AppButton>
        )}
      </StatusMessage>
    </div>
  );
}
