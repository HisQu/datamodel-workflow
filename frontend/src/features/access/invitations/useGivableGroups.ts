import { useCallback } from "react";
import type { AccessList, ListedGroup } from "../../../api/access/accessModel";
import { listInvitationGroups } from "../../../api/groupsApi";
import { useLoad, type LoadHandle } from "../../../shared/loading/useLoad";

/**
 * The project's own groups its viewer may give a newcomer, in the list's order: those an
 * invitation into the project may carry, as the server decides (GS-7; rank, and nothing the viewer
 * may not give, GS-4). The one source of that answer for a new join link and for Add people's
 * preset; the server checks each change again.
 */
export function useGivableGroups(projectId: string, list: AccessList): LoadHandle<readonly ListedGroup[]> {
  const load = useCallback(async (signal: AbortSignal) => {
    const givable = new Set((await listInvitationGroups(projectId, signal)).map((group) => group.groupId));
    return list.groups.filter((group) => group.projectId === projectId && givable.has(group.groupId));
  }, [projectId, list]);
  return useLoad(load);
}
