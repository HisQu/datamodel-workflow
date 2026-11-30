import { ChevronDownIcon, ChevronUpDownIcon, ChevronUpIcon, FunnelIcon, XMarkIcon } from "@heroicons/react/24/outline";
import { useId, useState, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";
import { termLabel } from "../../../api/content/processTermWords";
import { WHOLE_TEXT, type AttachedFilter, type SearchIn, type SearchScoring } from "../../../api/content/searchApi";
import { iriLocalName } from "../../../shared/references/shortReferences";
import AppButton from "../../../ui/buttons/AppButton";
import Chip from "../../../ui/feedback/Chip";
import EmptyState from "../../../ui/feedback/EmptyState";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import Field from "../../../ui/forms/Field";
import FieldGroup from "../../../ui/forms/FieldGroup";
import OptionLabel from "../../../ui/forms/OptionLabel";
import SuggestionList from "../../../ui/forms/SuggestionList";
import { nextSuggestionIndex, suggestionOptionId } from "../../../ui/forms/suggestionNavigation";
import SegmentedControl from "../../../ui/navigation/SegmentedControl";
import { FORM_COMPACT_CONTROL_CLASS, FORM_INLINE_SELECT_CLASS } from "../../../ui/styles/formStyles";
import type { CorpusSummary } from "../../../api/content/corporaApi";
import { segmentNamer } from "../../../shared/formatting/segmentNames";
import {
  chosenFacets,
  facetsIn,
  findFacets,
  kindChoiceOf,
  withAcceptedOnly,
  withFacet,
  withKindChoice,
  withLabelPlace,
  withoutFacet,
  type AttachedFacet,
  type KindChoice,
} from "../attached/attachedFilter";
import { useAttachedChoices, type AttachedFilterChoices } from "../attached/useAttachedChoices";
import { filterCount, labelSegmentType, NO_SEARCH_FILTERS, segmentTypesOf, unitTypesOf, type SearchFilters } from "./searchFilters";

const ANY = "any";
const NOTHING = "nothing";
/** "Search in": a kind of segment is its name; neither value fits a name's pattern (`segmentation.py`). */
const WHOLE_DOCUMENT = "";
const STATEMENTS = ":statements";

interface SearchFilterControlsProps {
  projectId: string;
  filters: SearchFilters;
  /**
   * The corpora searched: the kinds of segment they declare (F141) and those that repeat, what a
   * hit can be (#218), named as they name them; without any, no such choice.
   */
  corpora: readonly Pick<CorpusSummary, "segmentTypes" | "segmentLabels" | "unitTypes">[];
  onFiltersChange: (filters: SearchFilters) => void;
}

/**
 * The search's filters behind one button that counts them (F88, F91, F141; Simeon's expert
 * search): the kind of segment searched, the order of the results (best match first, or
 * unweighted), which kind of data a document has (or none), accepted data only, and the labels
 * and model terms its data uses, chosen from a list that opens with the field. Each says what it
 * does in a mark beside its name (Johannes, 16 Nov). Kinds are named by the DMW process ontology;
 * segment types as the corpus names them.
 */
export default function SearchFilterControls({ projectId, filters, corpora, onFiltersChange }: SearchFilterControlsProps) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const panelId = useId();
  const count = filterCount(filters);
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <AppButton size="xs" variant="secondary" className="gap-1" aria-expanded={open} aria-controls={open ? panelId : undefined} onClick={() => { setOpen(!open); }}>
          <FunnelIcon className="h-3.5 w-3.5" aria-hidden="true" />
          {t("search.attached.filters")}
          {count === 0 ? null : <Chip size="compact" tone="info">{count}</Chip>}
          {/* Open, it points up: the same button folds the panel away again (#209 2.2). */}
          {open ? <ChevronUpIcon className="h-3.5 w-3.5" aria-hidden="true" /> : <ChevronDownIcon className="h-3.5 w-3.5" aria-hidden="true" />}
        </AppButton>
        {count === 0 ? null : (
          <AppButton size="xs" variant="ghost" onClick={() => { onFiltersChange(NO_SEARCH_FILTERS); }}>
            {t("search.attached.clear")}
          </AppButton>
        )}
      </div>
      {open ? <FilterPanel id={panelId} projectId={projectId} filters={filters} corpora={corpora} onFiltersChange={onFiltersChange} /> : null}
    </div>
  );
}

