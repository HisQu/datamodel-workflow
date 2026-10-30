import { useTranslation } from "react-i18next";
import type { EvidenceFocus } from "../../../annotation/textEvidence";
import { SelectionToChat } from "../../../chatReferences";
import type { Individual, ShownStatement } from "../../../knowledgeData/abox/aboxViewModel";
import StatementSummary from "../../../knowledgeData/abox/StatementSummary";
import { classNames } from "../../../../ui/styles/classNames";
import type { PlacedStatement } from "./regestParts";

interface PartStatementsProps {
  /** The part's statements, each with those it shows by a value (`absorbNamedIndividuals`). */
  readonly items: readonly ShownStatement<PlacedStatement>[];
  readonly individuals: readonly Individual[];
  readonly focus: EvidenceFocus;
  /** Where selecting a statement's words asks the agent about its result (F96); `undefined` without a project. */
  readonly askInProject: string | undefined;
}

/** The keys an item answers for: its own statement and those it shows by a value. */
export function itemKeys(item: ShownStatement<PlacedStatement>): string[] {
  return [item.shown.key, ...item.absorbed.map((absorbed) => absorbed.key)];
}

/**
 * What the data says about one part of the text, beside it (O-1): each statement once, compact.
 * Pointing at one, or focusing it, highlights its words in the text; clicking keeps them
 * highlighted. Selecting its words asks the agent about the result it belongs to (F96).
 * `data-statements` lets a click on the words find it again.
 */
export default function PartStatements({ items, individuals, focus, askInProject }: PartStatementsProps) {
  const { t } = useTranslation();
  return (
    <ul className="space-y-1 text-sm">
      {items.map((item) => {
        const keys = itemKeys(item);
        const highlighted = keys.some((key) => focus.highlighted.has(key));
        const summary = <StatementSummary statement={item.shown.statement} individuals={individuals} modelCommit={item.shown.modelCommit} />;
        return (
          <li
            key={item.shown.key}
            data-statements={keys.join(" ")}
            tabIndex={0}
            onMouseEnter={() => { focus.onPoint(keys); }}
            onMouseLeave={() => { focus.onPoint(null); }}
            onFocus={() => { focus.onPoint(keys); }}
            onBlur={() => { focus.onPoint(null); }}
            onClick={() => { focus.onSelect(keys); }}
            className={classNames("cursor-pointer rounded px-2 py-1 outline-none focus-visible:ring-2 focus-visible:ring-[var(--app-focus-ring)]", highlighted && "app-evidence-focused")}
          >
            {askInProject === undefined ? summary : (
              <SelectionToChat projectId={askInProject} subject={{ reference: item.shown.source, name: t("chatReferences.statements") }}>{summary}</SelectionToChat>
            )}
          </li>
        );
      })}
    </ul>
  );
}
