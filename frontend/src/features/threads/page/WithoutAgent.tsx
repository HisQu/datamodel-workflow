import { useTranslation } from "react-i18next";
import AppButton from "../../../ui/buttons/AppButton";
import ForkIcon from "../../../ui/icons/ForkIcon";
import TurnControls from "../composer/TurnControls";
import { useThreadContext } from "./threadPageContext";
import { forkAtLatestLacking, heldByItsHost } from "./viewerActions";

/**
 * In place of the message field, for a Run with no agent (IM-THREAD: "people are reached through person steps, with no
 * free chat"): its open turn, which a tool runs, with its progress and Cancel, as the composer shows it; and for someone
 * else who may fork it, what a fork starts with. Waiting for its owner's answer is no reason to fork, so it says what a
 * fork is, not that this Run can't go on. Where it can't (its host may not answer its step), the step offers the fork.
 * Where module C refuses the viewer that fork for what the Run's process schema needs, there is nothing to offer.
 */
export default function WithoutAgent({ mayFork, atEntry, onFork }: { mayFork: boolean; atEntry: number; onFork: () => void }) {
  const { t } = useTranslation();
  const { overview, nameOf, viewerIsHost, openTurn } = useThreadContext();
  const offersFork = mayFork && !viewerIsHost && heldByItsHost(overview.viewer) === null && !forkAtLatestLacking(overview.viewer);
  if (openTurn === null && !offersFork) return null;
  return (
    <div className="app-surface space-y-2 rounded border p-3">
      {openTurn === null ? null : <TurnControls />}
      {offersFork ? (
        <>
          <p className="app-text text-sm">{t("threads.fork.ownCopy", { entry: atEntry, host: nameOf(overview.host) })}</p>
          <AppButton variant="secondary" size="sm" onClick={onFork}>
            <ForkIcon />
            {t("threads.fork.atLatest")}
          </AppButton>
        </>
      ) : null}
    </div>
  );
}
