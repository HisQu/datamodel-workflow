import { useCallback, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { ItemVersionOrigin } from "../../api/content/authoring/itemUsageApi";
import { readAuthoredItem } from "../../api/content/authoring/processAuthoringApi";
import { listItemVersionLabels } from "../../api/content/versionsApi";
import { fieldDiff } from "../../shared/diff/fieldDiff";
import { formatDateTime } from "../../shared/formatting/dateTimes";
import { useLoad } from "../../shared/loading/useLoad";
import { appPaths } from "../../shared/routing/appPaths";
import { WorkspaceLink } from "../../shell/workspace";
import AppButton from "../../ui/buttons/AppButton";
import SourceDiff from "../../ui/content/source/SourceDiff";
import Chip from "../../ui/feedback/Chip";
import LoadStatus from "../../ui/feedback/LoadStatus";
import { labelOf, useVersionLabels } from "../versions";
import MadeByText from "./artifact/MadeByText";
import FieldChangeList from "./changes/FieldChangeList";

/** The newest versions the page lists; it says so where it stops there. */
const LISTED_VERSIONS = 50;

/**
 * An item's versions, newest first, each by its release number, what changed and when (ADR-0033), and a link that
 * opens it. Nothing where the page shows the only one, or for an item the project pins from a library.
 */
export default function ItemVersions({
  projectId,
  itemId,
  shown,
}: {
  projectId: string;
  itemId: string;
  /** The version the page shows, `<item id>@<version>`. */
  shown: string;
}) {
  const { t, i18n } = useTranslation();
  const load = useCallback(
    (signal: AbortSignal) => listItemVersionLabels(projectId, itemId, LISTED_VERSIONS, signal),
    [projectId, itemId],
  );
  const { state, reload } = useLoad(load);
  // Content an item returned to has a release per return and is named by its first, which may be older than the list
  // goes: the exact version's own label says which, as in the page's header.
  const shownLabel = labelOf(useVersionLabels(projectId, { itemVersions: [shown], collectionVersions: [] }), shown);
  if (state.status !== "loaded")
    return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact />;
  const labels = state.value;
  if (labels.every((label) => label.reference === shown)) return null;
  return (
    <VersionList>
      <ol className="space-y-2">
        {labels.map((label) => (
          <VersionEntry
            key={label.version}
            reference={label.reference}
            name={t("authoring.item.version", { version: label.version })}
            shown={label.version === shownLabel?.version}
          >
            <p className="app-text-muted text-xs">
              {[label.changeLine, formatDateTime(label.labelledAt, i18n.resolvedLanguage)]
                .filter((part) => part !== "")
                .join(" · ")}
            </p>
          </VersionEntry>
        ))}
      </ol>
      {labels.length === LISTED_VERSIONS ? (
        <p className="app-help-text text-xs">{t("authoring.item.newestVersions", { limit: LISTED_VERSIONS })}</p>
      ) : null}
    </VersionList>
  );
}

/**
 * An artifact's versions, each once, with who or what made it and its diff to the one before (AU-5): by its release
 * number where it has one and the label is read, else by its place in the list.
 */
export function ArtifactVersions({
  projectId,
  versions,
  shown,
}: {
  projectId: string;
  versions: readonly ItemVersionOrigin[];
  shown: string;
}) {
  const { t } = useTranslation();
  const labels = useVersionLabels(projectId, {
    itemVersions: versions.map((version) => version.reference),
    collectionVersions: [],
  });
  if (versions.every((version) => version.reference === shown)) return null;
  return (
    <VersionList>
      <ol className="space-y-2">
        {versions.map(({ reference, madeBy }, index) => {
          const label = labelOf(labels, reference);
          return (
            <VersionEntry
              key={reference}
              reference={reference}
              name={
                label === null
                  ? t("authoring.artifactPage.version", { number: versions.length - index })
                  : t("authoring.item.version", { version: label.version })
              }
              shown={reference === shown}
              previous={versions[index + 1]?.reference}
            >
              <MadeByText madeBy={madeBy} />
            </VersionEntry>
          );
        })}
      </ol>
    </VersionList>
  );
}

function VersionList({ children }: { children: ReactNode }) {
  const { t } = useTranslation();
  return (
    <section className="app-card space-y-2 p-3">
      <h3 className="app-title text-base font-semibold">{t("authoring.artifactPage.versions")}</h3>
      {children}
    </section>
  );
}

function VersionEntry({
  reference,
  name,
  shown,
  previous,
  children,
}: {
  reference: string;
  name: string;
  shown: boolean;
  /** The version its changes are shown against, for a kind whose changes can be. */
  previous?: string | undefined;
  children: ReactNode;
}) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  return (
    <li className="space-y-1 border-l-2 pl-3">
      <p className="flex flex-wrap items-center gap-2 text-sm">
        <WorkspaceLink
          route={appPaths.item(reference)}
          className="app-link font-semibold underline"
          aria-current={shown ? "page" : undefined}
        >
          {name}
        </WorkspaceLink>
        {shown ? <Chip>{t("authoring.artifactPage.shown")}</Chip> : null}
        {previous === undefined ? null : (
          <AppButton
            variant="ghost"
            size="xs"
            aria-expanded={open}
            onClick={() => {
              setOpen(!open);
            }}
          >
            {open ? t("authoring.artifactPage.hideDiff") : t("authoring.artifactPage.showDiff")}
          </AppButton>
        )}
      </p>
      {children}
      {open && previous !== undefined ? <VersionDiff before={previous} after={reference} /> : null}
    </li>
  );
}

/** JSON content field by field; Markdown line by line. */
function VersionDiff({ before, after }: { before: string; after: string }) {
  const { t } = useTranslation();
  const load = useCallback(
    (signal: AbortSignal) => Promise.all([readAuthoredItem(before, signal), readAuthoredItem(after, signal)]),
    [before, after],
  );
  const { state, reload } = useLoad(load);
  if (state.status !== "loaded")
    return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact />;
  const [old, next] = state.value;
  const oldContent = old.content?.kind === "artifact" ? old.content.definition.content : null;
  const newContent = next.content?.kind === "artifact" ? next.content.definition.content : null;
  if (typeof oldContent === "string" && typeof newContent === "string") {
    return (
      <SourceDiff
        label={t("authoring.artifactPage.diffLabel")}
        language="markdown"
        original={oldContent}
        modified={newContent}
      />
    );
  }
  return <FieldChangeList changes={fieldDiff(oldContent, newContent)} />;
}
