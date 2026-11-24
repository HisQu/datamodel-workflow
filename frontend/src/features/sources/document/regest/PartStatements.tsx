import { EyeIcon } from "@heroicons/react/24/outline";
import { useContext, useEffect, useRef, type MouseEvent, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { EvidenceFocus } from "../../../annotation/textEvidence";
import { AskInChatButton, SelectionToChat } from "../../../chatReferences";
import type { AboxViewProfile, ShownStatement, StatementCardShape } from "../../../knowledgeData/abox/aboxViewModel";
import { DetailLevelContext } from "../../../knowledgeData";
import type { TermCards } from "../../../ontology";
import StatementSummary, { type StatementReferences, type ValueReadings } from "../../../knowledgeData/abox/StatementSummary";
import IconButton from "../../../../ui/buttons/IconButton";
import { classNames } from "../../../../ui/styles/classNames";
import { itemKeys, type PlacedStatement } from "./regestParts";

interface PartStatementsProps {
  /** The part's statements, each laid out, with those it shows by a value (`absorbNamedIndividuals`). */
  readonly items: readonly ShownStatement<PlacedStatement>[];
  /** The terms of the statements' project, by model version: `null` for one that could not be read. */
  readonly cards: ReadonlyMap<string, TermCards | null>;
  readonly focus: EvidenceFocus;
  /** The source control's action: choose the statement and move focus to its words; without, it chooses as a click. */
  readonly onRevealWords?: (keys: readonly string[]) => void;
  /** Where selecting a statement's words asks the agent about its result (F96); `undefined` without a project. */
  readonly askInProject: string | undefined;
  /** What a statement's line also shows. */
  readonly extra: ((statement: PlacedStatement) => ReactNode) | undefined;
  /** Each statement line's number, which its mark in the text also carries, by its statement's key; `null` for the
   * only one of its kind, which its kind names alone. */
  readonly numbers: ReadonlyMap<string, number | null>;
  /** How the project's profile reads one statement (Daniel's card); `null` shows it as written. */
  readonly shape: StatementCardShape | null;
  /** How its dates and amounts read as one value; without, as written. */
  readonly readings?: ValueReadings;
  /** The regest's statements by what each is about, so a value naming one reads as it; without, as written. */
  readonly references?: StatementReferences;
  /** The view each statement reads with, by its model version, and the links within its view's group (document-view.md
   * DV-4); where given, they take the place of `shape`, `readings` and `references`. */
  readonly views?: (modelCommit: string) => { readonly profile: AboxViewProfile; readonly references: StatementReferences };
}

/**
 * What the data says about one part of the text, beside it (O-1): each statement once, compact.
 * A statement not accepted, such as a proposal under review, is drawn apart from accepted ones
 * (F154). Pointing at one highlights its words in the text; its button, or a click on the line,
 * keeps them highlighted, and a kept statement offers to ask about its result (F96).
 * `data-statements` lets a click on the words find it again.
 */
export default function PartStatements({ items, cards, focus, onRevealWords, askInProject, extra, numbers, shape, readings, references, views }: PartStatementsProps) {
  const { t } = useTranslation();
  const viewOf = (item: (typeof items)[number]) => {
    const view = views?.(item.shown.modelCommit);
    if (view === undefined) return { shape, readings, references };
    const { profile } = view;
    return { shape: profile.statements, readings: { dates: profile.dates, amounts: profile.amounts }, references: view.references };
  };
  // Only statements stand in the column, as in Daniel's viewer. The rest follow under one fold, after them: lines that
  // are only evidence, such as the entry's structure, and, where the profile shapes cards, lines that only describe an
  // entity, a date or an archive reference, which the entity cards and the text heads show (usability rounds 3 and 4).
  // Daniel's levels: the essentials leave the fold out unless a line in it is chosen, technical opens it.
  const level = useContext(DetailLevelContext);
  const isStatement = (item: (typeof items)[number]) => item.layout.said.length > 0 && (viewOf(item).shape === null || numbers.has(item.shown.key));
  const evidenceOnly = items.filter((item) => !isStatement(item));
  // A line chosen from its words in the text opens the fold that holds it, so the other side is in view (O-1; Sol R7).
  const evidenceFold = useRef<HTMLDetailsElement>(null);
  const chosenInFold = evidenceOnly.some((item) => itemKeys(item).some((key) => focus.selected.has(key)));
  // Again whenever the fold comes back, as when the level returns from the essentials (Sol R11).
  useEffect(() => {
    if (chosenInFold && evidenceFold.current !== null) evidenceFold.current.open = true;
  }, [chosenInFold, level]);
  const lines = (shown: typeof items) => shown.map((item) => {
        const keys = itemKeys(item);
        const highlighted = keys.some((key) => focus.highlighted.has(key));
        const kept = keys.some((key) => focus.selected.has(key));
        const summary = <StatementSummary layout={item.layout} note={item.shown.statement.note} modelCommit={item.shown.modelCommit} cards={cards.get(item.shown.modelCommit) ?? null} number={numbers.get(item.shown.key) ?? null} {...viewOf(item)} />;
        const subject = { reference: item.shown.source, name: t("chatReferences.statements") };
        // A click on the line keeps it; one on a term, an action or the evidence's fold inside it does only that.
        const keepOnClick = (event: MouseEvent) => {
          if (event.target instanceof Element && event.target.closest("a, button, summary") !== null) return;
          focus.onSelect(keys);
        };
        return (
          <li
            key={item.shown.key}
            data-statements={keys.join(" ")}
            onMouseEnter={() => { focus.onPoint(keys); }}
            onMouseLeave={() => { focus.onPoint(null); }}
            onClick={keepOnClick}
            className={classNames("flex cursor-pointer scroll-mt-16 items-start gap-2 rounded px-2 py-1", !item.shown.accepted && "app-statement-proposed", highlighted && "app-evidence-focused")}
          >
            <div className="min-w-0 flex-1 space-y-1">
              {item.shown.accepted ? null : <span className="sr-only">{t("sources.document.regest.proposed")}</span>}
              {askInProject === undefined ? summary : <SelectionToChat projectId={askInProject} subject={subject}>{summary}</SelectionToChat>}
              {extra?.(item.shown)}
              {kept && askInProject !== undefined ? <AskInChatButton projectId={askInProject} subject={subject} /> : null}
            </div>
            <IconButton
              label={t("sources.document.added.showInText")}
              title={t("sources.document.added.showInText")}
              aria-pressed={kept}
              onClick={() => { (onRevealWords ?? focus.onSelect)(keys); }}
              onFocus={() => { focus.onPoint(keys); }}
              onBlur={() => { focus.onPoint(null); }}
              className="h-7 w-7 shrink-0"
            >
              <EyeIcon className="h-4 w-4" aria-hidden="true" />
            </IconButton>
          </li>
        );
      });
  return (
    <ul className="space-y-1 text-sm">
      {lines(items.filter(isStatement))}
      {evidenceOnly.length === 0 || (level === "essentials" && !chosenInFold) ? null : (
        // Apart from the cards, under a rule, so it reads as no card's part (usability round 5); it says what it holds.
        <li className="mt-2 border-t border-[var(--app-border)] pt-1">
          <details ref={evidenceFold} className="space-y-1" open={level === "technical" ? true : undefined}>
            <summary className="app-text-muted w-fit cursor-pointer text-xs">{t("sources.document.regest.moreLines", { count: evidenceOnly.length })}</summary>
            <ul className="space-y-1">{lines(evidenceOnly)}</ul>
          </details>
        </li>
      )}
    </ul>
  );
}
