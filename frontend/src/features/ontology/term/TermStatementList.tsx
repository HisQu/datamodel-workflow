import { useTranslation } from "react-i18next";
import type { TermStatement } from "../../../api/content/ontologyApi";
import AppButton from "../../../ui/buttons/AppButton";
import { compactIri } from "../viewer/types";
import { PREDICATE_NAME_KEYS, reflowText } from "./statementText";
import Chip from "../../../ui/feedback/Chip";

interface TermStatementListProps {
  statements: readonly TermStatement[];
  emptyText: string;
  /** The properties the section stands for: statements by them don't name their property. */
  usualPredicates: ReadonlySet<string>;
  /** Offered per statement when the user may propose a change. */
  editLabel?: string | undefined;
  onEdit?: ((statement: TermStatement) => void) | undefined;
  /** Whether the project can change this statement; all, unless said. */
  isEditable?: ((statement: TermStatement) => boolean) | undefined;
}

/** Labels or definitions, reflowed, each with its language and, if not the usual one, the
 * property that states it, by name with the IRI on hover. */
export default function TermStatementList({ statements, emptyText, usualPredicates, editLabel, onEdit, isEditable }: TermStatementListProps) {
  const { t } = useTranslation();
  if (statements.length === 0) {
    return <p className="app-text-muted text-sm">{emptyText}</p>;
  }
  return (
    <ul className="space-y-1.5">
      {statements.map((statement) => {
        const predicateKey = PREDICATE_NAME_KEYS[statement.predicate];
        return (
          <li key={`${statement.predicate} ${statement.language ?? ""} ${statement.text}`} className="app-text flex flex-wrap items-start gap-2 text-sm">
            <span className="min-w-0 flex-1 whitespace-pre-line break-words">{reflowText(statement.text)}</span>
            {statement.language !== null ? <Chip>{statement.language}</Chip> : null}
            {usualPredicates.has(statement.predicate) ? null : (
              <span className="app-text-muted text-xs" title={statement.predicate}>
                {predicateKey !== undefined ? t(`ontologyViewer.predicates.${predicateKey}`) : compactIri(statement.predicate)}
              </span>
            )}
            {onEdit !== undefined && editLabel !== undefined && (isEditable?.(statement) ?? true) ? (
              <AppButton
                type="button"
                variant="ghost"
                size="xs"
                aria-label={t("ontologyViewer.proposals.editStatement", { text: statement.text })}
                onClick={() => {
                  onEdit(statement);
                }}
              >
                {editLabel}
              </AppButton>
            ) : null}
          </li>
        );
      })}
    </ul>
  );
}
