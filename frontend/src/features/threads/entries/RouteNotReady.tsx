import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { listConnectors } from "../../../api/connectorsApi";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import OpenOnPc from "../../connectors/pcPage/OpenOnPc";
import type { RouteNotReadyProblem } from "./routeReadiness";
import { approvalTargetOf } from "./useApprovalPage";

/**
 * Which agent, on which PC, and the fix there, in the person's language (CW-1), never the
 * server's English sentence; the PC's owner gets its own sign-in, set-up or mode choice there (F122), and at an LLM
 * account's limit a sign-in with another account.
 */
export default function RouteNotReady({ problem }: { problem: RouteNotReadyProblem }) {
  const { t } = useTranslation();
  // The owner's stored connector report names the PC and agent even while offline.
  const load = useCallback((signal: AbortSignal) => listConnectors(signal), []);
  const { state } = useLoad(load);
  const connectors = state.status === "loaded" ? state.value : [];
  const connector = connectors.find((candidate) => candidate.connectorId === problem.connectorId);
  const pc = connector?.name ?? t("threads.toolApproval.hostPc");
  const agent = connector?.status.agents.find((candidate) => candidate.agentId === problem.agentId)?.title ?? problem.agentId;
  // Offering an action still requires the owner's live PC and its page (TA-4).
  const target = approvalTargetOf(connectors, problem.connectorId, null);
  // An account at its limit is lifted by signing in with another one there (IM-THREAD, 30 Nov).
  const signIn = problem.reason === "not_logged_in" || problem.reason === "usage_limit";
  // A retired permission mode: the page lists the agent's current modes, and its owner chooses one (CN-8).
  const action = problem.reason === "usage_limit" ? "signInAnotherOn" : signIn ? "signInOn" : problem.reason === "permission_mode_unavailable" ? "chooseModeOn" : "setUpOn";
  return (
    <>
      <span>{problem.usageLimit === undefined ? t(`threads.routeNotReady.${problem.reason}`, { agent, pc }) : <UsageLimitText agent={agent} pc={pc} {...problem.usageLimit} />}</span>
      {target === null || !target.pageServed ? null : (
        <OpenOnPc
          connectorId={target.connectorId}
          pc={target.pc}
          section="agents"
          signInAgent={signIn ? problem.agentId : undefined}
          label={t(`connectors.providers.${action}`, { pc: target.pc })}
          command={signIn ? { args: `agents login ${problem.agentId}`, aboutServer: false } : { args: "tools page", aboutServer: true }}
          variant="secondary"
        />
      )}
    </>
  );
}

/** Which limit the agent's account reached and, where the agent said, when it is free again, in the reader's time zone. */
function UsageLimitText({ agent, pc, limit, resetsAt }: { agent: string; pc: string } & NonNullable<RouteNotReadyProblem["usageLimit"]>) {
  const { t, i18n } = useTranslation();
  const values = { agent, pc, limit: t(`threads.routeNotReady.limits.${limit}`) };
  return resetsAt === null ? t("threads.routeNotReady.usage_limit", values) : t("threads.routeNotReady.usage_limit_until", { ...values, time: formatDateTime(resetsAt, i18n.resolvedLanguage) });
}
