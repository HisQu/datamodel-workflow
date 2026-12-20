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
 * server's English sentence; the PC's owner gets its own sign-in or set-up there (F122), and at an LLM account's limit
 * a sign-in with another account. Permissions the agent doesn't offer are chosen again in the Run (TA-3), not on the PC;
 * a 0.1.14 or 0.1.15 connector runs its owner's own choice, made on its page (Sol R1 F7).
 */
export default function RouteNotReady({ problem }: { problem: RouteNotReadyProblem }) {
  const { t } = useTranslation();
  // The owner's stored connector report names the PC and agent even while offline.
  const load = useCallback((signal: AbortSignal) => listConnectors(signal), []);
  const { state } = useLoad(load);
  const connectors = state.status === "loaded" ? state.value : [];
  const connector = connectors.find((candidate) => candidate.connectorId === problem.connectorId);
  const pc = connector?.name ?? t("threads.toolApproval.hostPc");
  const agent =
    connector?.status.agents.find((candidate) => candidate.agentId === problem.agentId)?.title ?? problem.agentId;
  // Offering an action still requires the owner's live PC and its page (TA-4).
  const runsChoice = problem.runsChoice === true;
  const target = runsChoice ? null : approvalTargetOf(connectors, problem.connectorId, null);
  // An account at its limit is lifted by signing in with another one there (IM-THREAD, 30 Nov).
  const signIn = problem.reason === "not_logged_in" || problem.reason === "usage_limit";
  const ownMode = problem.reason === "permission_mode_unavailable" && !runsChoice;
  const action =
    problem.reason === "usage_limit" ? "signInAnotherOn" : signIn ? "signInOn" : ownMode ? "chooseModeOn" : "setUpOn";
  const text = ownMode ? "permission_mode_unavailable_on_pc" : problem.reason;
  return (
    <>
      <span>
        {problem.usageLimit === undefined ? (
          t(`threads.routeNotReady.${text}`, { agent, pc })
        ) : (
          <UsageLimitText agent={agent} pc={pc} {...problem.usageLimit} />
        )}
      </span>
      {target === null || !target.pageServed ? null : (
        <OpenOnPc
          connectorId={target.connectorId}
          pc={target.pc}
          section="agents"
          signInAgent={signIn ? problem.agentId : undefined}
          label={t(`connectors.providers.${action}`, { pc: target.pc })}
          command={
            signIn
              ? { args: `agents login ${problem.agentId}`, aboutServer: false }
              : { args: "tools page", aboutServer: true }
          }
          variant="secondary"
        />
      )}
    </>
  );
}

/** Which limit the agent's account reached and, where the agent said, when it is free again, in the reader's time zone. */
function UsageLimitText({
  agent,
  pc,
  limit,
  resetsAt,
}: { agent: string; pc: string } & NonNullable<RouteNotReadyProblem["usageLimit"]>) {
  const { t, i18n } = useTranslation();
  const values = { agent, pc, limit: t(`threads.routeNotReady.limits.${limit}`) };
  return resetsAt === null
    ? t("threads.routeNotReady.usage_limit", values)
    : t("threads.routeNotReady.usage_limit_until", {
        ...values,
        time: formatDateTime(resetsAt, i18n.resolvedLanguage),
      });
}
