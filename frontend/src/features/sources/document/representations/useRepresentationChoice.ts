import { useCallback, useContext } from "react";
import { useSearchParams } from "react-router";
import { SessionContext } from "../../../../session/sessionContext";
import { setStoredString, useStoredString } from "../../../../shared/storage/storedString";
import { openingRepresentation, representationOf, type Representation } from "./documentRepresentations";
import { documentTargetOf, withDocumentTarget, type DocumentTarget } from "./documentTarget";

export interface RepresentationChoice {
  /** What shows beside the text; `null`: the text on its own. */
  readonly shown: Representation | null;
  /** What the address names. */
  readonly target: DocumentTarget;
  /** The person's choice: remembered for this project and written to the address. */
  readonly choose: (representation: Representation) => void;
  /** Changes what the address names, so it can be shared: in place, or with `jump` as a step of its own (#266). */
  readonly setTarget: (change: Partial<DocumentTarget>, jump?: boolean) => void;
}

/**
 * The representation a document shows (document-view.md §1, "Opening choice"): the address's, else the person's
 * remembered choice for this project, else the opening rule (`openingRepresentation`). The choice is kept in the
 * browser, as the detail level and the page switch keep theirs, per signed-in person and project. A choice this
 * document lacks stays remembered for the next document that has it.
 */
export function useRepresentationChoice(projectId: string, available: readonly Representation[]): RepresentationChoice {
  const [search, setSearch] = useSearchParams();
  const target = documentTargetOf(search);
  const session = useContext(SessionContext)?.session;
  const person = session?.status === "signedIn" ? session.session.account.userId : "";
  const storageKey = `dmw.documents.representation.${person}.${projectId}`;
  const remembered = representationOf(useStoredString(storageKey));
  const setTarget = useCallback(
    (change: Partial<DocumentTarget>, jump = false) => {
      setSearch((current) => withDocumentTarget(current, change), { replace: !jump });
    },
    [setSearch],
  );
  const choose = useCallback(
    (representation: Representation) => {
      setStoredString(storageKey, representation);
      setTarget({ shown: representation, statement: null, span: null });
    },
    [storageKey, setTarget],
  );
  return { shown: openingRepresentation(available, target.shown, remembered), target, choose, setTarget };
}
