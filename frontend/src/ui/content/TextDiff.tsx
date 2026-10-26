import { useTranslation } from "react-i18next";
import { withCollapsedContext, type DiffLine } from "../../shared/diff/lineDiff";
import { changeToneClass } from "../styles/changeStyles";
import { classNames } from "../styles/classNames";
import { ChangeMark } from "./ChangeRow";

/** Unchanged lines shown next to each change; longer unchanged runs fold. */
const CONTEXT_LINES = 3;

/**
 * A line diff: removed lines marked "−" in the danger colour, added lines "+" in the success
 * colour, unchanged runs folded to their count. The one rendering of a text diff; the
 * theme's diff classes are those of the review's triple lists.
 */
export default function TextDiff({ lines, label }: { lines: readonly DiffLine[]; label: string }) {
  const { t } = useTranslation();
  return (
    <div className="app-code-panel max-h-96 overflow-auto py-1 font-mono text-xs" role="group" aria-label={label}>
      {withCollapsedContext(lines, CONTEXT_LINES).map((row, index) =>
        row.kind === "collapsed" ? (
          <p key={index} className={classNames(changeToneClass("unchanged"), "px-2 py-0.5 italic")}>
            {t("common.unchangedLines", { count: row.count })}
          </p>
        ) : (
          <p
            key={index}
            className={classNames(
              "whitespace-pre-wrap break-words px-2",
              changeToneClass(row.kind),
            )}
          >
            <ChangeMark kind={row.kind} />
            {row.text === "" ? " " : row.text}
          </p>
        ),
      )}
    </div>
  );
}
