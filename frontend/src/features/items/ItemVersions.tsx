import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import type { ItemVersionOrigin } from "../../api/content/authoring/itemUsageApi";
import { readAuthoredItem } from "../../api/content/authoring/processAuthoringApi";
import type { VersionLabel } from "../../api/content/versionDecoders";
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
import MadeByText from "./artifact/MadeByText";
import FieldChangeList from "./changes/FieldChangeList";

/** The newest versions the page lists; it says so where it stops there. */
const LISTED_VERSIONS = 50;

interface ItemVersionsProps {
  projectId: string;
  itemId: string;
  /** The version the page shows, `<item id>@<version>`. */
  shown: string;
  /**
   * An artifact's versions with who or what made each (AU-5): every one `main` held, also those from before the
   * project's start, which have no label.
   */
  origins?: readonly ItemVersionOrigin[];
}

/**
 * An item's versions, newest first, each by its release number, what changed and when (ADR-0033),
 * and a link that opens it; an artifact's also with who or what made it and its diff to the one
 * before. Nothing for an item with one version, or one the project only pins from a library.
 */
export default function ItemVersions({ projectId, itemId, shown, origins }: ItemVersionsProps) {
  const { t } = useTranslation();
  const load = useCallback(
    (signal: AbortSignal) => listItemVersionLabels(projectId, itemId, LISTED_VERSIONS, signal),
    [projectId, itemId],
  );
  const { state, reload } = useLoad(load);
  if (state.status !== "loaded")
    return <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact />;
  const labels = state.value;
  const versions: readonly ListedVersion[] =
    origins === undefined
      ? labels.map((label) => ({ reference: label.reference, label }))
      : origins.map((origin, index) => ({
          reference: origin.reference,
          label: labels.findLast((label) => label.reference === origin.reference) ?? null,
          artifact: { madeBy: origin.madeBy, previous: origins[index + 1]?.reference ?? null },
        }));
  if (versions.length < 2) return null;
  return (
    <section className="app-card space-y-2 p-3">
      <h3 className="app-title text-base font-semibold">{t("authoring.artifactPage.versions")}</h3>
      <ol className="space-y-2">
        {versions.map((version, index) => (
          <VersionEntry
            key={version.label?.version ?? version.reference}
            version={version}
            number={versions.length - index}
            shown={version.reference === shown}
          />
        ))}
      </ol>
      {origins === undefined && versions.length === LISTED_VERSIONS ? (
        <p className="app-help-text text-xs">{t("authoring.item.newestVersions", { limit: LISTED_VERSIONS })}</p>
      ) : null}
    </section>
  );
}

interface ListedVersion {
  readonly reference: string;
  readonly label: VersionLabel | null;
  readonly artifact?: { readonly madeBy: ItemVersionOrigin["madeBy"]; readonly previous: string | null };
}

function VersionEntry({ version, number, shown }: { version: ListedVersion; number: number; shown: boolean }) {
  const { t, i18n } = useTranslation();
  const [open, setOpen] = useState(false);
  const { reference, label, artifact } = version;
  const previous = artifact?.previous ?? null;
  return (
    <li className="space-y-1 border-l-2 pl-3">
      <p className="flex flex-wrap items-center gap-2 text-sm">
        <WorkspaceLink
          route={appPaths.item(reference)}
          className="app-link font-semibold underline"
          aria-current={shown ? "page" : undefined}
        >
          {label === null
            ? t("authoring.artifactPage.version", { number })
            : t("authoring.item.version", { version: label.version })}
        </WorkspaceLink>
        {shown ? <Chip>{t("authoring.artifactPage.shown")}</Chip> : null}
        {previous === null ? null : (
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
      {label === null ? null : (
        <p className="app-text-muted text-xs">
          {[label.changeLine, formatDateTime(label.labelledAt, i18n.resolvedLanguage)]
            .filter((part) => part !== "")
            .join(" · ")}
        </p>
      )}
      {artifact === undefined ? null : <MadeByText madeBy={artifact.madeBy} />}
      {open && previous !== null ? <VersionDiff before={previous} after={reference} /> : null}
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
