import { useTranslation } from "react-i18next";
import OpenOnPc from "../../connectors/pcPage/OpenOnPc";
import { useThreadContext } from "../page/threadPageContext";
import type { RouteNotReadyProblem } from "./routeReadiness";
import { useApprovalTarget } from "./useApprovalPage";

/**
 * Which agent, on which PC, and the fix there, in the person's language (CW-1), never the
 * server's English sentence; the host gets that PC's own sign-in or set-up (F122).
 */
export default function RouteNotReady({ problem }: { problem: RouteNotReadyProblem }) {
  const { t } = useTranslation();
  const { overview, viewerIsHost } = useThreadContext();
  const target = useApprovalTarget(viewerIsHost ? overview.attachedConnector : null);
  const pc = target?.pc ?? t("threads.toolApproval.hostPc");
  const agent = target?.agentTitles[problem.agentId] ?? problem.agentId;
  const signIn = problem.reason === "not_logged_in";
  return (
    <>
      <span>{t(`threads.routeNotReady.${problem.reason}`, { agent, pc })}</span>
      {target === null || !target.pageServed ? null : (
        <OpenOnPc
          connectorId={target.connectorId}
          pc={target.pc}
          section="agents"
          signInAgent={signIn ? problem.agentId : undefined}
          label={t(signIn ? "connectors.providers.signInOn" : "connectors.providers.setUpOn", { pc: target.pc })}
          command={signIn ? { args: `agents login ${problem.agentId}`, aboutServer: false } : { args: "tools page", aboutServer: true }}
          variant="secondary"
        />
      )}
    </>
  );
}
