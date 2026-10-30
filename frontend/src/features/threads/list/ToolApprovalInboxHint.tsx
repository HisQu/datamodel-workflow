import { useTranslation } from "react-i18next";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { useApprovalTarget } from "../entries/useApprovalPage";

/** The listing supplies waiting tools; the Thread remains the place to answer them. */
export default function ToolApprovalInboxHint({ summary }: { summary: ThreadSummary }) {
  const { t } = useTranslation();
  const target = useApprovalTarget(summary.attachedConnector);
  return <>{summary.awaitingApprovals.map((approval) => (
    <span key={approval.request_id} className="app-text-muted block pl-3.5 text-xs">
      {t("threads.inbox.toolEffect", { tool: approval.tool_name, pc: target?.pc ?? t("threads.toolApproval.hostPc") })}
    </span>
  ))}</>;
}
