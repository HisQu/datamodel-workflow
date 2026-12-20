import { useTranslation } from "react-i18next";
import type { ProblemPayload } from "../../../api/threads/liveMessages";
import ErrorNotice, { AgentWords } from "../../../errors/ErrorNotice";
import { causeOf } from "../../../errors/problemCauses";
import { FollowPcProvider, OpenOnPc } from "../../connectors";
import { recordedProblemError, testedProgramAgent } from "./recordedProblems";
import RouteNotReady from "./RouteNotReady";
import { routeNotReadyOf } from "./routeReadiness";
import { useFollowedApprovalTarget } from "./useApprovalPage";

/**
 * A problem a turn or tool run recorded, as its entry shows it. Marked, so the log can bring this explanation into
 * view when a step fails, rather than any other notice in the entry (EntryLog, #209 4.2). A session that failed while
 * the person's own install ran offers its PC's owner the tested program there (ADR-0046 D-5, #203). An agent the turn
 * found not signed in, not installed or without its chosen mode on its PC says so, with the fix there, as before a turn.
 * A batch's item shows its Run's problem the same way, `compact` in its table (M1-4).
 */
export default function RecordedProblemNotice({
  problem,
  connectorId = null,
  compact = false,
}: {
  problem: ProblemPayload["problem"];
  connectorId?: string | null;
  compact?: boolean;
}) {
  const notReady = routeNotReadyOf(problem, connectorId);
  if (notReady !== null) {
    const words = causeOf(problem, "agent_failed")?.agent_message;
    return (
      <div data-recorded-problem="" className="text-sm">
        <div className="flex flex-wrap items-center gap-x-2">
          <RouteNotReady problem={notReady} />
        </div>
        {words == null ? null : <AgentWords words={words} className="mt-1 text-xs app-text-muted" />}
      </div>
    );
  }
  const agentId = connectorId === null ? null : testedProgramAgent(problem);
  return (
    <div data-recorded-problem="" className="space-y-2">
      <ErrorNotice error={recordedProblemError(problem)} compact={compact} />
      {agentId === null || connectorId === null ? null : (
        <TestedProgramOnPc connectorId={connectorId} agentId={agentId} />
      )}
    </div>
  );
}

/**
 * Only for the viewer's own PC while it is online (connector.md TA-4), and only while its current report still offers
 * the tested program, by the version it would switch to now: a later release or a rollback changes it. After a press
 * the Run follows the PC, so the offer goes once the tested program runs there.
 */
function TestedProgramOnPc({ connectorId, agentId }: { connectorId: string; agentId: string }) {
  const { t } = useTranslation();
  const { target, follow } = useFollowedApprovalTarget(connectorId);
  const version = target?.testedVersions.get(agentId);
  if (target === null || version === undefined) return null;
  return (
    <FollowPcProvider value={follow}>
      <OpenOnPc
        connectorId={target.connectorId}
        pc={target.pc}
        section="agents"
        testedProgramAgent={agentId}
        label={t("connectors.providers.useTestedOn", { version, pc: target.pc })}
        command={{ args: "tools page", aboutServer: true }}
        variant="secondary"
      />
    </FollowPcProvider>
  );
}
