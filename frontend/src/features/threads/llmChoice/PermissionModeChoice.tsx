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
 * what its agent may do without asking, once for the Run, within what the agent offers on the host's PC. The chosen
 * mode says in one sentence what it lets the agent do, in DMW's words and the person's language; the others say theirs
 * on hover. A mode the agent doesn't offer is withheld: not choosable, with the reason and what to do instead, and a
 * Run whose saved choice is withheld shows no mode as chosen.
 */
export default function PermissionModeChoice({ selected, offered, pc, mayChoose, onChoose, busy, error }: PermissionModeChoiceProps) {
  const { t } = useTranslation();
  const label = t("threads.permissionMode.label");
  const tooOld = offered === null;
  const known = offered === undefined || offered === null || offered.length === 0 ? null : offered;
  const isWithheld = (kind: PermissionModeKind) => known !== null && !known.some((mode) => mode.kind === kind);
  const where = pc ?? t("threads.permissionMode.thisPc");
  const name = (kind: PermissionModeKind) => t(`threads.permissionMode.${kind}`);
  const withheld = KINDS.filter(isWithheld);
  // Said in the text too, not only on hover over a disabled choice, so a keyboard reaches it (Sol R1 F7).
  const withheldNote = isWithheld(selected)
    ? t("threads.permissionMode.chosenWithheld", { mode: name(selected), pc: where })
    : withheld.length === 0 ? null : t("threads.permissionMode.withheld", { modes: withheld.map(name).join(", "), pc: where });
  return (
    <div className="space-y-1">
      <div className="flex flex-wrap items-center gap-2">
        <span className="app-text-muted text-xs">{label}</span>
        <SegmentedControl<PermissionModeKind>
          label={label}
          size="small"
          selected={isWithheld(selected) ? null : selected}
          onSelect={(kind) => { if (kind !== selected && !busy) onChoose(kind); }}
          options={KINDS.map((kind) => ({
            key: kind,
            label: name(kind),
            // The chosen mode's sentence is shown under it, so its hover would only repeat it.
            ...(kind === selected && !isWithheld(kind) ? {} : { title: t(isWithheld(kind) ? "threads.permissionMode.withheldHint" : `threads.permissionMode.${kind}Hint`) }),
            disabled: !mayChoose || tooOld || busy || isWithheld(kind),
          }))}
        />
      </div>
      {isWithheld(selected) ? null : <p className={FORM_HELP_TEXT_CLASS}>{t(`threads.permissionMode.${selected}Hint`)}</p>}
      {tooOld && pc !== null ? <p className={FORM_HELP_TEXT_CLASS}>{t("threads.permissionMode.updateNeeded", { pc })}</p> : null}
      {withheldNote === null ? null : <p className={FORM_HELP_TEXT_CLASS}>{withheldNote}</p>}
      {error === null ? null : <ErrorNotice error={error} compact />}
    </div>
  );
}
