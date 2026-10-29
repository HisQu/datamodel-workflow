import { useTranslation } from "react-i18next";
import CopyReference from "../../../ui/content/CopyReference";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import { shortReference } from "../../../shared/references/shortReferences";
import type { ToolApproval } from "./toolApproval";
import { useApprovalTarget } from "./useApprovalPage";
import OpenOnPc from "../../connectors/pcPage/OpenOnPc";

interface ToolApprovalNoticeProps {
  approval: ToolApproval;
  /** The step waits for the approval and runs once it is given (TR-B1-01); `false` for a run that failed before. */
  waiting: boolean;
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
 * A step whose tool version waits for the PC owner's approval (web-app.md WA-3): one sentence,
 * where it waits and that it runs by itself once approved (TR-B1-01), then the owner's way,
 * opening the approval page on that PC through the server (F85). The version and the
 * terminal's way are the backup (F47, P-F), folded away. Nothing here approves.
 */
export default function ToolApprovalNotice({ approval, waiting, hostConnectorId }: ToolApprovalNoticeProps) {
  const { t } = useTranslation();
  const target = useApprovalTarget(hostConnectorId);
  return (
    <div role="alert">
      <StatusMessage tone="warning" title={t("threads.toolApproval.title", { tool: approval.toolName })}>
        {waiting ? <p>{t("threads.toolApproval.waiting", { pc: target?.pc ?? t("threads.toolApproval.hostPc") })}</p> : null}
        <p>{t("threads.toolApproval.message")}</p>
        {target === null ? null : (
          <div className="mt-3">
            <OpenOnPc
              connectorId={target.connectorId}
              pc={target.pc}
              section="approvals"
              label={t("threads.toolApproval.openApprovalsOn", { pc: target.pc })}
              command={{ args: "tools page", aboutServer: true }}
            />
          </div>
        )}
        <details className="mt-3 text-xs">
          <summary className="cursor-pointer">{t("threads.toolApproval.useCommand")}</summary>
          <p className="mt-2 flex flex-wrap items-center gap-1">
            {t("threads.toolApproval.version", { tool: approval.toolName, version: shortReference("version", approval.toolReference) })}
            <CopyReference value={approval.toolReference} label={t("threads.toolApproval.copyVersion")} />
          </p>
          <p className="mt-2">{t("threads.toolApproval.inTerminal")}</p>
          <Command text={approval.connectorCommand} />
          <p className="mt-2">{t("threads.toolApproval.answer")}</p>
        </details>
      </StatusMessage>
    </div>
  );
}
