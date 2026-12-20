import { useTranslation } from "react-i18next";
import type { ItemHolder } from "../../../api/content/itemsApi";
import { isJsonObject, type JsonObject } from "../../../api/http/jsonDecoding";
import { useProjectName } from "../../../projects/projectContext";

/**
 * Where a project item lives (F63), seen from the project it is shown in: the project's own,
 * the DMW basis every project inherits, or a library the project pins. A library's `name` is the
 * server's where it gave one, so a member of the pinning project sees it too; `null` asks the
 * person's projects list.
 */
export type ItemHome =
  | { readonly kind: "project" }
  | { readonly kind: "basis" }
  | { readonly kind: "library"; readonly projectId: string; readonly name: string | null };

/** The home of a listed item: the server names its library project and whether that is the DMW basis. */
export function itemHomeOf(listed: { readonly library: string | null; readonly fromBasis: boolean }): ItemHome {
  if (listed.fromBasis) return { kind: "basis" };
  return listed.library === null ? { kind: "project" } : { kind: "library", projectId: listed.library, name: null };
}

/** The home of an item the server read, as the project `shownIn` sees it. */
export function itemHomeOfHolder(holder: ItemHolder, shownIn: string): ItemHome {
  if (holder.basis) return { kind: "basis" };
  return holder.projectId === shownIn
    ? { kind: "project" }
    : { kind: "library", projectId: holder.projectId, name: holder.projectName };
}

/** The one wording of a home, in every list, picker and page. */
export function useItemHomeText(home: ItemHome): string {
  const { t } = useTranslation();
  const listedName = useProjectName(home.kind === "library" ? home.projectId : "");
  if (home.kind === "project") return t("workflows.list.groups.project");
  if (home.kind === "basis") return t("workflows.list.groups.basis");
  const name = home.name ?? listedName;
  return name === undefined ? t("workflows.edit.picker.libraryUnnamed") : t("workflows.edit.picker.library", { name });
}

/**
 * What a process item was derived from (`derived_from`, P-16): exact item versions
 * (`<item id>@<version>`) and, for a Workflow saved from a Run, Thread entries
 * (`<thread id>#<number>`). A Workflow may store one as text; a step keeps its fields one level
 * down, in `definition`. An artifact's sources are its page's own section, so none here.
 */
export function itemDerivedFrom(definition: JsonObject | null): readonly string[] {
  if (definition === null || definition["kind"] === "artifact") return [];
  const nested = definition["definition"];
  const fields = definition["kind"] === "step" && isJsonObject(nested) ? nested : definition;
  const sources = fields["derived_from"];
  const listed: readonly unknown[] = typeof sources === "string" ? [sources] : Array.isArray(sources) ? sources : [];
  return listed.filter((source): source is string => typeof source === "string");
}
