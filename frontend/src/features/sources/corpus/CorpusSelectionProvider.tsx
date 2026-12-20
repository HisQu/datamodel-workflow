import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { listCorpora, type CorpusSummary } from "../../../api/content/corporaApi";
import { useProjects } from "../../../projects/projectContext";
import { useLoad } from "../../../shared/loading/useLoad";
import { readStoredString, writeStoredString } from "../../../shared/storage/storedString";
import { readStoredStringSet, writeStoredStringSet } from "../../../shared/storage/storedStringSet";
import { CorpusSelectionContext, type CorpusSelectionValue } from "./corpusSelectionContext";

const storageKeyOf = (projectId: string) => `dmw.selectedCorpus.${projectId}`;
const hiddenStorageKeyOf = (projectId: string) => `dmw.hiddenCorpora.${projectId}`;
/** Changes when a pane reads the corpora again after a change, so the other panes read them too. */
const changedStorageKeyOf = (projectId: string) => `dmw.corporaChanged.${projectId}`;
const storedHidden = (projectId: string) => readStoredStringSet(hiddenStorageKeyOf(projectId)) ?? new Set<string>();

const NO_CORPORA = (): Promise<readonly CorpusSummary[]> => Promise.resolve([]);

/**
 * This window's other work tabs, each with its own selection (Q-37), are told of a stored change
 * as other windows are by the browser's `storage` event. `from` is the writing tab's, which holds
 * its change already.
 */
const thisWindow = new EventTarget();
interface StoredChange {
  readonly key: string;
  readonly from: object;
}
const tellThisWindow = (key: string, from: object) => {
  thisWindow.dispatchEvent(new CustomEvent<StoredChange>("stored", { detail: { key, from } }));
};

/** Loads the page's project's corpora; remembers the chosen and the hidden corpora per project in the browser. */
export default function CorpusSelectionProvider({ children }: { children: ReactNode }) {
  const { selectedProjectId } = useProjects();
  const [self] = useState(() => ({}));
  const [choice, setChoice] = useState<{ readonly projectId: string; readonly corpusId: string } | null>(null);

  const load = useCallback(
    (signal: AbortSignal) => (selectedProjectId === null ? NO_CORPORA() : listCorpora(selectedProjectId, signal)),
    [selectedProjectId],
  );
  const { state: corpora, reload } = useLoad(load);
  const reloadCorpora = useCallback(() => {
    reload();
    if (selectedProjectId === null) return;
    writeStoredString(changedStorageKeyOf(selectedProjectId), new Date().toISOString());
    tellThisWindow(changedStorageKeyOf(selectedProjectId), self);
  }, [reload, selectedProjectId, self]);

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
      tellThisWindow(storageKeyOf(selectedProjectId), self);
    },
    [selectedProjectId, self],
  );

  const [hidden, setHidden] = useState<{ readonly projectId: string; readonly corpusIds: ReadonlySet<string> } | null>(
    null,
  );
  const hiddenCorpusIds = useMemo<ReadonlySet<string>>(
    () =>
      selectedProjectId === null
        ? new Set()
        : hidden?.projectId === selectedProjectId
          ? hidden.corpusIds
          : storedHidden(selectedProjectId),
    [hidden, selectedProjectId],
  );
  // The split view's panes are separate windows, and each work tab has its own selection: each
  // follows the others' stored choices, and reads the corpora again when another changed them, as
  // an import there does.
  useEffect(() => {
    if (selectedProjectId === null) {
      return undefined;
    }
    const follow = (key: string | null, newValue: string | null) => {
      if (key === null || key === hiddenStorageKeyOf(selectedProjectId)) {
        setHidden({ projectId: selectedProjectId, corpusIds: storedHidden(selectedProjectId) });
      }
      if (key === storageKeyOf(selectedProjectId) && newValue !== null) {
        setChoice({ projectId: selectedProjectId, corpusId: newValue });
      }
      if (key === null || key === changedStorageKeyOf(selectedProjectId)) {
        reload();
      }
    };
    const onStorage = (event: StorageEvent) => {
      follow(event.key, event.newValue);
    };
    const onStored = (event: Event) => {
      const { key, from } = (event as CustomEvent<StoredChange>).detail;
      if (from !== self) follow(key, readStoredString(key));
    };
    window.addEventListener("storage", onStorage);
    thisWindow.addEventListener("stored", onStored);
    return () => {
      window.removeEventListener("storage", onStorage);
      thisWindow.removeEventListener("stored", onStored);
    };
  }, [selectedProjectId, reload, self]);

  const showCorpus = useCallback(
    (corpusId: string, shown: boolean) => {
      if (selectedProjectId === null) {
        return;
      }
      // From storage, not this window's copy, so another pane's choice is kept.
      const next = storedHidden(selectedProjectId);
      if (shown) next.delete(corpusId);
      else next.add(corpusId);
      writeStoredStringSet(hiddenStorageKeyOf(selectedProjectId), next);
      setHidden({ projectId: selectedProjectId, corpusIds: next });
      tellThisWindow(hiddenStorageKeyOf(selectedProjectId), self);
    },
    [selectedProjectId, self],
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
