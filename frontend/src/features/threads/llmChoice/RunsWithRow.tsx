import { PencilSquareIcon } from "@heroicons/react/24/outline";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { processTerm } from "../../../api/content/processTerms";
import ErrorNotice from "../../../errors/ErrorNotice";
import type { UiError } from "../../../errors/uiError";
import AppButton from "../../../ui/buttons/AppButton";
import { FORM_HELP_TEXT_CLASS } from "../../../ui/styles/formStyles";
import { classText } from "../../workflows/inputCards/typeWords";
import { routeFitOf, type TurnRoute } from "../hosting/routeChoices";
import { gapsText } from "../hosting/routeFitText";
import LlmPicker, { type LlmChoice } from "./LlmPicker";
import type { RunsWithOpener } from "./runsWithOpener";
import { llmLabel, notOfferedText, unavailabilityOn, withoutEffort, type ConnectorOptions } from "./llmOptions";

interface RunsWithRowProps {
  /** The route it runs on; `null` before one is chosen. */
  route: TurnRoute | null;
  /** The PC it runs on, among `choices`; `null` before one is chosen. */
  connectorId: string | null;
  /** Said after the route, such as that it is the Thread's default; `null` for nothing. */
  note: string | null;
  /** The PCs and the server's route options it is chosen from; empty before they are read or where none is offered. */
  choices: readonly ConnectorOptions[];
  /** Whether `choices` are read: before, the row doesn't judge the route. */
  read: boolean;
  onRefresh: () => void;
  /** Whether this person may change it here. */
  mayPick: boolean;
  /** A step's own route that can go back to the Thread's default. */
  own: boolean;
  onChoose: (choice: LlmChoice | null) => void;
  /**
   * Shown instead of the row while it isn't `own` and the picker is closed, for a step that runs
   * with the default: the button that opens the picker for its own LLM. The row owns whether the
   * picker is open, so Cancel brings the button back (Sol R2 S1).
   */
  askLabel?: string | null;
  /** Said under it when the person may choose but no PC offers anything yet, such as "Connect this PC". */
  noChoices?: React.ReactNode;
  /** Where it registers how to open it, for places elsewhere that lead here (the Thread's default, S12). */
  opener?: RunsWithOpener | null;
  /** The default's opener this row takes over, for a failed step that ran with the default (#234): its picker is the one. */
  claims?: RunsWithOpener | null;
  busy: boolean;
  error: UiError | null;
}

/**
 * "Runs with" (F106, Design C): what an agent step, or a Thread by default, runs with, labelled
 * by the ontology (`dmwp:runsWith`), with the one LLM picker behind Change. Its owner holds the
 * value: a Thread's settings (`RunsWithCard`) or a start's draft (`StartRoutes`). An LLM the
 * chosen PC no longer offers stops it: the row says so and opens the picker; nothing falls back.
 */
export default function RunsWithRow({ route, connectorId, note, choices, read, onRefresh, mayPick, own, onChoose, askLabel = null, noChoices = null, opener = null, claims = null, busy, error }: RunsWithRowProps) {
  const { t } = useTranslation();
  const [picking, setPicking] = useState(false);
  // A failed step that ran with this row's LLM offers its picker itself (#234): this row doesn't open a second one.
  const [claimed, setClaimed] = useState(false);
  const rowRef = useRef<HTMLDivElement>(null);
  useEffect(
    () =>
      opener?.register(() => {
        rowRef.current?.scrollIntoView({ block: "nearest" });
        setPicking(true);
      }, setClaimed),
    [opener],
  );
  const canPick = mayPick && choices.length > 0;
  // Claimed only while this row can show the picker; meanwhile the header's row keeps it (Sol r3 N1).
  const claiming = canPick ? claims : null;
  useEffect(
    () =>
      claiming?.claim(() => {
        rowRef.current?.scrollIntoView({ block: "nearest" });
        setPicking(true);
      }),
    [claiming],
  );
  const shown = choices.find((choice) => choice.connector.connectorId === connectorId);
  const connector = shown?.connector;
  // Judged only on a PC that answered: with none online there is nothing to choose from, which the hosting line says (#234).
  const unavailable = route === null || !read || shown === undefined ? null : unavailabilityOn(route, shown);
  const offered = unavailable === null;
  const fit = route === null ? null : routeFitOf(shown?.listing.options ?? null, withoutEffort(route));
  const gaps = fit !== null && (fit.kind === "lacks" || fit.kind === "uncertain") ? gapsText(t, fit.gaps) : null;
  // While a failed step holds the picker, this row shows none, even one opened before (Sol r3 S4).
  const open = canPick && !claimed && (picking || !offered);
  const choose = (choice: LlmChoice | null) => {
    onChoose(choice);
    setPicking(false);
  };
  // A step on the default says nothing more than the button that gives it its own (W-07).
  if (askLabel !== null && !own && !picking) {
    return canPick ? <AppButton variant="ghost" size="xs" onClick={() => { setPicking(true); }}>{askLabel}</AppButton> : null;
  }

  return (
    <div ref={rowRef} className="space-y-1.5">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1 text-sm">
        <span className="app-label">{classText(processTerm("runsWith"), t)}</span>
        <span className="min-w-0 flex-1">
          {route === null ? t("threads.llm.notChosen") : llmLabel(route, connector, t)}
          {note === null || route === null ? null : <span className={`${FORM_HELP_TEXT_CLASS} ml-2`}>{note}</span>}
        </span>
        {canPick && !open ? (
          // A chosen LLM shows the app's edit mark on its Change (#209 3.4).
          <AppButton variant={route === null ? "primary" : "secondary"} size="xs" className="gap-1" onClick={() => { if (claimed) opener?.open(); else setPicking(true); }}>
            {route === null ? null : <PencilSquareIcon className="h-3.5 w-3.5" aria-hidden="true" />}
            {t(route === null ? "threads.llm.choose" : "threads.header.change")}
          </AppButton>
        ) : null}
      </div>
      {mayPick && read && choices.length === 0 ? noChoices : null}
      {unavailable !== null ? (
        <p className="app-status-text-warning text-xs">{notOfferedText(connector?.name ?? t("threads.header.yourPc"), unavailable, t)}</p>
      ) : gaps !== null ? (
        <p className={fit?.kind === "lacks" ? "app-status-text-warning text-xs" : `${FORM_HELP_TEXT_CLASS} text-xs`}>{gaps}</p>
      ) : null}
      {error === null ? null : <ErrorNotice error={error} compact />}
      {open ? (
        <div className="app-card space-y-2 p-3">
          <LlmPicker
            choices={choices}
            onRefresh={onRefresh}
            value={route === null || connector === undefined ? null : { connectorId: connector.connectorId, route }}
            onChoose={choose}
            footer={
              <div className="flex justify-end gap-2">
                {own ? (
                  <AppButton variant="secondary" size="xs" disabled={busy} onClick={() => { choose(null); }}>{t("threads.llm.useThreadDefault")}</AppButton>
                ) : null}
                {offered ? <AppButton variant="secondary" size="xs" onClick={() => { setPicking(false); }}>{t("common.cancel")}</AppButton> : null}
              </div>
            }
          />
        </div>
      ) : null}
    </div>
  );
}
