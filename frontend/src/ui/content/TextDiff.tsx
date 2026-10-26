import { useTranslation } from "react-i18next";
import { withCollapsedContext, type DiffLine } from "../../shared/diff/lineDiff";
import { classNames } from "../styles/classNames";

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
          <p key={index} className="app-diff-default px-2 py-0.5 italic">
            {t("common.unchangedLines", { count: row.count })}
          </p>
        ) : (
          <p
            key={index}
            className={classNames(
              "whitespace-pre-wrap break-words px-2",
              row.kind === "added" && "app-diff-existing",
              row.kind === "removed" && "app-diff-new",
            )}
          >
            <span aria-hidden={true} className="select-none">{row.kind === "added" ? "+ " : row.kind === "removed" ? "− " : "  "}</span>
            {row.kind === "added" ? <span className="sr-only">{t("common.addedLine")} </span> : null}
            {row.kind === "removed" ? <span className="sr-only">{t("common.removedLine")} </span> : null}
            {row.text === "" ? " " : row.text}
          </p>
        ),
      )}
    </div>
  );
}
