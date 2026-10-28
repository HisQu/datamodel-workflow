import { FunnelIcon, XMarkIcon } from "@heroicons/react/24/outline";
import { useId, useState, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";
import { termLabel } from "../../../api/content/processTermWords";
import { ANY_ATTACHED, type AttachedFilter } from "../../../api/content/searchApi";
import { iriLocalName } from "../../../shared/references/shortReferences";
import AppButton from "../../../ui/buttons/AppButton";
import Chip from "../../../ui/feedback/Chip";
import EmptyState from "../../../ui/feedback/EmptyState";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Field from "../../../ui/forms/Field";
import OptionLabel from "../../../ui/forms/OptionLabel";
import SuggestionList from "../../../ui/forms/SuggestionList";
import { nextSuggestionIndex, suggestionOptionId } from "../../../ui/forms/suggestionNavigation";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import {
  findFacets,
  kindChoiceOf,
  narrowingCount,
  withAcceptedOnly,
  withFacet,
  withKindChoice,
  withoutFacet,
  type AttachedFacet,
  type KindChoice,
} from "./attachedFilter";
import { useAttachedChoices, type AttachedFilterChoices } from "./useAttachedChoices";

const ANY = "any";
const NOTHING = "nothing";

interface AttachedFilterControlsProps {
  projectId: string;
  filter: AttachedFilter;
  onFilterChange: (filter: AttachedFilter) => void;
}

/**
 * The search's filters by attached data (F88, F91), behind one button that counts them: which
 * kind of data a document has (or none), accepted data only, and the labels and model terms
 * its data uses, found by name. Kinds are named by the DMW process ontology.
 */
export default function AttachedFilterControls({ projectId, filter, onFilterChange }: AttachedFilterControlsProps) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const panelId = useId();
  const count = narrowingCount(filter);
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <AppButton size="xs" variant="secondary" className="gap-1" aria-expanded={open} aria-controls={open ? panelId : undefined} onClick={() => { setOpen(!open); }}>
          <FunnelIcon className="h-3.5 w-3.5" aria-hidden="true" />
          {t("search.attached.filters")}
          {count === 0 ? null : <Chip size="compact" tone="info">{count}</Chip>}
        </AppButton>
        {count === 0 ? null : (
          <AppButton size="xs" variant="ghost" onClick={() => { onFilterChange(ANY_ATTACHED); }}>
            {t("search.attached.clear")}
          </AppButton>
        )}
      </div>
      {open ? <FilterPanel id={panelId} projectId={projectId} filter={filter} onFilterChange={onFilterChange} /> : null}
    </div>
  );
}

function FilterPanel({ id, projectId, filter, onFilterChange }: AttachedFilterControlsProps & { id: string }) {
  const { t } = useTranslation();
  const { state, reload } = useAttachedChoices(projectId);
  return (
    <div id={id} role="group" aria-label={t("search.attached.filters")} className="app-surface space-y-3 rounded border p-2">
      {state.status !== "loaded" ? (
        <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact />
      ) : (
        <>
          <KindField choices={state.value} filter={filter} onFilterChange={onFilterChange} />
          <OptionLabel size="small">
            <input type="checkbox" checked={filter.acceptedOnly} onChange={(event) => { onFilterChange(withAcceptedOnly(filter, event.target.checked)); }} />
            {t("search.attached.acceptedOnly")}
          </OptionLabel>
          {filter.kind === "nothing" ? null : <FacetFinder facets={state.value.facets} filter={filter} onFilterChange={onFilterChange} />}
        </>
      )}
    </div>
  );
}

