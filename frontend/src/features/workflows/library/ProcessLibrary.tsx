import { useId, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";
import { appPaths } from "../../../shared/routing/appPaths";
import AppButton from "../../../ui/buttons/AppButton";
import { classNames } from "../../../ui/styles/classNames";
import { FORM_CONTROL_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import AskTheAgentDialog from "../../processAuthoring/agent/AskTheAgentDialog";
import { ArtifactResultList, ArtifactSearchControls, LibraryHitDetail, useArtifactSearch } from "../../search";
import { useLibraryItems, type LibraryItem } from "./libraryItems";
import { LIBRARY_TAB_KINDS, LIBRARY_TAB_PARAMETER, LIBRARY_TABS, libraryTabOf, type LibraryTab } from "./libraryTabs";
import WorkflowLibrary from "./WorkflowLibrary";
import Chip from "../../../ui/feedback/Chip";
import Field from "../../../ui/forms/Field";
import Tabs from "../../../ui/navigation/Tabs";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import EmptyState from "../../../ui/feedback/EmptyState";

/** Tabs whose "New …" opens a form; the others are written with the agent (AU-7). */
const FORM_PATHS: Partial<Record<LibraryTab, () => string>> = {
  steps: appPaths.newStep,
  artifacts: appPaths.newArtifact,
  skills: appPaths.newSkill,
  labelLists: appPaths.newLabelList,
  capabilities: () => appPaths.newCapabilityOverrides(null),
};

/**
 * The process library (authoring-ui.md AU-7): Workflows, steps, prompts, tools, skills and
 * artifacts at `main`, and what the user's open change sets propose. "New …" opens the
 * step, skill or artifact form; tools, prompts and Workflows are written with the agent,
 * whose code and text curators review as text.
 */
export default function ProcessLibrary({ projectId, compact = false }: { projectId: string; compact?: boolean }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const tab = libraryTabOf(searchParams.get(LIBRARY_TAB_PARAMETER));
  const [askingNew, setAskingNew] = useState(false);
  const choose = (next: LibraryTab) => {
    setSearchParams(
      (current) => {
        const updated = new URLSearchParams(current);
        if (next === "workflows") {
          updated.delete(LIBRARY_TAB_PARAMETER);
        } else {
          updated.set(LIBRARY_TAB_PARAMETER, next);
        }
        return updated;
      },
      { replace: true },
    );
  };
  const formPath = FORM_PATHS[tab];
  const shown = (
    <div className={compact ? "space-y-2" : "space-y-3"}>
      <AppButton
        variant="secondary"
        size={compact ? "xs" : "sm"}
        onClick={() => {
          if (formPath === undefined) {
            setAskingNew(true);
          } else {
            void navigate(formPath());
          }
        }}
      >
        {t(`authoring.library.new.${tab}`)}
      </AppButton>
      {tab === "workflows" ? <WorkflowLibrary projectId={projectId} compact={compact} /> : <ItemList projectId={projectId} tab={tab} compact={compact} />}
    </div>
  );

  return (
    <div className={compact ? "space-y-2 px-2 py-2" : "space-y-3"}>
      {compact ? (
        // The sidebar's job is choosing a Workflow: the kinds take one row, not three.
        <select
          className={classNames(FORM_SELECT_CLASS, "text-sm")}
          aria-label={t("authoring.library.title")}
          value={tab}
          onChange={(event) => {
            choose(libraryTabOf(event.target.value));
          }}
        >
          {LIBRARY_TABS.map((candidate) => <option key={candidate} value={candidate}>{t(`authoring.library.tabs.${candidate}`)}</option>)}
        </select>
      ) : null}
      {compact ? (
        shown
      ) : (
        <Tabs
          label={t("authoring.library.title")}
          options={LIBRARY_TABS.map((candidate) => ({ key: candidate, label: t(`authoring.library.tabs.${candidate}`) }))}
          selected={tab}
          onSelect={choose}
        >
          {shown}
        </Tabs>
      )}
      {askingNew ? <AskTheAgentDialog projectId={projectId} subject={{ kind: "new", itemKind: LIBRARY_TAB_KINDS[tab], name: "" }} onClose={() => { setAskingNew(false); }} /> : null}
    </div>
  );
}

function ItemList({ projectId, tab, compact }: { projectId: string; tab: Exclude<LibraryTab, "workflows">; compact: boolean }) {
  const { t } = useTranslation();
  const filterId = useId();
  const [filter, setFilter] = useState("");
  // F38: artifacts are searched and filtered by type with DMW's one search, not by name.
  const artifactSearch = useArtifactSearch(projectId, tab === "artifacts");
  const { state, reload } = useLibraryItems(projectId);
  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("authoring.library.loading")} onRetry={reload} compact={compact} />;
  const words = filter.trim().toLowerCase();
  const ofKind = state.value.filter((item) => item.kind === LIBRARY_TAB_KINDS[tab]);
  const shown = ofKind.filter((item) => words === "" || item.name.toLowerCase().includes(words)).sort((left, right) => left.name.localeCompare(right.name));
  return (
    <>
      {tab === "artifacts" ? <ArtifactSearchControls search={artifactSearch} /> : ofKind.length > 0 ? (
        <>
          <Field id={filterId} labelHidden label={t("authoring.library.filter")}>
            {(control) => (
              <input {...control} type="search" value={filter} placeholder={t("authoring.library.filter")} className={classNames(FORM_CONTROL_CLASS, "text-sm")} onChange={(event) => { setFilter(event.target.value); }} />
            )}
          </Field>
        </>
      ) : null}
      {tab === "artifacts" && artifactSearch.results.status !== "unfiltered" ? (
        <ArtifactResultList
          results={artifactSearch.results}
          onRetry={artifactSearch.reload}
          compact={compact}
          hidesProposed={ofKind.some((item) => item.proposedIn !== null)}
          renderRow={(item) => <ItemRow key={item.reference} item={{ ...item, proposedIn: null }} detail={<LibraryHitDetail item={item} />} compact={compact} />}
        />
      ) : shown.length === 0 ? (
        <EmptyState>{ofKind.length === 0 ? t("authoring.library.empty") : t("authoring.library.noMatch")}</EmptyState>
      ) : (
        <ul className={compact ? "space-y-1" : "space-y-2"}>
          {shown.map((item) => <ItemRow key={`${item.reference} ${item.proposedIn?.changeSetId ?? "main"}`} item={item} compact={compact} />)}
        </ul>
      )}
    </>
  );
}

function ItemRow({ item, detail, compact }: { item: Pick<LibraryItem, "name" | "reference" | "proposedIn">; detail?: ReactNode; compact: boolean }) {
  const { t } = useTranslation();
  const { itemReference } = useParams();
  const current = itemReference === item.reference;
  return (
    <li>
      <Link
        to={appPaths.item(item.reference)}
        aria-current={current ? "page" : undefined}
        className={classNames("app-card block space-y-0.5 hover:shadow", compact ? "p-2" : "p-3", current ? "app-nav-item-active" : "")}
      >
        <span className="flex items-start gap-2">
          <span className="app-title min-w-0 flex-1 text-sm font-semibold">{item.name}</span>
          {item.proposedIn === null ? null : <Chip size="compact" className="shrink-0">{t("authoring.library.proposed")}</Chip>}
        </span>
        {item.proposedIn === null ? null : <span className="app-text-muted block truncate text-xs">{t("authoring.library.proposedIn", { title: item.proposedIn.title })}</span>}
        {detail}
      </Link>
    </li>
  );
}
