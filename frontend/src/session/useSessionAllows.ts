import { isAllowed } from "../api/access/decisions";
import type { PermittedAction } from "../api/permittedActions";
import { useSession } from "./sessionContext";
import { sessionDecision } from "./sessionMachine";

/** Whether the signed-in person may take an installation action, as the server decided (SOT-02); never when signed out. */
export function useSessionAllows(action: PermittedAction): boolean {
  return isAllowed(sessionDecision(useSession().session, action));
}
