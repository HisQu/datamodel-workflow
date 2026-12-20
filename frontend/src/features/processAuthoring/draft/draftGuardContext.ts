import { createContext } from "react";

export interface DraftSaveHandle {
  save: () => Promise<boolean>;
}
export interface DirtyEditor {
  readonly dirty: boolean;
  readonly priority: number;
  /** Whether the editor connected a saver; one without (a report) offers only keep or drop. */
  readonly saveable: boolean;
  readonly save: () => Promise<boolean>;
}
export interface DraftGuardContextValue {
  register: (id: string, editor: DirtyEditor) => () => void;
  /** Runs `close` once the dirty editors (`id`'s alone, when given) are saved or dropped; `kept` when the person keeps them. */
  requestClose: (close: () => void, id?: string, kept?: () => void) => void;
}
export const DraftGuardContext = createContext<DraftGuardContextValue>({
  register: () => () => undefined,
  requestClose: (close) => {
    close();
  },
});
