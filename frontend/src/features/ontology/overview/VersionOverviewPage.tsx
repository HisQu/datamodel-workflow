import { useCallback, useState } from "react";
import { Trans, useTranslation } from "react-i18next";
import { useParams } from "react-router";
import { listProjectItems, type ListedProjectItem } from "../../../api/content/authoring/processAuthoringApi";
import { listOntologyTerms, type OntologyModule } from "../../../api/content/ontologyApi";
import { processTerm } from "../../../api/content/processTerms";
import type { ContentVersion } from "../../../api/content/workflowsApi";
import { useTabTitle, WorkspaceLink } from "../../../shell/workspace";
import { useLoad } from "../../../shared/loading/useLoad";
import { appPaths } from "../../../shared/routing/appPaths";
import ChangeRow from "../../../ui/content/ChangeRow";
import CopyReference from "../../../ui/content/CopyReference";
import EmptyState from "../../../ui/feedback/EmptyState";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Section from "../../../ui/forms/Section";
import ExpandableSection from "../../../ui/layout/ExpandableSection";
import ListCard from "../../../ui/layout/ListCard";
import { ItemReferenceName } from "../../items";
import { upstreamLink } from "../../sources";
import { labelOf, useContentVersionName, useVersionLabels } from "../../versions";
import { classText, itemKindText } from "../../workflows";
import { resolveModelVersion } from "../modelVersions";
import { useDataModel } from "../page/dataModelContext";
import { changedItems, compareModules, itemsByKind, pinSource, releaseMoved, type Compared } from "./versionComparison";

interface VersionRecords {
  readonly items: readonly ListedProjectItem[];
  readonly modules: readonly OntologyModule[];
}

async function readVersion(projectId: string, commit: string, signal: AbortSignal): Promise<VersionRecords> {
  const [items, listing] = await Promise.all([
    listProjectItems(projectId, commit, signal),
    listOntologyTerms(projectId, commit, null, signal),
  ]);
  return { items: items.items, modules: listing.modules };
}

/**
 * `/data-model/<commit>/overview`: what a model version is (issue #247; the 26 Nov meeting,
 * "version übersicht irgendwie verlinken darauf was gemeitn ist was 5.1.0 heißt"), opened from
 * a result's basis line. Its release number and change line, its ontology modules with the
 * release each one's file names and the upstream file it is pinned to, what changed against
 * the version before, and every item it holds behind a fold. A view of the version records:
 * nothing is stored for it.
 */
export default function VersionOverviewPage() {
  const { t } = useTranslation();
  const { ontologyVersion = "" } = useParams();
  const { projectId, versions, reloadVersions, versionName } = useDataModel();
  if (versions.status !== "loaded") {
    return (
      <LoadStatus
        state={versions}
        loadingLabel={t("ontologyViewer.loadingVersions")}
        loadingClassName="py-10"
        onRetry={reloadVersions}
      />
    );
  }
  const index = versions.value.findIndex((version) => version.commit === ontologyVersion);
  // A version older than the listed page has no listed predecessor to compare with.
  const previous = index < 0 ? null : (versions.value[index + 1] ?? null);
  // A tab left open on an older version says which is newer (3 Dec, IM-DATA-MODEL: "why does my version not update").
  // Also one older than the listed page, as the version picker resolves it (`resolveModelVersion`).
  const newer =
    resolveModelVersion(versions.value, ontologyVersion)?.isLatest === false ? (versions.value[0] ?? null) : null;
  return (
    <Overview
      key={ontologyVersion}
      projectId={projectId}
      commit={ontologyVersion}
      newer={newer === null ? null : { commit: newer.commit, name: versionName(newer) }}
      previous={previous}
      previousName={previous === null ? null : versionName(previous)}
    />
  );
}

interface OverviewProps {
  readonly projectId: string;
  readonly commit: string;
  /** The newest version, when this one is older. */
  readonly newer: { readonly commit: string; readonly name: string } | null;
  readonly previous: ContentVersion | null;
  readonly previousName: string | null;
}

