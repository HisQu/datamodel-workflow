import { createContext, useContext } from "react";
import type { UnrecordedOutput } from "../../../api/knowledgeData/knowledgeDataApi";

export interface UnrecordedOutputs {
  /** The output a problem entry says failed to be recorded, while the server still lists it; `null` otherwise. */
  readonly of: (problemEntry: number) => UnrecordedOutput | null;
  /** Read the server's list again, as after recording one. */
  readonly refresh: () => void;
}

/** The Run log's list of failed recordings (`UnrecordedOutputsProvider`); `null` outside a Run's log. */
export const UnrecordedOutputsContext = createContext<UnrecordedOutputs | null>(null);

/** What problem entry `problemEntry` names as unrecorded, and a way to read the list again; `null` outside a log. */
export function useUnrecordedOutput(
  problemEntry: number,
): { readonly output: UnrecordedOutput | null; readonly refresh: () => void } | null {
  const outputs = useContext(UnrecordedOutputsContext);
  return outputs === null ? null : { output: outputs.of(problemEntry), refresh: outputs.refresh };
}
