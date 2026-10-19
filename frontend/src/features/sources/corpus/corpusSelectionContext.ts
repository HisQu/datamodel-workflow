import { createContext, useContext } from "react";
import type { CorpusSummary } from "../../../api/content/corporaApi";
import type { LoadState } from "../../../shared/loading/useLoad";

/** The corpora of the chosen project, and the one the Sources section shows. */
export interface CorpusSelectionValue {
  /** `null` while no project is chosen. */
  readonly corpora: LoadState<readonly CorpusSummary[]> | null;
  /** The chosen corpus at its latest version; `null` while there is none. */
  readonly selectedCorpus: CorpusSummary | null;
  readonly selectCorpus: (corpusId: string) => void;
  /** Read the corpora again, for example after an import made a new version. */
  readonly reloadCorpora: () => void;
}

export const CorpusSelectionContext = createContext<CorpusSelectionValue | null>(null);

export function useCorpusSelection(): CorpusSelectionValue {
  const value = useContext(CorpusSelectionContext);
  if (value === null) {
    throw new Error("useCorpusSelection must be used inside CorpusSelectionProvider.");
  }
  return value;
}
