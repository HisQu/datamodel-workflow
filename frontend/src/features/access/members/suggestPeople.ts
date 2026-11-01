import { listAccounts } from "../../../api/accountAdministrationApi";
import { suggestMembers } from "../../../api/projectsApi";
import type { SuggestPeople } from "./PersonSuggestField";

/** At most this many accounts are suggested at once, as the server's project suggestions. */
const MAXIMUM_SUGGESTIONS = 8;

/**
 * Who may be put into a group of the scope. A project asks the server's account suggestions
 * (F15); the installation's groups, managed in Administration, search the accounts
 * administrators list. Both give way to one group-scoped suggestion route once the server has
 * it (asked of the package lead, 1 Nov).
 */
export function suggestPeople(projectId: string | null): SuggestPeople {
  if (projectId !== null) return (query, signal) => suggestMembers(projectId, query, signal);
  return async (query, signal) => {
    const wanted = query.toLocaleLowerCase();
    const accounts = await listAccounts(signal);
    return accounts
      .filter((account) => account.state === "active" && !account.invited)
      .filter((account) => account.displayName.toLocaleLowerCase().includes(wanted) || account.email.toLocaleLowerCase().includes(wanted))
      .slice(0, MAXIMUM_SUGGESTIONS)
      .map((account) => ({ userId: account.userId, displayName: account.displayName, emailHint: account.email }));
  };
}
