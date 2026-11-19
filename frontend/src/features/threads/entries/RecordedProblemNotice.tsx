import { useTranslation } from "react-i18next";
import type { ProblemPayload } from "../../../api/threads/liveMessages";
import ErrorNotice from "../../../errors/ErrorNotice";
import { OpenOnPc } from "../../connectors";
import { recordedProblemError, testedProgramOffer, type TestedProgramOffer } from "./recordedProblems";
import { useApprovalTarget } from "./useApprovalPage";

/**
 * A problem a turn or tool run recorded, as its entry shows it. Marked, so the log can bring this explanation into
 * view when a step fails, rather than any other notice in the entry (EntryLog, #209 4.2). A session that failed while
 * the person's own install ran offers its PC's owner the tested program there (ADR-0046 D-5, #203).
 */
export default function RecordedProblemNotice({ problem, connectorId = null }: { problem: ProblemPayload["problem"]; connectorId?: string | null }) {
  const offer = connectorId === null ? null : testedProgramOffer(problem);
  return (
    <div data-recorded-problem="" className="space-y-2">
      <ErrorNotice error={recordedProblemError(problem)} />
      {offer === null || connectorId === null ? null : <TestedProgramOnPc connectorId={connectorId} offer={offer} />}
    </div>
  );
}

/** Only for the viewer's own PC while it is online (connector.md TA-4): the server relays the request there. */
function TestedProgramOnPc({ connectorId, offer }: { connectorId: string; offer: TestedProgramOffer }) {
  const { t } = useTranslation();
  const target = useApprovalTarget(connectorId);
  if (target === null) return null;
  return (
    <OpenOnPc
      connectorId={target.connectorId}
      pc={target.pc}
      section="agents"
      testedProgramAgent={offer.agentId}
      label={t("connectors.providers.useTestedOn", { version: offer.testedVersion, pc: target.pc })}
      command={{ args: "tools page", aboutServer: true }}
      variant="secondary"
    />
  );
}
