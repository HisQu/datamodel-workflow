import { useState } from "react";
import { useTranslation } from "react-i18next";
import AppButton from "../../../../ui/buttons/AppButton";
import ChoiceCard from "../../../../ui/forms/ChoiceCard";
import FieldGroup from "../../../../ui/forms/FieldGroup";
import { FORM_HELP_TEXT_CLASS } from "../../../../ui/styles/formStyles";

/**
 * Where "Use as default next time" keeps a changed value (R-5's four scopes): this attempt
 * only, the rest of this Thread, new Threads in this project (a preset), or a new version of
 * the step, and so of the Workflow, through review. The choice always names its scope.
 */
export type DefaultScope = "attempt" | "thread" | "project" | "workflow";

const SCOPES: readonly DefaultScope[] = ["attempt", "thread", "project", "workflow"];

/**
 * The scopes the backbone can keep today. A later request in this Thread and a project preset
 * need ADR-0032's run values and presets (D4), so they are named but not offered yet.
 */
const AVAILABLE: ReadonlySet<DefaultScope> = new Set<DefaultScope>(["attempt", "workflow"]);

interface DefaultScopeChoiceProps {
  /** Keep the changed values as the step's own: a new step version, through review. */
  onNewStepVersion: () => void;
}

export default function DefaultScopeChoice({ onNewStepVersion }: DefaultScopeChoiceProps) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [scope, setScope] = useState<DefaultScope>("attempt");
  if (!open) {
    return <AppButton variant="ghost" size="xs" onClick={() => { setOpen(true); }}>{t("threads.current.defaults.open")}</AppButton>;
  }
  return (
    <div className="app-surface-muted space-y-2 rounded p-2">
      <FieldGroup legend={t("threads.current.defaults.legend")} className="space-y-1.5">
        {SCOPES.map((candidate) => (
          <ChoiceCard
            key={candidate}
            name="default-scope"
            checked={scope === candidate}
            onChoose={() => { if (AVAILABLE.has(candidate)) setScope(candidate); }}
            title={t(`threads.current.defaults.scopes.${candidate}.title`)}
            description={AVAILABLE.has(candidate) ? t(`threads.current.defaults.scopes.${candidate}.description`) : t("threads.current.defaults.notYet")}
          />
        ))}
      </FieldGroup>
      <p className={FORM_HELP_TEXT_CLASS}>{t("threads.current.defaults.policy")}</p>
      <div className="flex justify-end gap-2">
        <AppButton variant="secondary" size="xs" onClick={() => { setOpen(false); }}>{t("common.cancel")}</AppButton>
        <AppButton
          variant="primary"
          size="xs"
          onClick={() => {
            setOpen(false);
            if (scope === "workflow") onNewStepVersion();
          }}
        >
          {t(`threads.current.defaults.apply.${scope === "workflow" ? "workflow" : "attempt"}`)}
        </AppButton>
      </div>
    </div>
  );
}
