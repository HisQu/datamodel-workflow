import { useEffect, useRef, useState, type Dispatch, type SetStateAction } from "react";
import { listDocumentResults } from "../../../../api/knowledgeData/knowledgeDataApi";
import { reportUiError, toUiError } from "../../../../errors/uiError";
import { readOn, type TickedDocument } from "./roundOpening";

type Ticked = ReadonlyMap<string, TickedDocument>;

/** The documents ticked in `DocumentsChoice`, each with its results, read once when it is ticked, newest first. */
export function useTickedDocuments(
  projectId: string,
  initial: Ticked = new Map(),
): readonly [Ticked, Dispatch<SetStateAction<Ticked>>] {
  const [documents, setDocuments] = useState(initial);
  const reading = useRef(new Set<string>());
  useEffect(() => {
    for (const [documentId, document] of documents) {
      if (document.results !== null || reading.current.has(documentId)) continue;
      reading.current.add(documentId);
      listDocumentResults(projectId, documentId)
        .catch((caught: unknown) => {
          reportUiError(toUiError(caught));
          return [];
        })
        .then(
          (results) => {
            reading.current.delete(documentId);
            setDocuments((now) => {
              const ticked = now.get(documentId);
              if (ticked === undefined) return now;
              return new Map(now).set(documentId, { ...ticked, results: results.map(readOn(documentId)) });
            });
          },
          () => undefined,
        );
    }
  }, [documents, projectId]);
  return [documents, setDocuments];
}
