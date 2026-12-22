import { changeRoundPeople, type ReadingRound } from "../../../api/knowledgeData/readingRoundsApi";
import type { UiError } from "../../../errors/uiError";
import { useSubmission } from "../../../shared/state/useSubmission";
import { roundPeopleChange, type PeopleEdit } from "./peopleEdit";

/** One change to who leads and reads a round, saved at once; `failed` says why the last one was not. */
export function useRoundChange(
  round: ReadingRound,
  onChanged: () => void,
): { readonly change: (edit: PeopleEdit) => void; readonly busy: boolean; readonly failed: UiError | null } {
  const { state, submit } = useSubmission();
  return {
    change: (edit) => {
      const { leads, readers } = roundPeopleChange(round, edit);
      submit(async () => {
        await changeRoundPeople(round.roundId, leads, readers);
        onChanged();
      });
    },
    busy: state.status === "submitting",
    failed: state.status === "failed" ? state.error : null,
  };
}