function FilterPanel({ id, projectId, filters, corpora, onFiltersChange }: SearchFilterControlsProps & { id: string }) {
  const { t, i18n } = useTranslation();
  const segmentTypes = segmentTypesOf(corpora);
  const unitTypes = unitTypesOf(corpora);
  const nameSegment = segmentNamer(corpora, i18n.language);
  const { state, reload } = useAttachedChoices(projectId);
  const changeAttached = (attached: AttachedFilter) => { onFiltersChange({ ...filters, attached }); };
  // Statements are offered only where documents have some to search, or while they are searched.
  const offersStatements = filters.searchIn.kind === "statements" || (state.status === "loaded" && state.value.statedDocuments > 0);
  return (
    <div id={id} role="group" aria-label={t("search.attached.filters")} className="app-surface space-y-3 rounded border p-2">
      {unitTypes.length === 0 && filters.unit === null ? null : (
        // A hit unit is found by its whole text and its context, so it searches the whole document's text.
        <HitUnitField unitTypes={unitTypes} nameSegment={nameSegment} unit={filters.unit} onChange={(unit) => { onFiltersChange({ ...filters, unit, searchIn: unit === null ? filters.searchIn : WHOLE_TEXT }); }} />
      )}
      {segmentTypes.length === 0 && !offersStatements ? null : (
        // A kind of segment or the statements find whole documents (#218), so either sets the hits back to documents.
        <SearchInField segmentTypes={segmentTypes} nameSegment={nameSegment} offersStatements={offersStatements} searchIn={filters.searchIn} onChange={(searchIn) => { onFiltersChange({ ...filters, searchIn, unit: searchIn.kind === "text" && searchIn.segmentType === null ? filters.unit : null }); }} />
      )}
      {filters.searchIn.kind === "statements" ? null : (
        <OrderField scoring={filters.scoring} onChange={(scoring) => { onFiltersChange({ ...filters, scoring }); }} />
      )}
      {state.status !== "loaded" ? (
        <LoadStatus state={state} loadingLabel={t("common.loading")} onRetry={reload} compact />
      ) : (
        <>
          <KindField choices={state.value} filter={filters.attached} onFilterChange={changeAttached} />
          <OptionLabel size="small">
            <input type="checkbox" checked={filters.attached.acceptedOnly} onChange={(event) => { changeAttached(withAcceptedOnly(filters.attached, event.target.checked)); }} />
            {t("search.attached.acceptedOnly")}
          </OptionLabel>
          {filters.attached.kind === "nothing" ? null : (
            <FacetChooser facets={state.value.facets} segmentType={labelSegmentType(filters)} nameSegment={nameSegment} filter={filters.attached} onFilterChange={changeAttached} />
          )}
        </>
      )}
    </div>
  );
}

interface SearchInFieldProps {
  segmentTypes: readonly string[];
  nameSegment: (segmentType: string) => string;
  offersStatements: boolean;
  searchIn: SearchIn;
  onChange: (searchIn: SearchIn) => void;
}

/**
 * Where the words are searched (F141): the whole document, one kind of segment such as the head,
 * or what the statements attached to the documents say (Simeon's "Search T-/A-boxes").
 */
