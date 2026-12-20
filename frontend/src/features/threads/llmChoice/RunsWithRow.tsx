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
import { llmLabel, notOfferedText, routeUnavailability, withoutEffort, type ConnectorOptions } from "./llmOptions";

/**
 * A picker one owner shares between rows that show the same setting (the Run's default,
 * `RunDefaultRoute`): one open state, shown in one row (`here`); the others say what it is, and
 * their Change opens it there.
 */
export interface SharedPicker {
  readonly picking: boolean;
  readonly setPicking: (picking: boolean) => void;
  /** This row shows the picker and the warning. */
  readonly here: boolean;
  /** Opens it where it shows. */
  readonly openThere: () => void;
  /** The row says where it is, to be scrolled to; the returned function takes that back. */
  readonly place: (scroll: () => void) => () => void;
}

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
  /** The picker its owner shares with other rows (the Run's default, S12); without it, the row holds its own. */
  shared?: SharedPicker | null;
  /** Why "Use the Run's default" can't be taken now (it isn't offered for this step); `null` when it can. */
  defaultUnavailable?: string | null;
  /** Said over the open picker, before anything is chosen: what a choice changes, where that isn't this row alone. */
  scope?: string | null;
  busy: boolean;
  error: UiError | null;
}

/**
 * "Runs with" (F106, Design C): what an agent step, or a Thread by default, runs with, labelled
 * by the ontology (`dmwp:runsWith`), with the one LLM picker behind Change. Its owner holds the
 * value: a Thread's settings (`RunsWithCard`) or a start's draft (`StartRoutes`). An LLM the
 * chosen PC no longer offers stops it: the row says so and opens the picker, which the person may
 * close and open again; nothing falls back.
 */
export default function RunsWithRow({
  route,
  connectorId,
  note,
  choices,
  read,
  onRefresh,
  mayPick,
  own,
  onChoose,
  askLabel = null,
  shared = null,
  defaultUnavailable = null,
  scope = null,
  busy,
  error,
}: RunsWithRowProps) {
  const { t } = useTranslation();
  const [ownPicking, setOwnPicking] = useState(false);
  const picking = shared?.picking ?? ownPicking;
  const setPicking = shared?.setPicking ?? setOwnPicking;
  // One row of those that share a picker shows it, and the warning with it (#234: one warning, one picker).
  const here = shared?.here ?? true;
  const rowRef = useRef<HTMLDivElement>(null);
  const place = shared?.place;
  useEffect(
    () =>
      place?.(() => {
        rowRef.current?.scrollIntoView({ block: "nearest" });
      }),
    [place],
  );
  const canPick = mayPick && choices.length > 0;
  const shown = choices.find((choice) => choice.connector.connectorId === connectorId);
  const connector = shown?.connector;
  const unavailable = read ? routeUnavailability(route, choices, connectorId) : null;
  const offered = unavailable === null;
  const fit = route === null ? null : routeFitOf(shown?.listing.options ?? null, withoutEffort(route));
  const gaps = fit !== null && (fit.kind === "lacks" || fit.kind === "uncertain") ? gapsText(t, fit.gaps) : null;
  // A gone LLM opens the picker by itself; Cancel closes it, the warning stays and Change opens it again, until another LLM is gone (review R2-06).
  const gone = unavailable === null ? null : JSON.stringify([route, connectorId, unavailable.reason]);
  const [closedWhileGone, setClosedWhileGone] = useState<string | null>(null);
  const open = here && canPick && (picking || (!offered && closedWhileGone !== gone));
  const cancel = () => {
    setPicking(false);
    setClosedWhileGone(gone);
  };
  const choose = (choice: LlmChoice | null) => {
    onChoose(choice);
    setPicking(false);
  };
  // A step on the default says nothing more than the button that gives it its own (W-07).
  if (askLabel !== null && !own && !picking) {
    return canPick ? (
      <AppButton
        variant="ghost"
        size="xs"
        onClick={() => {
          setPicking(true);
        }}
      >
        {askLabel}
      </AppButton>
    ) : null;
  }

  return (
    <div ref={rowRef} className="space-y-1.5">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1 text-sm">
        <span className="app-label">{classText(processTerm("runsWith"), t)}</span>
        <span className="min-w-0 flex-1">
          {route === null ? t("threads.llm.notChosen") : llmLabel(route, connector, t)}
          {/* Its own word, so a narrow row breaks before it, never inside the LLM's name (V234-2). */}
          {note === null || route === null ? null : (
            <>
              {" "}
              <span className={`${FORM_HELP_TEXT_CLASS} ml-1 whitespace-nowrap`}>{note}</span>
            </>
          )}
        </span>
        {canPick && !open ? (
          // A chosen LLM shows the app's edit mark on its Change (#209 3.4).
          <AppButton
            variant={route === null ? "primary" : "secondary"}
            size="xs"
            className="gap-1"
            onClick={() => {
              if (here) setPicking(true);
              else shared?.openThere();
            }}
          >
            {route === null ? null : <PencilSquareIcon className="h-3.5 w-3.5" aria-hidden="true" />}
            {t(route === null ? "threads.llm.choose" : "threads.header.change")}
          </AppButton>
        ) : null}
      </div>
      {!here ? null : unavailable !== null ? (
        <p className="app-status-text-warning text-xs">
          {notOfferedText(unavailable.pc ?? t("threads.header.yourPc"), unavailable.reason, t)}
        </p>
      ) : gaps !== null ? (
        <p className={fit?.kind === "lacks" ? "app-status-text-warning text-xs" : `${FORM_HELP_TEXT_CLASS} text-xs`}>
          {gaps}
        </p>
      ) : null}
      {error === null || !here ? null : <ErrorNotice error={error} compact />}
      {open ? (
        <div className="app-card space-y-2 p-3">
          {scope === null ? null : <p className="text-sm">{scope}</p>}
          <LlmPicker
            choices={choices}
            onRefresh={onRefresh}
            value={route === null || connector === undefined ? null : { connectorId: connector.connectorId, route }}
            onChoose={choose}
            footer={
              <div className="flex justify-end gap-2">
                {own ? (
                  <AppButton
                    variant="secondary"
                    size="xs"
                    disabled={busy || defaultUnavailable !== null}
                    unavailable={defaultUnavailable ?? undefined}
                    onClick={() => {
                      choose(null);
                    }}
                  >
                    {t("threads.llm.useThreadDefault")}
                  </AppButton>
                ) : null}
                <AppButton variant="secondary" size="xs" onClick={cancel}>
                  {t("common.cancel")}
                </AppButton>
              </div>
            }
          />
        </div>
      ) : null}
    </div>
  );
}
