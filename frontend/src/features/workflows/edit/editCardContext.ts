import { createContext } from "react";

/** What a card does when chosen: the editor shows its inspector. */
export const EditCardContext = createContext<{ readonly select: (key: string) => void } | null>(null);