function Overview({ projectId, commit, newer, previous, previousName }: OverviewProps) {
  const { t } = useTranslation();
  const { name, reference } = useContentVersionName(projectId, commit);
  const labels = useVersionLabels(projectId, {
    itemVersions: [],
    collectionVersions: reference === null ? [] : [reference],
  });
  const changeLine = labelOf(labels, reference)?.changeLine ?? null;
  // Named as the result's provenance names it (P-E): the content version, by its release number.
  const title = `${classText(processTerm("ContentVersion"), t)} ${name}`;
  useTabTitle({ kind: "other", name: title });
  const previousCommit = previous?.commit ?? null;
  const load = useCallback(
    async (signal: AbortSignal) => {
      const [current, before] = await Promise.all([
        readVersion(projectId, commit, signal),
        previousCommit === null ? null : readVersion(projectId, previousCommit, signal),
      ]);
      return { current, before };
    },
    [projectId, commit, previousCommit],
  );
  const records = useLoad(load);
  return (
    <div className="mx-auto w-full max-w-5xl space-y-4">
      <Section title={title} hint={changeLine ?? undefined}>
        {newer === null ? null : (
          <p className="app-status-text-warning text-sm" role="status">
            <Trans
              i18nKey="ontologyViewer.overview.newer"
              components={{
                newest: (
                  <WorkspaceLink route={appPaths.ontologyVersionOverview(newer.commit)} className="app-link underline">
                    {newer.name}
                  </WorkspaceLink>
                ),
              }}
              values={{ newest: newer.name }}
            />
          </p>
        )}
        <p className="flex flex-wrap gap-x-4 gap-y-1 text-sm">
          <span>
            {previous === null || previousName === null ? (
              t("ontologyViewer.overview.noPrevious")
            ) : (
              <Trans
                i18nKey="ontologyViewer.overview.comparedWith"
                components={{
                  previous: (
                    <WorkspaceLink
                      route={appPaths.ontologyVersionOverview(previous.commit)}
                      className="app-link underline"
                    >
                      {previousName}
                    </WorkspaceLink>
                  ),
                }}
                values={{ previous: previousName }}
              />
            )}
          </span>
          <WorkspaceLink route={appPaths.ontology({ version: commit })} className="app-link underline">
            {t("ontologyViewer.overview.terms")}
          </WorkspaceLink>
        </p>
      </Section>
      {records.state.status !== "loaded" ? (
        <LoadStatus
          state={records.state}
          loadingLabel={t("common.loading")}
          loadingClassName="py-10"
          onRetry={records.reload}
        />
      ) : (
        <Records
          projectId={projectId}
          current={records.state.value.current}
          before={records.state.value.before}
          previousName={previousName}
        />
      )}
    </div>
  );
}

