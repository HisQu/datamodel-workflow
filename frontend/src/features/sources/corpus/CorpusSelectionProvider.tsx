import { useCallback, useMemo, useState, type ReactNode } from "react";
import { listCorpora, type CorpusSummary } from "../../../api/content/corporaApi";
import { useProjects } from "../../../projects/projectContext";
import { useLoad } from "../../../shared/loading/useLoad";
import { readStoredString, writeStoredString } from "../../../shared/storage/storedString";
import { CorpusSelectionContext, type CorpusSelectionValue } from "./corpusSelectionContext";

const storageKeyOf = (projectId: string) => `dmw.selectedCorpus.${projectId}`;

const NO_CORPORA = (): Promise<readonly CorpusSummary[]> => Promise.resolve([]);

/** Loads the chosen project's corpora; remembers the chosen corpus per project in the browser. */
export default function CorpusSelectionProvider({ children }: { children: ReactNode }) {
  const { selectedProjectId } = useProjects();
  const [choice, setChoice] = useState<{ readonly projectId: string; readonly corpusId: string } | null>(null);

  const load = useCallback(
    (signal: AbortSignal) => (selectedProjectId === null ? NO_CORPORA() : listCorpora(selectedProjectId, signal)),
    [selectedProjectId],
  );
  const { state: corpora, reload: reloadCorpora } = useLoad(load);

  const chosenCorpusId =
    selectedProjectId === null
      ? null
      : choice?.projectId === selectedProjectId
        ? choice.corpusId
        : readStoredString(storageKeyOf(selectedProjectId));

  const selectCorpus = useCallback(
    (corpusId: string) => {
      if (selectedProjectId === null) {
        return;
      }
      writeStoredString(storageKeyOf(selectedProjectId), corpusId);
      setChoice({ projectId: selectedProjectId, corpusId });
    },
    [selectedProjectId],
  );

  const value = useMemo<CorpusSelectionValue>(() => {
    const loaded = corpora.status === "loaded" ? corpora.value : [];
    // The remembered corpus if it still exists, otherwise the project's first.
    const selectedCorpus = loaded.find((corpus) => corpus.corpusId === chosenCorpusId) ?? loaded[0] ?? null;
    return {
      corpora: selectedProjectId === null ? null : corpora,
      selectedCorpus,
      selectCorpus,
      reloadCorpora,
    };
  }, [corpora, chosenCorpusId, selectedProjectId, selectCorpus, reloadCorpora]);

  return <CorpusSelectionContext.Provider value={value}>{children}</CorpusSelectionContext.Provider>;
}
