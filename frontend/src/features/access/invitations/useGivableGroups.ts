import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import type { AccessList, ListedGroup } from "../../../api/access/accessModel";
import { listGivers, listInvitationGroups } from "../../../api/groupsApi";
import { useLoad, type LoadHandle } from "../../../shared/loading/useLoad";

/**
 * The project's own groups its viewer may give a newcomer, in the list's order: those an
 * invitation into the project may carry, as the server decides (GS-7; rank, and nothing the viewer
 * may not give, GS-4). The one source of that answer for a new join link and for Add people's
 * preset; the server checks each change again. Without the list yet, none.
 */
export function useGivableGroups(projectId: string, list: AccessList | null): LoadHandle<readonly ListedGroup[]> {
  const load = useCallback(
    async (signal: AbortSignal) => {
      if (list === null) return [];
      const givable = new Set((await listInvitationGroups(projectId, signal)).map((group) => group.groupId));
      return list.groups.filter((group) => group.projectId === projectId && givable.has(group.groupId));
    },
    [projectId, list],
  );
  return useLoad(load);
}

/** Why Add people and a new join link are unavailable, and who may add people instead. */
export interface NoGroupReason {
  readonly need: string;
  readonly who: string;
}

/**
 * Why Add people and a new join link are unavailable to someone who may give none of the
 * project's groups, and who may add people instead, as the server names them (walk 6 of 17 Nov:
 * the line named nobody). Asks only while `needed`. No request opens it: what is missing is a
 * group one may give, not one permission, so there is nothing to ask for (walk 7 of 18 Nov).
 */
export function useNoGroupReason(projectId: string, needed: boolean): NoGroupReason {
  const { t, i18n } = useTranslation();
  const { state } = useLoad(
    useCallback(
      (signal: AbortSignal) => (needed ? listGivers(projectId, signal) : Promise.resolve([])),
      [projectId, needed],
    ),
  );
  const need = t("access.addPeopleNoGroup");
  if (state.status !== "loaded") return { need, who: "" };
  const names = state.value;
  const who =
    names.length === 0
      ? t("access.giversNone")
      : t("access.givers", {
          count: names.length,
          names: new Intl.ListFormat(i18n.resolvedLanguage, { type: "disjunction" }).format(names),
        });
  return { need, who };
}
