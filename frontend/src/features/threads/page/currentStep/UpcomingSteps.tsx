import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useThreadContext } from "../threadPageContext";
import type { UpcomingStep } from "./stepFocus";
import AppButton from "../../../../ui/buttons/AppButton";

/** Upcoming steps shown before "Show all". */
const SHOWN = 3;

/**
 * The steps after the current one, as quiet rows under the message box (F33, R-11): each
 * with how it starts. Looking at one runs nothing.
 */
export default function UpcomingSteps({ upcoming }: { upcoming: readonly UpcomingStep[] }) {
  const { t } = useTranslation();
  const { stepName } = useThreadContext();
  const [all, setAll] = useState(false);
  if (upcoming.length === 0) {
    return null;
  }
  const shown = all ? upcoming : upcoming.slice(0, SHOWN);
  return (
    <section aria-label={t("threads.current.upcoming.label")} className="app-text-muted space-y-0.5 px-1 text-xs">
      <ol className="space-y-0.5">
        {shown.map((step, index) => (
          <li key={step.stepKey} className="flex flex-wrap gap-x-1.5">
            <span>{index === 0 ? t("threads.current.upcoming.next") : t("threads.current.upcoming.then")}</span>
            <span className="app-text">{stepName(step.stepKey)}</span>
            {step.start === null ? null : <span>· {t(`threads.current.upcoming.starts.${step.start}`)}</span>}
          </li>
        ))}
      </ol>
      {upcoming.length > SHOWN ? (
        <AppButton variant="ghost" size="xs" aria-expanded={all} onClick={() => { setAll(!all); }}>
          {all ? t("threads.current.upcoming.fewer") : t("threads.current.upcoming.all", { count: upcoming.length })}
        </AppButton>
      ) : null}
    </section>
  );
}
