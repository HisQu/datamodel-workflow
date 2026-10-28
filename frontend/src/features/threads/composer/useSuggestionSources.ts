import { useCallback, useState } from "react";
import type { ItemKind } from "../../../api/content/reviewDecoders";
import { LIBRARY_SEARCH_LIMIT, searchLibrary } from "../../../api/content/searchApi";
import { listSourceDocuments } from "../../../api/content/sourcesApi";
import { listMemories } from "../../../api/threads/memoriesApi";
import { useProjects } from "../../../projects/projectContext";
import { useLoad } from "../../../shared/loading/useLoad";
import { formatDocumentVersionRef } from "../../../shared/references/contentReferences";
import { useCorpusSelection } from "../../sources/corpus/corpusSelectionContext";
import { MAXIMUM_SUGGESTIONS_PER_KIND, type Suggestion, type SuggestionQuery, type SuggestionTrigger } from "./suggestions";

export interface LoadedSuggestions {
  /** Library items the trigger offers, and after `@` the writer's own active memories. */
  readonly catalogue: readonly Suggestion[];
  /** Documents of the chosen corpus that the server matched to the `@` query. */
  readonly documents: readonly Suggestion[];
  /** A source could not be read; the others still suggest. */
  readonly someFailed: boolean;
}

type LibraryKind = Extract<ItemKind, Suggestion["kind"]>;
/** What each trigger reads from the library, constants so they key the reads. */
const LIBRARY_KINDS: Readonly<Record<SuggestionTrigger, readonly LibraryKind[]>> = {
  "@": ["artifact", "tool"],
  "/": ["skill", "prompt"],
};
const NOTHING = (): Promise<readonly Suggestion[]> => Promise.resolve([]);

/**
 * The project content the composer suggests (F21, F70), read lazily: nothing before the
 * first `@` or `/`. Then, once each while the composer is shown, the trigger's library
 * items through the library's one search (F38; the project's own and its pinned
 * libraries', the references Add… inserts) and, after `@`, the writer's personal memories
 * only (Johannes, 28 Oct: "memories are something for personal work only"); and the chosen
 * corpus's documents per `@` query, one bounded page. A changed query aborts the previous
 * document read (`useLoad`).
 */
export function useSuggestionSources(query: SuggestionQuery | null, projectId: string): LoadedSuggestions {
  const [wanted, setWanted] = useState<Readonly<Record<SuggestionTrigger, boolean>>>({ "@": false, "/": false });
  if (query !== null && !wanted[query.trigger]) {
    setWanted({ ...wanted, [query.trigger]: true });
  }

  const wantsContext = wanted["@"];
  const wantsInstructions = wanted["/"];
  const loadContext = useCallback(
    (signal: AbortSignal) => (wantsContext ? libraryItems(projectId, LIBRARY_KINDS["@"], signal) : NOTHING()),
    [wantsContext, projectId],
  );
  const loadInstructions = useCallback(
    (signal: AbortSignal) => (wantsInstructions ? libraryItems(projectId, LIBRARY_KINDS["/"], signal) : NOTHING()),
    [wantsInstructions, projectId],
  );
  const loadMemories = useCallback(
    (signal: AbortSignal) =>
      wantsContext
        ? listMemories(projectId, "active", "personal", signal).then((memories) =>
            memories.map((memory): Suggestion => ({ kind: "memory", reference: memory.memoryId, name: memory.title })),
          )
        : NOTHING(),
    [wantsContext, projectId],
  );

  const { selectedProjectId } = useProjects();
  const { selectedCorpus } = useCorpusSelection();
  // The chosen corpus belongs to the chosen project; a Thread of another project has none.
  const corpusVersion = selectedProjectId === projectId ? (selectedCorpus?.latestVersion ?? null) : null;
  const collectionId = corpusVersion?.collectionId ?? null;
  const commit = corpusVersion?.commit ?? null;
  const documentQuery = query?.trigger === "@" ? query.query : null;
  const loadDocuments = useCallback(
    (signal: AbortSignal) =>
      documentQuery === null || collectionId === null || commit === null
        ? NOTHING()
        : listSourceDocuments(
            { corpusVersion: { collectionId, commit }, query: documentQuery === "" ? undefined : documentQuery, offset: 0, limit: MAXIMUM_SUGGESTIONS_PER_KIND },
            signal,
          ).then((page) => page.documents.map((document): Suggestion => ({ kind: "document", reference: formatDocumentVersionRef(document.ref), name: document.key }))),
    [documentQuery, collectionId, commit],
  );

  const context = useLoad(loadContext).state;
  const instructions = useLoad(loadInstructions).state;
  const memories = useLoad(loadMemories).state;
  const documents = useLoad(loadDocuments).state;
  const loaded = (state: typeof context) => (state.status === "loaded" ? state.value : []);
  return {
    catalogue: [...loaded(context), ...loaded(instructions), ...loaded(memories)],
    documents: loaded(documents),
    someFailed: [context, instructions, memories, documents].some((state) => state.status === "failed"),
  };
}

/** The library's items of `kinds`, by name: what the composer matches as the writer types. */
function libraryItems(projectId: string, kinds: readonly LibraryKind[], signal: AbortSignal): Promise<readonly Suggestion[]> {
  return searchLibrary(projectId, { query: "", kinds, contentTypes: [], limit: LIBRARY_SEARCH_LIMIT }, signal).then((items) =>
    items.flatMap((item): Suggestion[] => {
      const kind = kinds.find((asked) => asked === item.kind);
      return kind === undefined ? [] : [{ kind, reference: item.reference, name: item.name }];
    }),
  );
}
