import { useTranslation } from "react-i18next";
import { useProjectName } from "../../../projects/projectContext";

/**
 * Where a project item lives (F63): the project's own, the DMW basis every project inherits,
 * or a library the project pins, as the server's listings say (`library`, `from_basis`).
 */
export type ItemHome = { readonly kind: "project" } | { readonly kind: "basis" } | { readonly kind: "library"; readonly projectId: string };

/** The home of a listed item: the server names its library project and whether that is the DMW basis. */
export function itemHomeOf(listed: { readonly library: string | null; readonly fromBasis: boolean }): ItemHome {
  if (listed.fromBasis) return { kind: "basis" };
  return listed.library === null ? { kind: "project" } : { kind: "library", projectId: listed.library };
}

/** The one wording of a home, in every list, picker and page: a library by its project's name where the person sees it. */
export function useItemHomeText(home: ItemHome): string {
  const { t } = useTranslation();
  const libraryName = useProjectName(home.kind === "library" ? home.projectId : "");
  if (home.kind === "project") return t("workflows.list.groups.project");
  if (home.kind === "basis") return t("workflows.list.groups.basis");
  return libraryName === undefined ? t("workflows.edit.picker.libraryUnnamed") : t("workflows.edit.picker.library", { name: libraryName });
}
