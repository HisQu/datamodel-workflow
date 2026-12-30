import { useId } from "react";
import { useTranslation } from "react-i18next";
import { spaced } from "../../api/content/processTermWords";
import type { SaveCandidate } from "../../api/content/workflowSavesApi";
import FieldGroup from "../../ui/forms/FieldGroup";
import OptionLabel from "../../ui/forms/OptionLabel";

/** The values a picked step was given that may become defaults (R-8), each whole beside its box or beneath it. */
export default function KeepAsDefaults({
  candidate: { entry, given },
  kept,
  onChange,
}: {
  candidate: SaveCandidate;
  kept: readonly string[];
  onChange: (kept: readonly string[]) => void;
}) {
  const { t } = useTranslation();
  const id = useId();
  const legend = (
    <>
      {t("workflowSaving.keep")}
      <span className="sr-only"> ({t("threads.log.entry", { entry })})</span>
    </>
  );
  const shown = { yes: t("authoring.step.human.yes"), no: t("authoring.step.human.no") };
  return (
    <FieldGroup legend={legend} className="basis-full">
      {given.map(({ name, label, value, kind }) =>
        value === null ? null : (
          <div key={name} className="flex flex-wrap gap-x-2 pl-5 text-xs">
            <OptionLabel size="small" align="start" className="-ml-5">
              <input
                type="checkbox"
                checked={kept.includes(name)}
                aria-describedby={`${id}-${name}`}
                onChange={(event) => {
                  onChange(event.target.checked ? [...kept, name] : kept.filter((other) => other !== name));
                }}
              />
              {label}
            </OptionLabel>
            <span id={`${id}-${name}`} className="app-text-muted min-w-0 whitespace-pre-wrap [overflow-wrap:anywhere]">
              {kind === "yes_no" ? shown[value === "true" ? "yes" : "no"] : kind === "choice" ? spaced(value) : value}
            </span>
          </div>
        ),
      )}
    </FieldGroup>
  );
}
