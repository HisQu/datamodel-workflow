import { useSession } from "./sessionContext";

/**
 * Whether the signed-in person is one of the installation's administrators, by the role the
 * server serves. Only for words addressed to whoever runs the server (its configuration, its
 * releases) and for what the server keys to the role itself, such as who gets sign-up mails.
 * Whether an action is allowed is the server's decision, shown through `requires` or
 * BlockedState (accounts.md GS-8).
 */
export function useIsAdministrator(): boolean {
  const { session } = useSession();
  return session.status === "signedIn" && session.session.account.accountRole === "administrator";
}
