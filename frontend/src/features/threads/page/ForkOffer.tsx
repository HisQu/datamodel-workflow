import { useTranslation } from "react-i18next";
import AppButton from "../../../ui/buttons/AppButton";
import ForkIcon from "../../../ui/icons/ForkIcon";
import { useThreadContext } from "./threadPageContext";

/**
 * Where a Run with no agent has no message field (IM-THREAD: "people are reached through person steps, with no free
 * chat"): for someone else who may fork it, what a fork starts with. Waiting for its owner's answer is no reason to
 * fork, so it says what a fork is, not that this Run can't go on.
 */
export default function ForkOffer({ atEntry, onFork }: { atEntry: number; onFork: () => void }) {
  const { t } = useTranslation();
  const { overview, nameOf } = useThreadContext();
  return (
    <div className="app-surface space-y-2 rounded border p-3">
      <p className="app-text text-sm">{t("threads.fork.ownCopy", { entry: atEntry, host: nameOf(overview.host) })}</p>
      <AppButton variant="secondary" size="sm" onClick={onFork}>
        <ForkIcon />
        {t("threads.fork.atLatest")}
      </AppButton>
    </div>
  );
}
