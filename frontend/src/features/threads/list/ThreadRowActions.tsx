import { ArchiveBoxArrowDownIcon, ArrowUturnUpIcon, BellAlertIcon, ClockIcon } from "@heroicons/react/24/outline";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { PlacementEvent } from "../../../api/threads/placementsApi";
import AppButton from "../../../ui/buttons/AppButton";
import IconButton from "../../../ui/buttons/IconButton";
import Field from "../../../ui/forms/Field";
import MenuButton from "../../../ui/overlays/MenuButton";
import ModalShell from "../../../ui/overlays/ModalShell";
import { formatWeekdayTime } from "../../../shared/formatting/dateTimes";
import { FORM_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { snoozePresets, type InboxPlace } from "./inboxPlacement";

interface ThreadRowActionsProps {
  title: string;
  place: InboxPlace;
  onPlace: (event: PlacementEvent, snoozedUntil?: Date) => void;
}

const ICON_CLASS = "h-4 w-4";

/**
 * A listed Thread's own settle and snooze buttons (F44), as T3 Code's row actions: Settle or
 * Un-settle, and Snooze with T3 Code's choices and a time of one's own, or Wake now.
 */
export default function ThreadRowActions({ title, place, onPlace }: ThreadRowActionsProps) {
  const { t, i18n } = useTranslation();
  const [customOpen, setCustomOpen] = useState(false);

  if (place === "settled") {
    return (
      <IconButton label={t("threads.list.placement.unsettle")} title={t("threads.list.placement.unsettle")} onClick={() => { onPlace("unsettle"); }} className="h-7 w-7 p-1">
        <ArrowUturnUpIcon className={ICON_CLASS} />
      </IconButton>
    );
  }
  return (
    <>
      {place === "snoozed" ? (
        <IconButton label={t("threads.list.placement.wake")} title={t("threads.list.placement.wake")} onClick={() => { onPlace("wake"); }} className="h-7 w-7 p-1">
          <BellAlertIcon className={ICON_CLASS} />
        </IconButton>
      ) : (
        <MenuButton
          align="right"
          sections={[
            {
              id: "presets",
              heading: t("threads.list.placement.snooze"),
              items: [
                ...snoozePresets(new Date()).map((preset) => ({
                  id: preset.key,
                  label: t("threads.list.placement.presetWhen", { label: t(`threads.list.placement.presets.${preset.key}`), when: formatWeekdayTime(preset.until.toISOString(), i18n.resolvedLanguage) }),
                  action: { kind: "select" as const, onSelect: () => { onPlace("snooze", preset.until); } },
                })),
                { id: "custom", label: t("threads.list.placement.custom"), action: { kind: "select" as const, onSelect: () => { setCustomOpen(true); } } },
              ],
            },
          ]}
          renderTrigger={(trigger) => (
            <IconButton {...trigger} label={t("threads.list.placement.snoozeMenu", { title })} title={t("threads.list.placement.snooze")} className="h-7 w-7 p-1">
              <ClockIcon className={ICON_CLASS} />
            </IconButton>
          )}
        />
      )}
      <IconButton label={t("threads.list.placement.settle")} title={t("threads.list.placement.settleTitle")} onClick={() => { onPlace("settle"); }} className="h-7 w-7 p-1">
        <ArchiveBoxArrowDownIcon className={ICON_CLASS} />
      </IconButton>
      {customOpen ? (
        <CustomSnooze
          onSnooze={(until) => { setCustomOpen(false); onPlace("snooze", until); }}
          onClose={() => { setCustomOpen(false); }}
        />
      ) : null}
    </>
  );
}

/** "Custom…": a time of one's own, in local time, later than now (the server refuses others). */
function CustomSnooze({ onSnooze, onClose }: { onSnooze: (until: Date) => void; onClose: () => void }) {
  const { t } = useTranslation();
  const [opened] = useState(() => new Date());
  const [value, setValue] = useState(() => localInputValue(snoozePresets(opened).find((preset) => preset.key === "tomorrow")?.until ?? opened));
  const until = new Date(value);
  const valid = !Number.isNaN(until.getTime()) && until > opened;
  return (
    <ModalShell title={t("threads.list.placement.customTitle")} onClose={onClose} closeOnOutsideClick size="md">
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          if (valid) onSnooze(until);
        }}
      >
        <Field label={t("threads.list.placement.customField")}>
          {(control) => (
            <input {...control} type="datetime-local" value={value} min={localInputValue(opened)} onChange={(event) => { setValue(event.target.value); }} className={FORM_CONTROL_CLASS} />
          )}
        </Field>
        <div className="flex justify-end">
          <AppButton type="submit" variant="primary" disabled={!valid}>{t("threads.list.placement.snooze")}</AppButton>
        </div>
      </form>
    </ModalShell>
  );
}

/** `datetime-local`'s value for `moment` in local time, to the minute. */
function localInputValue(moment: Date): string {
  const pad = (part: number) => String(part).padStart(2, "0");
  return `${moment.getFullYear()}-${pad(moment.getMonth() + 1)}-${pad(moment.getDate())}T${pad(moment.getHours())}:${pad(moment.getMinutes())}`;
}
