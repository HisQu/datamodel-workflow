import { useCallback, type ReactNode } from "react";
import { appPaths } from "../../shared/routing/appPaths";
import { useWorkspace } from "../../shell/workspace";
import { IssueReportContext, type OpenIssueReport } from "../../errors/issueReportContext";

/**
 * The one way to "Report a problem" in the working app (F13). The help menu opens it, and so
 * does an error's reference, which arrives filled in. The report follows the workspace's
 * content preference (WA-10; Johannes, 5 Nov 17:51), with no blocking modal (F34).
 */
export default function IssueReportProvider({ children }: { children: ReactNode }) {
  const workspace = useWorkspace();
  const open = useCallback<OpenIssueReport>(
    (prefill = {}) => {
      workspace.open(appPaths.issueReport(prefill.reference ?? null), { placement: "content" });
    },
    [workspace],
  );
  return <IssueReportContext.Provider value={open}>{children}</IssueReportContext.Provider>;
}
