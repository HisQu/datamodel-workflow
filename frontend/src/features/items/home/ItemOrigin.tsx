import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { getItemVersion, type ItemVersion } from "../../../api/content/itemsApi";
import { useLoad } from "../../../shared/loading/useLoad";
import { parseThreadEntryRef } from "../../../shared/references/threadReferences";
import { appPaths } from "../../../shared/routing/appPaths";
import { WorkspaceLink } from "../../../shell/workspace";
import { labelOf, useVersionLabels } from "../../versions";
import ItemReferenceName from "../ItemReferenceName";
import ItemHomeMark from "./ItemHomeMark";
import { itemDerivedFrom, itemHomeOfHolder } from "./itemHome";

interface ItemOriginLineProps {
  /** The project the item is shown in. */
  projectId: string;
  item: ItemVersion;
}

/**
 * Where an item lives and where it comes from, under its title (Johannes, 1 Dec 08:41: "I can't
 * grasp from this view which projet this schema belongs to"; F63): its home as the lists mark it,
 * with the project's name for its own; the version shown (ADR-0033); and what it was derived
 * from, linked (P-16). Each part shows once known; the exact reference stays in the copy button.
 */
export function ItemOriginLine({ projectId, item }: ItemOriginLineProps) {
  const { t } = useTranslation();
  const label = labelOf(useVersionLabels(projectId, { itemVersions: [item.reference], collectionVersions: [] }), item.reference);
  const sources = itemDerivedFrom(item.definition);
  const home = item.home == null ? null : itemHomeOfHolder(item.home, projectId);
  if (home === null && label === null && sources.length === 0) return null;
  return (
    <p className="app-text-muted flex flex-wrap items-center gap-1 text-xs" data-item-origin="">
      {home === null ? null : <ItemHomeMark home={home} projectId={projectId} />}
      {label === null ? null : <span>{t("authoring.item.version", { version: label.version })}</span>}
      {sources.map((source) => <DerivationSource key={source} source={source} />)}
    </p>
  );
}

/** One source: an item version by name, or the Run entry a Workflow was saved from. */
function DerivationSource({ source }: { source: string }) {
  const { t } = useTranslation();
  const entry = parseThreadEntryRef(source);
  return (
    <span className="flex items-center gap-1">
      {t("authoring.item.derivedFrom")}
      {entry === null ? (
        <ItemReferenceName reference={source} />
      ) : (
        <WorkspaceLink route={appPaths.thread(entry.threadId, entry.number)} className="app-link underline">{t("authoring.artifactPage.threadEntry", { entry: entry.number })}</WorkspaceLink>
      )}
    </span>
  );
}

/** The origin line of an item a page has not read itself, such as a Workflow's, whose page reads its graph. */
export default function ItemOrigin({ projectId, reference }: { projectId: string; reference: string }) {
  const load = useCallback((signal: AbortSignal) => getItemVersion(reference, signal), [reference]);
  const { state } = useLoad(load);
  return state.status === "loaded" ? <ItemOriginLine projectId={projectId} item={state.value} /> : null;
}
