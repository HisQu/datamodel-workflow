import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import type { PendingToolApproval } from "../../../api/threads/liveMessages";
import { readThread } from "../../../api/threads/threadsApi";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import { useApprovalTarget } from "../entries/useApprovalPage";

/** The sidebar reads the existing relay requests; the Thread remains the place to answer them. */
export default function ToolApprovalInboxHint({ threadId }: { threadId: string }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => readThread(threadId, signal), [threadId]);
  const { state, refresh } = useLoad(load);
  // Relay retries renew expiry without a new entry or state event. Keep this waiting
  // request current, including after returning from the PC's approval page.
  useEffect(() => {
    const timer = window.setInterval(refresh, 30_000);
    window.addEventListener("focus", refresh);
    return () => { window.clearInterval(timer); window.removeEventListener("focus", refresh); };
  }, [refresh]);
  const target = useApprovalTarget(state.status === "loaded" ? state.value.attachedConnector : null);
  if (state.status !== "loaded") return null;
  return <>{state.value.awaitingApprovals.map(({ pending_approval: pending }) => pending === null ? null : (
    <ApprovalEffect key={pending.request_id} pending={pending} pc={target?.pc ?? t("threads.toolApproval.hostPc")} />
  ))}</>;
}

function ApprovalEffect({ pending, pc }: { pending: PendingToolApproval; pc: string }) {
  const { t, i18n } = useTranslation();
  const expires = pending.expires_at;
  const [expired, setExpired] = useState<string | null>(() => Date.parse(expires) <= Date.now() ? expires : null);
  useEffect(() => {
    const remaining = Date.parse(expires) - Date.now();
    const timer = window.setTimeout(() => { setExpired(expires); }, Math.max(0, remaining));
    return () => { window.clearTimeout(timer); };
  }, [expires]);
  if (expired === expires) return null;
  return (
    <span className="app-text-muted block pl-3.5 text-xs">
      {t("threads.inbox.toolEffect", { tool: pending.tool.tool_name, pc })}{" · "}
      <time dateTime={expires}>{t("threads.inbox.expires", { expires: formatDateTime(expires, i18n.resolvedLanguage) })}</time>
    </span>
  );
}
