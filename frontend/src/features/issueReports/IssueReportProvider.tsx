import { useState, type ReactNode } from "react";
import IssueReportDialog from "./IssueReportDialog";
import { IssueReportContext, type IssueReportPrefill } from "./issueReportContext";

/**
 * The one "Report a problem" dialog of the working app (F13). The help menu opens it, and so
 * does an error's reference, which arrives filled in.
 */
export default function IssueReportProvider({ children }: { children: ReactNode }) {
  const [prefill, setPrefill] = useState<IssueReportPrefill | null>(null);
  return (
    <IssueReportContext.Provider value={(next = {}) => { setPrefill(next); }}>
      {children}
      {/* Keyed by the reference: another error's link starts a fresh report. */}
      {prefill === null ? null : <IssueReportDialog key={prefill.reference ?? ""} prefill={prefill} onClose={() => { setPrefill(null); }} />}
    </IssueReportContext.Provider>
  );
}
