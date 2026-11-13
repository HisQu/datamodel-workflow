import type { ProblemPayload } from "../../../api/threads/liveMessages";
import ErrorNotice from "../../../errors/ErrorNotice";
import { recordedProblemError } from "./recordedProblems";

/**
 * A problem a turn or tool run recorded, as its entry shows it. Marked, so the log can bring this explanation into
 * view when a step fails, rather than any other notice in the entry (EntryLog, #209 4.2).
 */
export default function RecordedProblemNotice({ problem }: { problem: ProblemPayload["problem"] }) {
  return (
    <div data-recorded-problem="">
      <ErrorNotice error={recordedProblemError(problem)} />
    </div>
  );
}