function KindField({ choices, filter, onFilterChange }: { choices: AttachedFilterChoices; filter: AttachedFilter; onFilterChange: (filter: AttachedFilter) => void }) {
  const { t } = useTranslation();
  const choice = kindChoiceOf(filter);
  const value = choice.kind === "class" ? choice.iri : choice.kind;
  const change = (selected: string) => {
    const next: KindChoice = selected === ANY ? { kind: "any" } : selected === NOTHING ? { kind: "nothing" } : { kind: "class", iri: selected };
    onFilterChange(withKindChoice(filter, next));
  };
  return (
    <Field label={t("search.attached.kind")}>
      {(control) => (
        <select {...control} value={value} className={FORM_COMPACT_CONTROL_CLASS} onChange={(event) => { change(event.target.value); }}>
          <option value={ANY}>{t("search.attached.anyKind")}</option>
          {choices.kinds.map((kind) => <option key={kind} value={kind}>{termLabel(kind, t) ?? iriLocalName(kind)}</option>)}
          <option value={NOTHING}>{t("search.attached.nothing")}</option>
        </select>
      )}
    </Field>
  );
}

/** Find a label or term by name and add it (W-10: the one suggestion list); the chosen ones beneath, each removable. */
function FacetFinder({ facets, filter, onFilterChange }: { facets: readonly AttachedFacet[]; filter: AttachedFilter; onFilterChange: (filter: AttachedFilter) => void }) {
  const { t } = useTranslation();
  const listId = useId();
  const [text, setText] = useState("");
  const [activeIndex, setActiveIndex] = useState(0);
  const found = findFacets(facets, filter, text);
  const active = Math.min(activeIndex, Math.max(found.length - 1, 0));
  const chosen = facets.filter((facet) => filter.kind === "with" && (facet.kind === "label" ? filter.labels : filter.terms).includes(facet.value));
  const choose = (facet: AttachedFacet) => {
    onFilterChange(withFacet(filter, facet));
    setText("");
    setActiveIndex(0);
  };
  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    const next = nextSuggestionIndex(event.key, active, found.length);
    const picked = found[active];
    if (next !== null) setActiveIndex(next);
    else if (event.key === "Enter" && picked !== undefined) choose(picked);
    else return;
    event.preventDefault();
  };
  return (
    <div className="space-y-2">
      <Field label={t("search.attached.facets")}>
        {(control) => (
          <input
            {...control}
            type="search"
            role="combobox"
            aria-autocomplete="list"
            aria-expanded={text !== ""}
            aria-controls={listId}
            aria-activedescendant={text === "" || found.length === 0 ? undefined : suggestionOptionId(listId, active)}
            value={text}
            placeholder={t("search.attached.facetsPlaceholder")}
            className={FORM_COMPACT_CONTROL_CLASS}
            onChange={(event) => { setText(event.target.value); setActiveIndex(0); }}
            onKeyDown={onKeyDown}
          />
        )}
      </Field>
      {text === "" ? null : found.length === 0 ? (
        <EmptyState size="small">{t("search.attached.noFacets")}</EmptyState>
      ) : (
        <SuggestionList
          id={listId}
          label={t("search.attached.facets")}
          items={found}
          activeIndex={active}
          itemKey={(facet) => `${facet.kind}:${facet.value}`}
          renderItem={(facet) => <FacetRow facet={facet} />}
          onChoose={choose}
          placement="inPanel"
        />
      )}
      {chosen.length === 0 ? null : (
        <ul className="flex flex-wrap gap-1" aria-label={t("search.attached.chosen")}>
          {chosen.map((facet) => (
            <li key={`${facet.kind}:${facet.value}`}>
              <Chip size="small" tone="info" title={facet.kind === "term" ? facet.value : undefined}>
                {facet.name}
                <button type="button" className="app-icon-button -mr-1" aria-label={t("search.attached.remove", { name: facet.name })} onClick={() => { onFilterChange(withoutFacet(filter, facet)); }}>
                  <XMarkIcon className="h-3 w-3" aria-hidden="true" />
                </button>
              </Chip>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function FacetRow({ facet }: { facet: AttachedFacet }) {
  const { t } = useTranslation();
  return (
    <span className="flex min-w-0 items-baseline gap-2" title={facet.kind === "term" ? facet.value : undefined}>
      <span className="min-w-0 flex-1 truncate">{facet.name}</span>
      <span className="app-text-muted shrink-0 text-xs">{t(facet.kind === "label" ? "search.attached.label" : "search.attached.term")}</span>
      <span className="app-text-muted shrink-0 text-xs tabular-nums">{facet.documents}</span>
    </span>
  );
}
