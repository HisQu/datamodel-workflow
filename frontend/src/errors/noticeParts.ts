import { createContext, type ReactNode } from "react";

/**
 * The names a notice reads from where it shows, which the working app supplies
 * (`app/WorkingAppRemedies.tsx`). ErrorNotice keeps every word; a part only names a thing. Without
 * them, as at sign-in, a project reads "of another project" and a PC "the host's PC".
 */
export interface NoticeParts {
  /** A project the text names: a link to it where the reader may open it (P-B), its name otherwise. */
  readonly projectName: (projectId: string) => ReactNode;
  /** The PC a text names, by its name where it is one of the reader's own (TA-4), else `null`, given to `say`. */
  readonly pcName: (connectorId: string, say: (name: string | null) => string) => ReactNode;
}

export const NoticePartsContext = createContext<NoticeParts | null>(null);
