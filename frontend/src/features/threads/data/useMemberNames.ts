import { useCallback, useMemo } from "react";
import { useTranslation } from "react-i18next";
import { listProjectPeople } from "../../../api/access/accessApi";
import type { AccessPerson } from "../../../api/access/accessModel";
import { useSession } from "../../../session/sessionContext";
import { useLoad } from "../../../shared/loading/useLoad";

export interface MemberNames {
  /** Everyone the project's groups reach (accounts.md GS-1). */
  readonly members: readonly AccessPerson[];
  /** The member's display name; "you" for the signed-in user; a short ID if unknown. */
  readonly nameOf: (userId: string) => string;
  readonly currentUserId: string | null;
}

const noMembers = (): Promise<readonly AccessPerson[]> => Promise.resolve([]);

/**
 * Names for the user IDs entries carry (authors, hosts, offers). A member list that fails
 * to load is not an error worth a notice here: IDs are shown shortened instead.
 */
export function useMemberNames(projectId: string | null): MemberNames {
  const { t } = useTranslation();
  const { session } = useSession();
  const currentUserId = session.status === "signedIn" ? session.session.account.userId : null;
  const load = useCallback(
    (signal: AbortSignal) => (projectId === null ? noMembers() : listProjectPeople(projectId, signal)),
    [projectId],
  );
  const { state } = useLoad(load);
  const members = useMemo(() => (state.status === "loaded" ? state.value : []), [state]);

  return useMemo(() => {
    const byId = new Map(members.map((member) => [member.userId, member.displayName]));
    return {
      members,
      currentUserId,
      nameOf: (userId: string) =>
        userId === currentUserId ? t("threads.people.you") : (byId.get(userId) ?? t("threads.people.unknown", { id: userId.slice(-6) })),
    };
  }, [members, currentUserId, t]);
}