function SearchInField({ segmentTypes, nameSegment, offersStatements, searchIn, onChange }: SearchInFieldProps) {
  const { t } = useTranslation();
  const chosen = searchIn.kind === "statements" ? STATEMENTS : (searchIn.segmentType ?? WHOLE_DOCUMENT);
  const choose = (value: string) => {
    onChange(value === STATEMENTS ? { kind: "statements" } : { kind: "text", segmentType: value === WHOLE_DOCUMENT ? null : value });
  };
  return (
    <Field label={t("search.filters.segment")} explanation={t("search.filters.segmentAbout")}>
      {(control) => (
        <select {...control} data-filter="segment" value={chosen} className={FORM_COMPACT_CONTROL_CLASS} onChange={(event) => { choose(event.target.value); }}>
          <option value={WHOLE_DOCUMENT}>{t("search.filters.wholeDocument")}</option>
          {segmentTypes.map((each) => <option key={each} value={each}>{nameSegment(each)}</option>)}
          {offersStatements ? <option value={STATEMENTS}>{t("search.filters.statements")}</option> : null}
        </select>
      )}
    </Field>
  );
}

/** What one hit is (#218): the whole document, or one segment of a kind that repeats, as a register's subentry with its head. */
function HitUnitField({ unitTypes, nameSegment, unit, onChange }: { unitTypes: readonly string[]; nameSegment: (segmentType: string) => string; unit: string | null; onChange: (unit: string | null) => void }) {
  const { t } = useTranslation();
  return (
    <Field label={t("search.filters.hits")} explanation={t("search.filters.hitsAbout")}>
      {(control) => (
        <select {...control} data-filter="unit" value={unit ?? WHOLE_DOCUMENT} className={FORM_COMPACT_CONTROL_CLASS} onChange={(event) => { onChange(event.target.value === WHOLE_DOCUMENT ? null : event.target.value); }}>
          <option value={WHOLE_DOCUMENT}>{t("search.filters.wholeDocuments")}</option>
          {unitTypes.map((each) => <option key={each} value={each}>{nameSegment(each)}</option>)}
        </select>
      )}
    </Field>
  );
}

/**
 * The order of the results (R-1): the best match first by BM25, or each match counting the same
 * (Simeon's `constant`); both named in plain words, what each does beside them (Johannes, 16 Nov:
 * the checkbox "jedes wort zählt gleich" was ambiguous).
 */
