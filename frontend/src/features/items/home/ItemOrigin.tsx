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
  const sources = itemDerivedFrom(item.definition);
  // The item's version and each source version by label: a reference is never the text (ADR-0033 D1).
  const labels = useVersionLabels(projectId, {
    itemVersions: [item.reference, ...sources.filter((source) => parseThreadEntryRef(source) === null)],
    collectionVersions: [],
  });
  const label = labelOf(labels, item.reference);
  const home = item.home == null ? null : itemHomeOfHolder(item.home, projectId);
  const parts = [
    ...(home === null ? [] : [<ItemHomeMark key="home" home={home} projectId={projectId} />]),
    ...(label === null ? [] : [<span key="version">{t("authoring.item.version", { version: label.version })}</span>]),
    ...sources.map((source) => (
      <DerivationSource key={source} source={source} version={labelOf(labels, source)?.version ?? null} />
    )),
  ];
  if (parts.length === 0) return null;
  return (
    <p className="app-text-muted flex flex-wrap items-center gap-1 text-xs" data-item-origin="">
      {parts.map((part, index) => (
        <span key={part.key} className="flex items-center gap-1">
          {index === 0 ? null : <span aria-hidden="true">·</span>}
          {part}
        </span>
      ))}
    </p>
  );
}

/** One source: an item version by name and label, or the Run entry a Workflow was saved from. */
function DerivationSource({ source, version }: { source: string; version: string | null }) {
  const { t } = useTranslation();
  const entry = parseThreadEntryRef(source);
  return (
    <span className="flex items-center gap-1">
      {t("authoring.item.derivedFrom")}
      {entry === null ? (
        <>
          <ItemReferenceName reference={source} showVersion={false} />
          {version === null ? null : <span>{version}</span>}
        </>
      ) : (
        <WorkspaceLink route={appPaths.thread(entry.threadId, entry.number)} className="app-link underline">
          {t("authoring.artifactPage.threadEntry", { entry: entry.number })}
        </WorkspaceLink>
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
