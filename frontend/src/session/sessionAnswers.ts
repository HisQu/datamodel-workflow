import { isAllowed } from "../api/access/decisions";
import type { PermittedAction } from "../api/permittedActions";
import { useSession } from "./sessionContext";
import { sessionDecision } from "./sessionMachine";

/** Whether the signed-in person may take an installation action, as the server decided (SOT-02); never when signed out. */
export function useSessionAllows(action: PermittedAction): boolean {
  return isAllowed(sessionDecision(useSession().session, action));
}

/**
 * Whether the signed-in person is one of the installation's administrators, by the role the
 * server serves. Only for words addressed to whoever runs the server (its configuration, its
 * releases) and for what the server keys to the role itself, such as who gets sign-up mails;
 * whether an action is allowed is `useSessionAllows`.
 */
export function useIsAdministrator(): boolean {
  const { session } = useSession();
  return session.status === "signedIn" && session.session.account.accountRole === "administrator";
}
