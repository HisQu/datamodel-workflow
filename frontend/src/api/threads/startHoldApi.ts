import { requestJson } from "../http/httpClient";
import { readBoolean, readNullableString, readObject, readString } from "../http/jsonDecoding";

/** What holds every new Run in a project, as the start route would refuse one for it (V21): its move to the DMW
 * process ontology 1.0.0. */
export interface StartHold {
  /** Its curators change the named items first; otherwise it waits for its move, a change set, to merge. */
  readonly waitsForCurators: boolean;
  /** The items it names, as a refused start names them. */
  readonly items: string;
  /** The open change set it waits for, where one is open: its review says who may merge it. */
  readonly changeSetId: string | null;
}

/** What holds a new Run in `projectId`; `null` where nothing does. Writes nothing. */
export function readStartHold(projectId: string, signal?: AbortSignal): Promise<StartHold | null> {
  return requestJson({
    method: "GET",
    path: `/projects/${encodeURIComponent(projectId)}/threads/start-hold`,
    signal,
    decodeResponse: (body) => {
      if (body === null) return null;
      const hold = readObject(body, "start hold");
      return {
        waitsForCurators: readBoolean(hold, "waits_for_curators"),
        items: readString(hold, "items"),
        changeSetId: readNullableString(hold, "change_set_id"),
      };
    },
  });
}
