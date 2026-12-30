import { useTranslation } from "react-i18next";
import { classNames } from "../../../ui/styles/classNames";
import ItemReferenceName from "../ItemReferenceName";
import { isVersionReference } from "../itemReferences";
import { settingValueText } from "../tool/settingWords";
import type { FieldChange } from "../../../shared/diff/fieldDiff";
import ChangeRow from "../../../ui/content/ChangeRow";

/** A field-level diff as `path: old → new`, one line per leaf (AU-8); `named`: under names people read, whole. */
export default function FieldChangeList({
  changes,
  className,
  named = false,
}: {
  changes: readonly FieldChange[];
  className?: string;
  named?: boolean;
}) {
  const { t } = useTranslation();
  if (changes.length === 0) {
    return <p className={classNames("app-text-muted text-sm", className ?? "")}>{t("authoring.diff.noChanges")}</p>;
  }
  return (
    <ul className={classNames("space-y-0.5 text-sm", className ?? "")} aria-label={t("authoring.diff.fieldChanges")}>
      {changes.map((change) => (
        <ChangeRow
          key={`${change.kind} ${change.path}`}
          kind={change.kind}
          className={named ? "whitespace-pre-wrap [overflow-wrap:anywhere]" : ""}
        >
          <span className={named ? "font-medium" : "font-mono text-xs"}>
            {change.path === "" ? t("authoring.diff.whole") : change.path}
          </span>
          {": "}
          {change.kind === "added" ? <FieldValue value={change.after} whole={named} /> : null}
          {change.kind === "removed" ? <FieldValue value={change.before} whole={named} /> : null}
          {change.kind === "changed" ? (
            <>
              <FieldValue value={change.before} whole={named} />
              <span aria-label={t("authoring.diff.becomes")}> → </span>
              <FieldValue value={change.after} whole={named} />
            </>
          ) : null}
        </ChangeRow>
      ))}
    </ul>
  );
}

/** A leaf: a pinned reference by name, text as it is, yes or no, anything else as compact JSON; cut unless `whole`. */
function FieldValue({ value, whole }: { value: unknown; whole: boolean }) {
  const { t } = useTranslation();
  if (typeof value === "string" && isVersionReference(value)) {
    return <ItemReferenceName reference={value} fallback={whole ? t("threads.entry.item") : undefined} />;
  }
  if (whole && typeof value === "boolean") return settingValueText(value, t);
  const members: readonly unknown[] = whole && Array.isArray(value) ? value : [];
  if (members.some((member) => typeof member === "string" && isVersionReference(member)))
    return members.map((member, index) => (
      <span key={index}>
        {index === 0 ? "" : ", "}
        <FieldValue value={member} whole />
      </span>
    ));
  const text = typeof value === "string" ? value : JSON.stringify(value);
  const cut = !whole && text.length > 160;
  const shown = cut ? `${text.slice(0, 157)}…` : text;
  return (
    <span className={typeof value === "string" ? "" : "font-mono text-xs"} title={cut ? text : undefined}>
      {typeof value === "string" ? `“${shown}”` : shown}
    </span>
  );
}