function Records({
  projectId,
  current,
  before,
  previousName,
}: {
  projectId: string;
  current: VersionRecords;
  before: VersionRecords | null;
  previousName: string | null;
}) {
  const { t } = useTranslation();
  const [allShown, setAllShown] = useState(false);
  const modules = compareModules(current.modules, before?.modules ?? null);
  const changed = before === null ? [] : changedItems(current.items, before.items);
  // At most one page of labels: the server owns how many references it takes.
  const changedReferences = changed
    .flatMap(({ current: now, previous }) => [now.reference, ...(previous === null ? [] : [previous.reference])])
    .slice(0, 100);
  const labels = useVersionLabels(projectId, { itemVersions: changedReferences, collectionVersions: [] });
  const versionOf = (reference: string) => labelOf(labels, reference)?.version ?? null;
  const kinds = itemsByKind(current.items);
  const itemCount = kinds.reduce((count, [, items]) => count + items.length, 0);
  return (
    <>
      <ListCard title={t("ontologyViewer.modules.title")}>
        {modules.length === 0 ? (
          <EmptyState className="px-4 pb-3">{t("ontologyViewer.modules.none")}</EmptyState>
        ) : (
          <ul className="space-y-1 px-2 pb-3 text-sm">
            {modules.map((compared) => (
              <ModuleRow key={`${compared.change}-${compared.current.itemId}`} compared={compared} />
            ))}
          </ul>
        )}
      </ListCard>
      {before === null ? null : (
        <ListCard title={t("ontologyViewer.overview.changed", { previous: previousName ?? "" })}>
          {changed.length === 0 ? (
            <EmptyState className="px-4 pb-3">{t("ontologyViewer.overview.nothingChanged")}</EmptyState>
          ) : (
            <ul className="space-y-1 px-2 pb-3 text-sm">
              {changed.map(({ change, current: now, previous }) => {
                const was = previous === null || change === "removed" ? null : versionOf(previous.reference);
                const is = versionOf(now.reference);
                return (
                  <ChangeRow key={`${change}-${now.itemId}`} kind={change}>
                    <span className="app-text-muted">{itemKindText(now.kind, t)} </span>
                    <ItemReferenceName
                      reference={now.reference}
                      knownName={now.name}
                      showVersion={false}
                      link={change !== "removed"}
                    />
                    {is === null ? null : (
                      <span className="app-text-muted"> {was === null || was === is ? is : `${was} → ${is}`}</span>
                    )}
                  </ChangeRow>
                );
              })}
            </ul>
          )}
        </ListCard>
      )}
      <ExpandableSection
        title={t("ontologyViewer.overview.allItems", { count: itemCount })}
        expanded={allShown}
        onToggle={() => {
          setAllShown((shown) => !shown);
        }}
        bodyClassName="space-y-3"
      >
        {kinds.map(([kind, items]) => (
          <div key={kind} className="space-y-1 text-sm">
            <p className="app-label text-xs">{itemKindText(kind, t)}</p>
            <ul className="flex flex-wrap gap-x-4 gap-y-1">
              {items.map((item) => (
                <li key={item.itemId}>
                  <ItemReferenceName reference={item.reference} knownName={item.name} showVersion={false} />
                </li>
              ))}
            </ul>
          </div>
        ))}
      </ExpandableSection>
    </>
  );
}

/** One module: its name and release, a moved release as "old → new", and where it is pinned. */
function ModuleRow({ compared }: { compared: Compared<OntologyModule> }) {
  const { t } = useTranslation();
  const { current: module, previous } = compared;
  const release =
    module.release === null
      ? null
      : releaseMoved(compared) && previous?.release != null
        ? `${previous.release} → ${module.release}`
        : module.release;
  const pin = module.upstream;
  const link = pin === null ? null : upstreamLink(pin.repository);
  return (
    <ChangeRow kind={compared.change}>
      <span className="font-medium">{module.name}</span>
      {release === null ? null : <span> · {t("ontologyViewer.overview.release", { release })}</span>}
      {module.library === null ? null : (
        <span className="app-text-muted">
          {" "}
          · {t(module.core ? "ontologyViewer.modules.dmwBasis" : "ontologyViewer.modules.library")}
        </span>
      )}
      {pin === null ? null : (
        <span className="app-text-muted flex flex-wrap items-center gap-x-1 break-all pl-4 text-xs">
          {t("ontologyViewer.overview.pinnedFrom")}{" "}
          {link === null ? (
            pin.repository
          ) : (
            <a className="app-link underline" href={link.href} target="_blank" rel="noreferrer">
              {link.label}
            </a>
          )}
          <CopyReference value={pinSource(module) ?? ""} label={t("ontologyViewer.overview.copyPin")} />
          {pin.licence === null ? null : <span>· {pin.licence}</span>}
          {pin.modified ? (
            <span>
              ·{" "}
              {t(pin.shareable ? "ontologyViewer.overview.changedHere" : "ontologyViewer.overview.changedNotPublished")}
            </span>
          ) : null}
          {pin.permission === null ? null : (
            <span>
              ·{" "}
              {t("ontologyViewer.overview.permission", {
                grantedBy: pin.permission.grantedBy,
                date: pin.permission.grantedOn,
                scope: pin.permission.scope,
              })}
            </span>
          )}
        </span>
      )}
    </ChangeRow>
  );
}
