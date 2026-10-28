import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { ThreadStepPlan } from "../../../../api/threads/threadsApi";
import RunsOnCard from "../../llmChoice/RunsOnCard";
import PlannedInputsList from "../../stepPlans/PlannedInputsList";
import { namesText } from "../../stepPlans/planText";
import StepReadiness from "../../stepPlans/StepReadiness";
import { useThreadContext } from "../threadPageContext";
import type { UpcomingStep } from "./stepFocus";
import AppButton from "../../../../ui/buttons/AppButton";

/** Upcoming steps shown before "Show all": the next one, as the slim step view keeps it (F56). */
const SHOWN = 1;

/**
 * The steps after the current one, as quiet rows under the message box (F33, R-11): each
 * with how it starts and, from module B's plan, which step it waits for or what it needs.
 * A row opens to its inputs, such as "Filled by ‹step› when it runs" (Johannes, 27 Oct,
 * point 8). Looking at one runs nothing.
 */
export default function UpcomingSteps({ upcoming, plans }: { upcoming: readonly UpcomingStep[]; plans: ReadonlyMap<string, ThreadStepPlan> }) {
  const { t } = useTranslation();
  const { stepName } = useThreadContext();
  const [all, setAll] = useState(false);
  if (upcoming.length === 0) {
    return null;
  }
  const shown = all ? upcoming : upcoming.slice(0, SHOWN);
  const named = (key: string) => stepName(key);
  return (
    <section aria-label={t("threads.current.upcoming.label")} className="app-text-muted space-y-0.5 px-1 text-xs">
      <ol className="space-y-0.5">
        {shown.map((step, index) => {
          const plan = plans.get(step.stepKey);
          return (
            <li key={step.stepKey}>
              <details>
                <summary className="flex cursor-pointer flex-wrap gap-x-1.5">
                  <span>{index === 0 ? t("threads.current.upcoming.next") : t("threads.current.upcoming.then")}</span>
                  <span className="app-text">{stepName(step.stepKey)}</span>
                  {step.start === null ? null : <span>· {t(`threads.current.upcoming.starts.${step.start}`)}</span>}
                  {plan === undefined || plan.waitsFor.length === 0 ? null : <span>· {t("threads.plan.waitsFor", { steps: namesText(plan.waitsFor.map(named), t) })}</span>}
                </summary>
                {plan === undefined ? null : (
                  <div className="app-text mt-1 space-y-1.5 pl-3">
                    <RunsOnCard plan={plan} />
                    <PlannedInputsList prompt={plan.prompt} inputs={plan.inputs} stepName={named} values={null} onChange={() => undefined} />
                    <StepReadiness plan={plan} plans={plans} stepName={named} values={null} onChange={() => undefined} />
                  </div>
                )}
              </details>
            </li>
          );
        })}
      </ol>
      {upcoming.length > SHOWN ? (
        <AppButton variant="ghost" size="xs" aria-expanded={all} onClick={() => { setAll(!all); }}>
          {all ? t("threads.current.upcoming.fewer") : t("threads.current.upcoming.all", { count: upcoming.length })}
        </AppButton>
      ) : null}
    </section>
  );
}
