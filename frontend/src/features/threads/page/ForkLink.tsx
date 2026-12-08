import { useTranslation } from "react-i18next";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { appPaths } from "../../../shared/routing/appPaths";
import { parseThreadEntryRef } from "../../../shared/references/threadReferences";
import { WorkspaceLink } from "../../../shell/workspace";

/** A fork of the Run, by its title and the entry it forked at (never a bare "#n"), opening beside this one. */
export default function ForkLink({ fork }: { fork: ThreadSummary }) {
  const { t } = useTranslation();
  const entry = fork.parent === null ? undefined : parseThreadEntryRef(fork.parent)?.number;
  return (
    <WorkspaceLink route={appPaths.thread(fork.threadId)} className="app-link app-link-cue-away">
      {fork.title}
      {entry === undefined ? null : ` (${t("threads.log.entry", { entry })})`}
    </WorkspaceLink>
  );
}