function OrderField({ scoring, onChange }: { scoring: SearchScoring; onChange: (scoring: SearchScoring) => void }) {
  const { t } = useTranslation();
  const name = t("search.filters.order");
  return (
    <FieldGroup legend={name} explanation={t("search.filters.orderAbout")}>
      <SegmentedControl<SearchScoring>
        label={name}
        selected={scoring}
        onSelect={onChange}
        options={[
          { key: "bm25", label: t("search.filters.bestFirst") },
          { key: "constant", label: t("search.filters.unranked") },
        ]}
      />
    </FieldGroup>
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
    <Field label={t("search.attached.kind")} explanation={t("search.attached.kindAbout")}>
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

/**
 * Choose a label or term (F141; WAI-ARIA APG combobox, W-10's one suggestion list): a field that
 * reads as a dropdown and lists every choice as soon as it has the focus, narrowing them while
 * typing, as a select with a filter does; the chosen ones beneath, each removable. Searched in a
 * kind of segment, it offers what lies there, yet shows every choice that still filters.
 */
function FacetChooser({ facets, segmentType, nameSegment, filter, onFilterChange }: { facets: readonly AttachedFacet[]; segmentType: string | null; nameSegment: (segmentType: string) => string; filter: AttachedFilter; onFilterChange: (filter: AttachedFilter) => void }) {
  const { t } = useTranslation();
  const listId = useId();
  const [text, setText] = useState("");
  const [listed, setListed] = useState(false);
  const [activeIndex, setActiveIndex] = useState(0);
  const offered = findFacets(facetsIn(facets, segmentType), filter, text);
  const active = Math.min(activeIndex, Math.max(offered.length - 1, 0));
  const chosen = chosenFacets(facets, filter);
  const choose = (facet: AttachedFacet) => {
    onFilterChange(withFacet(filter, facet));
    setText("");
    setActiveIndex(0);
  };
  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    const next = nextSuggestionIndex(event.key, active, offered.length);
    const picked = offered[active];
    if (next !== null) { setListed(true); setActiveIndex(next); }
    else if (event.key === "Enter" && listed && picked !== undefined) choose(picked);
    else if (event.key === "Escape" && listed) setListed(false);
    else return;
    event.preventDefault();
  };
  return (
    <div className="space-y-2">
      <Field label={t("search.attached.facets")} explanation={t("search.attached.facetsAbout")}>
        {(control) => (
          <div className="relative">
            <input
              {...control}
              type="text"
              role="combobox"
              autoComplete="off"
              aria-autocomplete="list"
              aria-expanded={listed}
              aria-controls={listId}
              aria-activedescendant={!listed || offered.length === 0 ? undefined : suggestionOptionId(listId, active)}
              value={text}
              placeholder={t("search.attached.facetsPlaceholder")}
              className={`${FORM_COMPACT_CONTROL_CLASS} pr-7`}
              onFocus={() => { setListed(true); }}
              onBlur={() => { setListed(false); }}
              onChange={(event) => { setText(event.target.value); setListed(true); setActiveIndex(0); }}
              onKeyDown={onKeyDown}
            />
            <ChevronUpDownIcon className="app-text-muted pointer-events-none absolute right-2 top-1/2 h-4 w-4 -translate-y-1/2" aria-hidden="true" />
          </div>
        )}
      </Field>
      {!listed ? null : offered.length === 0 ? (
        <EmptyState size="small">{t("search.attached.noFacets")}</EmptyState>
      ) : (
        <SuggestionList
          id={listId}
          label={t("search.attached.facets")}
          items={offered}
          activeIndex={active}
          itemKey={(facet) => `${facet.kind}:${facet.value}`}
          renderItem={(facet) => <FacetRow facet={facet} />}
          onChoose={choose}
          placement="inPanel"
        />
      )}
      {chosen.length === 0 ? null : (
        <ul className="flex flex-wrap gap-1" aria-label={t("search.attached.chosen")}>
          {/* A chip never reaches past the panel, however long its label: its parts wrap (Johannes, 16 Nov). */}
          {chosen.map(({ facet, value, segmentType: placed }) => (
            <li key={`${facet.kind}:${value}`} className="min-w-0 max-w-full">
              <Chip size="small" tone="info" title={facet.kind === "term" ? facet.value : undefined} className="max-w-full flex-wrap">
                <span className="min-w-0 [overflow-wrap:anywhere]">{facet.name}</span>
                {/* The place and the remove button stay together: a narrow chip breaks after the name. */}
                <span className="inline-flex min-w-0 max-w-full items-center gap-1">
                  {Object.keys(facet.segments).length === 0 ? null : (
                    <select
                      aria-label={t("search.attached.labelPlace", { name: facet.name })}
                      className={FORM_INLINE_SELECT_CLASS}
                      value={placed ?? ""}
                      onChange={(event) => { onFilterChange(withLabelPlace(filter, value, event.target.value === "" ? null : event.target.value)); }}
                    >
                      <option value="">{t("search.attached.placeSearched")}</option>
                      {Object.entries(facet.segments).map(([type, documents]) => <option key={type} value={type}>{`${nameSegment(type)} (${String(documents)})`}</option>)}
                    </select>
                  )}
                  <button type="button" className="app-icon-button -mr-1 shrink-0" aria-label={t("search.attached.remove", { name: facet.name })} onClick={() => { onFilterChange(withoutFacet(filter, { kind: facet.kind, value })); }}>
                    <XMarkIcon className="h-3 w-3" aria-hidden="true" />
                  </button>
                </span>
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
      <span className="min-w-0 flex-1 [overflow-wrap:anywhere]">{facet.name}</span>
      <span className="app-text-muted shrink-0 text-xs">{t(facet.kind === "label" ? "search.attached.label" : "search.attached.term")}</span>
      <span className="app-text-muted shrink-0 text-xs tabular-nums">{facet.documents}</span>
    </span>
  );
}
