import { useTranslation } from "react-i18next";
import type { OfferedPermissionMode, PermissionModeKind } from "../../../api/threads/routeOptions";
import type { UiError } from "../../../errors/uiError";
import ErrorNotice from "../../../errors/ErrorNotice";
import SegmentedControl from "../../../ui/navigation/SegmentedControl";
import { FORM_HELP_TEXT_CLASS } from "../../../ui/styles/formStyles";

const KINDS: readonly PermissionModeKind[] = ["standard", "auto_review", "full_access"];

interface PermissionModeChoiceProps {
  selected: PermissionModeKind;
  /**
   * The modes the Run's agent offers on its PC (the route option's `permissionModes`): `undefined` while not read or for
   * someone else's PC, `null` where the PC's connector is too old to apply the Run's choice, empty until a session
   * showed them. A kind it doesn't list can't be chosen.
   */
  offered: readonly OfferedPermissionMode[] | null | undefined;
  /** The PC's name, for an update notice. */
  pc: string | null;
  mayChoose: boolean;
  onChoose: (kind: PermissionModeKind) => void;
  busy: boolean;
  error: UiError | null;
}

/**
 * The Run's permission mode (connector.md TA-3; Johannes, 2 Dec 17:22: "run picks that ceiling but auto is standard"):
 * what its agent may do without asking, once for the Run, within what the agent offers on the host's PC. Each choice
 * says on hover what the agent calls it and how it describes it; Full access shows the agent's own warning.
 */
export default function PermissionModeChoice({ selected, offered, pc, mayChoose, onChoose, busy, error }: PermissionModeChoiceProps) {
  const { t } = useTranslation();
  const label = t("threads.permissionMode.label");
  const tooOld = offered === null;
  const known = offered === undefined || offered === null || offered.length === 0 ? null : offered;
  const own = (kind: PermissionModeKind) => known?.find((mode) => mode.kind === kind);
  const warning = selected === "full_access" ? (own("full_access")?.description ?? null) : null;
  // Said in the text too, not only on hover over a disabled choice, so a keyboard reaches it (Sol R1 F7).
  const withheld = known === null ? [] : KINDS.filter((kind) => own(kind) === undefined).map((kind) => t(`threads.permissionMode.${kind}`));
  return (
    <div className="space-y-1">
      <div className="flex flex-wrap items-center gap-2">
        <span className="app-text-muted text-xs">{label}</span>
        <SegmentedControl<PermissionModeKind>
          label={label}
          size="small"
          selected={selected}
          onSelect={(kind) => { if (kind !== selected && !busy) onChoose(kind); }}
          options={KINDS.map((kind) => {
            const mode = own(kind);
            return {
              key: kind,
              label: t(`threads.permissionMode.${kind}`),
              title: mode?.displayName == null ? t(`threads.permissionMode.${kind}Hint`) : [mode.displayName, mode.description].filter(Boolean).join(": "),
              disabled: !mayChoose || tooOld || busy || (known !== null && mode === undefined),
            };
          })}
        />
      </div>
      {tooOld && pc !== null ? <p className={FORM_HELP_TEXT_CLASS}>{t("threads.permissionMode.updateNeeded", { pc })}</p> : null}
      {withheld.length === 0 ? null : <p className={FORM_HELP_TEXT_CLASS}>{t("threads.permissionMode.withheld", { modes: withheld.join(", ") })}</p>}
      {warning === null ? null : <p className={FORM_HELP_TEXT_CLASS}>{warning}</p>}
      {error === null ? null : <ErrorNotice error={error} compact />}
    </div>
  );
}
