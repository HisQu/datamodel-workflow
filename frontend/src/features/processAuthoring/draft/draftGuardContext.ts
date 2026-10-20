import { createContext } from "react";

export interface DraftSaveHandle { save: () => Promise<boolean> }
export interface DirtyEditor {
  readonly dirty: boolean;
  readonly priority: number;
  readonly save: () => Promise<boolean>;
}
export interface DraftGuardContextValue {
  register: (id: string, editor: DirtyEditor) => () => void;
  requestClose: (close: () => void, id?: string) => void;
}
export const DraftGuardContext = createContext<DraftGuardContextValue>({
  register: () => () => undefined,
  requestClose: (close) => { close(); },
});
