import { useCallback, useState } from "react";
import { useNavigate } from "react-router";
import { appPaths } from "../../../app/appPaths";
import { pickRandomDocument, readDocumentNeighbours, type DocumentNeighbours } from "../../../api/sourcesApi";
import { reportUiError, toUiError, type UiError } from "../../../errors/uiError";
import { useLoad } from "../../../shared/loading/useLoad";

const NO_NEIGHBOURS: DocumentNeighbours = { previousDocumentId: null, nextDocumentId: null };

export interface DocumentNavigation {
  readonly previousDocumentId: string | null;
  readonly nextDocumentId: string | null;
  readonly randomBusy: boolean;
  readonly navigationError: UiError | null;
  readonly openDocument: (documentId: string) => void;
  readonly openRandomDocument: () => void;
}

/** Previous, next and random document, for working through a corpus one by one. */
export function useDocumentNavigation(currentDocumentId: string | null): DocumentNavigation {
  const navigate = useNavigate();
  const [randomBusy, setRandomBusy] = useState(false);
  const [randomError, setRandomError] = useState<UiError | null>(null);

  const loadNeighbours = useCallback(
    (signal: AbortSignal) =>
      currentDocumentId === null
        ? Promise.resolve(NO_NEIGHBOURS)
        : readDocumentNeighbours(currentDocumentId, signal),
    [currentDocumentId],
  );
  const { state: neighbours } = useLoad(loadNeighbours);
  const loadedNeighbours = neighbours.status === "loaded" ? neighbours.value : NO_NEIGHBOURS;

  const openDocument = useCallback(
    (documentId: string) => {
      void navigate(appPaths.sourceDocument({ documentId, version: null }));
    },
    [navigate],
  );

  const openRandomDocument = useCallback(() => {
    setRandomBusy(true);
    setRandomError(null);
    pickRandomDocument().then(
      (document) => {
        setRandomBusy(false);
        openDocument(document.documentId);
      },
      (caught: unknown) => {
        const error = toUiError(caught);
        reportUiError(error);
        setRandomError(error);
        setRandomBusy(false);
      },
    );
  }, [openDocument]);

  return {
    previousDocumentId: loadedNeighbours.previousDocumentId,
    nextDocumentId: loadedNeighbours.nextDocumentId,
    randomBusy,
    navigationError: randomError ?? (neighbours.status === "failed" ? neighbours.error : null),
    openDocument,
    openRandomDocument,
  };
}
