import { useCallback, useEffect, useMemo, useRef, type ReactNode } from "react";
import { listCorpora, type CorpusSummary } from "../../../api/content/corporaApi";
import { useProjects } from "../../../projects/projectContext";
import { useLoad } from "../../../shared/loading/useLoad";
import { setStoredString, useStoredString } from "../../../shared/storage/storedString";
import { CorpusSelectionContext, type CorpusSelectionValue } from "./corpusSelectionContext";

const storageKeyOf = (projectId: string) => `dmw.selectedCorpus.${projectId}`;
const hiddenStorageKeyOf = (projectId: string) => `dmw.hiddenCorpora.${projectId}`;
/** Changes when a tab reads the corpora again after a change, so the other tabs and windows read them too. */
const changedStorageKeyOf = (projectId: string) => `dmw.corporaChanged.${projectId}`;

const NO_CORPORA = (): Promise<readonly CorpusSummary[]> => Promise.resolve([]);

/** The hidden corpora as stored: a JSON list of IDs; anything else hides none. */
function hiddenOf(stored: string | null): ReadonlySet<string> {
  try {
    const parsed: unknown = stored === null ? null : JSON.parse(stored);
    return new Set(Array.isArray(parsed) ? parsed.filter((value): value is string => typeof value === "string") : []);
  } catch {
    return new Set();
  }
}

/**
 * Loads the page's project's corpora; remembers the chosen and the hidden corpora per project in
 * the browser. Each work tab has its own (Q-37); tabs and windows in one project share the
 * choices through the stored values, which every view reading them follows.
 */
export default function CorpusSelectionProvider({ children }: { children: ReactNode }) {
  const { selectedProjectId } = useProjects();
  const projectKey = selectedProjectId ?? "";
  const storedChoice = useStoredString(storageKeyOf(projectKey));
  const storedHidden = useStoredString(hiddenStorageKeyOf(projectKey));
  const changed = useStoredString(changedStorageKeyOf(projectKey));

  const load = useCallback(
    (signal: AbortSignal) => (selectedProjectId === null ? NO_CORPORA() : listCorpora(selectedProjectId, signal)),
    [selectedProjectId],
  );
  const { state: corpora, reload } = useLoad(load);
  // Another tab or window changed the corpora (an import): read them again.
  const seenChange = useRef({ projectKey, changed });
  useEffect(() => {
    const seen = seenChange.current;
    seenChange.current = { projectKey, changed };
    if (seen.projectKey === projectKey && seen.changed !== changed) reload();
  }, [projectKey, changed, reload]);
  const reloadCorpora = useCallback(() => {
    if (selectedProjectId === null) reload();
    else setStoredString(changedStorageKeyOf(selectedProjectId), new Date().toISOString());
  }, [reload, selectedProjectId]);

  const chosenCorpusId = selectedProjectId === null ? null : storedChoice;
  const selectCorpus = useCallback(
    (corpusId: string) => { if (selectedProjectId !== null) setStoredString(storageKeyOf(selectedProjectId), corpusId); },
    [selectedProjectId],
  );

  const hiddenCorpusIds = useMemo<ReadonlySet<string>>(() => (selectedProjectId === null ? new Set() : hiddenOf(storedHidden)), [selectedProjectId, storedHidden]);
  const showCorpus = useCallback(
    (corpusId: string, shown: boolean) => {
      if (selectedProjectId === null) return;
      const next = new Set(hiddenCorpusIds);
      if (shown) next.delete(corpusId);
      else next.add(corpusId);
      setStoredString(hiddenStorageKeyOf(selectedProjectId), JSON.stringify([...next]));
    },
    [selectedProjectId, hiddenCorpusIds],
  );

  const value = useMemo<CorpusSelectionValue>(() => {
    const loaded = corpora.status === "loaded" ? corpora.value : [];
    // The remembered corpus if it still exists, otherwise the project's first.
    const selectedCorpus = loaded.find((corpus) => corpus.corpusId === chosenCorpusId) ?? loaded[0] ?? null;
    return {
      corpora: selectedProjectId === null ? null : corpora,
      selectedCorpus,
      selectCorpus,
      hiddenCorpusIds,
      showCorpus,
      reloadCorpora,
    };
  }, [corpora, chosenCorpusId, selectedProjectId, selectCorpus, hiddenCorpusIds, showCorpus, reloadCorpora]);

  return <CorpusSelectionContext.Provider value={value}>{children}</CorpusSelectionContext.Provider>;
}
