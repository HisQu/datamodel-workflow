import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { appPaths } from "../../../shared/routing/appPaths";
import { parseThreadEntryRef } from "../../../shared/references/threadReferences";
import { WorkspaceLink } from "../../../shell/workspace";

/** A fork of the Run, by its title and the entry it forked at, opening beside this one. */
export default function ForkLink({ fork }: { fork: ThreadSummary }) {
  return (
    <WorkspaceLink route={appPaths.thread(fork.threadId)} className="app-link app-link-cue-away">
      {fork.title}
      {fork.parent === null ? null : ` (#${String(parseThreadEntryRef(fork.parent)?.number ?? "")})`}
    </WorkspaceLink>
  );
}
