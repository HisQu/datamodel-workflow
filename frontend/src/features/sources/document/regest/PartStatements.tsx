import { EyeIcon, PencilSquareIcon } from "@heroicons/react/24/outline";
import type { TFunction } from "i18next";
import { Fragment, useContext, useEffect, useRef, type CSSProperties, type MouseEvent, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { InstanceStatement } from "../../../../api/knowledgeData/knowledgeDataDecoders";
import AppButton from "../../../../ui/buttons/AppButton";
import type { EvidenceFocus } from "../../../annotation/textEvidence";
import { AskInChatButton, CHAT_SELECTION_ITEM, SelectionToChat, useStatementCorrection } from "../../../chatReferences";
import type { AboxViewProfile, ShownStatement, StatementCardShape } from "../../../knowledgeData/abox/aboxViewModel";
import { DetailLevelContext } from "../../../knowledgeData";
import type { TermCards } from "../../../ontology";
import StatementSummary, { type StatementReferences, type ValueReadings } from "../../../knowledgeData/abox/StatementSummary";
import IconButton from "../../../../ui/buttons/IconButton";
import { classNames } from "../../../../ui/styles/classNames";
import { itemKeys, type PlacedStatement } from "./regestParts";
import StatementLinks, { type StatementLinking } from "./StatementLinks";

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
  /** Each line's number in reading order, by its statement's key, which its words in the text also carry. */
  readonly numbers: ReadonlyMap<string, number>;
  /** How the project's profile reads one statement (Daniel's card); `null` shows it as written. */
  readonly shape: StatementCardShape | null;
  /** How its dates and amounts read as one value; without, as written. */
  readonly readings?: ValueReadings;
  /** The regest's statements by what each is about, so a value naming one reads as it; without, as written. */
  readonly references?: StatementReferences;
  /** The view each statement reads with, by its model version, and the links within its view's group (document-view.md
   * DV-4); where given, they take the place of `shape`, `readings` and `references`. */
  readonly views?: (modelCommit: string) => { readonly profile: AboxViewProfile; readonly references: StatementReferences };
  /** The rows by which a card names other statements, and how it names them; without, none. */
  readonly links?: StatementLinking;
  /** Concluded from others (Daniel's *erschlossen*): drawn dashed. */
  readonly inferred?: boolean;
}

/**
 * What the data says about one part of the text, beside it (O-1): each statement once, compact.
 * A statement not accepted, such as a proposal under review, is drawn apart from accepted ones
 * (F154). Pointing at one highlights its words in the text; its button, or a click on the line,
 * keeps them highlighted, and a kept statement offers to ask about its result (F96).
 * `data-statements` lets a click on the words find it again.
 */
export default function PartStatements({ items, cards, focus, onRevealWords, askInProject, extra, numbers, shape, readings, references, views, links, inferred = false }: PartStatementsProps) {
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
  // On a result waiting for acceptance, a chosen statement is corrected with the agent that made it (N-A).
  const correction = useStatementCorrection();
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
        const colour = links?.colourOf(item.shown.key);
        const number = numbers.get(item.shown.key) ?? null;
        // The card's number leads to its words, as the source control; a line without one keeps the eye button.
        const action = { pressed: kept, label: t("sources.document.added.showInText"), onActivate: () => { (onRevealWords ?? focus.onSelect)(keys); }, onFocus: () => { focus.onPoint(keys); }, onBlur: () => { focus.onPoint(null); } };
        // A numbered card leads with its words, as Daniel's: it stands below the text, away from its marks. A conclusion has
        // none of its own.
        const words = number === null || inferred ? [] : [...item.shown.statement.evidence].sort((a, b) => a.start - b.start);
        const quote = words.length === 0 ? undefined : (
          <blockquote className="app-statement-quote">{words.map((span, index) => <Fragment key={index}>{index === 0 ? null : " "}<q>{span.quote}</q></Fragment>)}</blockquote>
        );
        const summary = <StatementSummary layout={item.layout} note={item.shown.statement.note} modelCommit={item.shown.modelCommit} cards={cards.get(item.shown.modelCommit) ?? null} number={number} numberAction={action} colour={colour} inferred={inferred} namedIn={(actor) => links?.namedIn?.(item.shown.key, actor) ?? []} quote={quote} {...viewOf(item)} />;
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
            {...{ [CHAT_SELECTION_ITEM]: "" }}
            onMouseEnter={() => { focus.onPoint(keys); }}
            onMouseLeave={() => { focus.onPoint(null); }}
            onClick={keepOnClick}
            style={colour === undefined ? undefined : ({ "--mark-color": colour } as CSSProperties)}
            className={classNames("app-statement-card flex cursor-pointer scroll-mt-16 items-start gap-2", inferred && "app-statement-card-inferred", !item.shown.accepted && "app-statement-proposed", highlighted && "app-evidence-focused")}
          >
            <div className="min-w-0 flex-1 space-y-1">
              {item.shown.accepted ? null : <span className="sr-only">{t("sources.document.regest.proposed")}</span>}
              {askInProject === undefined ? summary : <SelectionToChat projectId={askInProject} subject={subject}>{summary}</SelectionToChat>}
              {links === undefined ? null : <StatementLinks rows={links.rows(item.shown.key)} links={links} focus={focus} />}
              {extra?.(item.shown)}
              {!kept || askInProject === undefined ? null : correction === null ? <AskInChatButton projectId={askInProject} subject={subject} /> : (
                <AppButton variant="ghost" size="xs" onClick={() => { correction.correct(correctionOpening(item.shown.statement, t)); }}>
                  <PencilSquareIcon className="h-4 w-4" aria-hidden="true" />
                  {t("chatReferences.correct")}
                </AppButton>
              )}
            </div>
            {number !== null ? null : (
              <IconButton label={action.label} title={action.label} aria-pressed={kept} onClick={action.onActivate} onFocus={action.onFocus} onBlur={action.onBlur} className="h-7 w-7 shrink-0">
                <EyeIcon className="h-4 w-4" aria-hidden="true" />
              </IconButton>
            )}
          </li>
        );
      });
  return (
    // Cards the view shapes are compact, two to a row as Daniel's; a statement read without a view keeps the full width
    // its nested rows need.
    <ul className={classNames("grid items-start gap-2 text-sm", items.some((item) => viewOf(item).shape !== null) && "grid-cols-[repeat(auto-fill,minmax(min(100%,26rem),1fr))]")}>
      {lines(items.filter(isStatement))}
      {evidenceOnly.length === 0 || (level === "essentials" && !chosenInFold) ? null : (
        // Apart from the cards, under a rule, so it reads as no card's part (usability round 5); it says what it holds.
        <li className="col-span-full mt-2 border-t border-[var(--app-border)] pt-1">
          <details ref={evidenceFold} className="space-y-1" open={level === "technical" ? true : undefined}>
            <summary className="app-text-muted w-fit cursor-pointer text-xs">{t("sources.document.regest.moreLines", { count: evidenceOnly.length })}</summary>
            <ul className="space-y-1">{lines(evidenceOnly)}</ul>
          </details>
        </li>
      )}
    </ul>
  );
}

/** The correction request's opening: the statement by the words it rests on, which the agent's result holds too. */
function correctionOpening(statement: InstanceStatement, t: TFunction): string {
  const words = [...statement.evidence].sort((a, b) => a.start - b.start).map((span) => span.quote);
  return words.length === 0 ? t("chatReferences.correctStatement") : t("chatReferences.correctQuoted", { quote: words.join(" … ") });
}
