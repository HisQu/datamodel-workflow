import { useState } from "react";
import { changeRoundPeople, type ReadingRound } from "../../../api/knowledgeData/readingRoundsApi";
import type { UiError } from "../../../errors/uiError";
import { useSubmission } from "../../../shared/state/useSubmission";
import { roundPeopleChange, type PeopleEdit } from "./peopleEdit";

/** Where on the round's page a change is made, and so where it says that it was not saved. */
type Place = "lead" | "documents" | "people";

export interface RoundChange {
  readonly change: (edit: PeopleEdit, place: Place) => void;
  /** No further change now: each sends the whole list as the page shows it, so it waits for the last one to show. */
  readonly busy: boolean;
  readonly failed: (place: Place) => UiError | null;
}

/** The one owner of the changes a round's page makes to who leads and reads it, each saved at once. */
export function useRoundChange(round: ReadingRound, onChanged: () => void): RoundChange {
  const { state, submit } = useSubmission();
  const [last, setLast] = useState<Place | null>(null);
  const [changed, setChanged] = useState<ReadingRound | null>(null);
  return {
    change: (edit, place) => {
      const { leads, readers } = roundPeopleChange(round, edit);
      setLast(place);
      submit(async () => {
        await changeRoundPeople(round.roundId, leads, readers);
        setChanged(round);
        onChanged();
      });
    },
    busy: state.status === "submitting" || changed === round,
    failed: (place) => (state.status === "failed" && last === place ? state.error : null),
  };
}
