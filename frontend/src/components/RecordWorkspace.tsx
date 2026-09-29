import React from "react";
import MainContent from "./MainContent";
import { ThreadTask } from "../threads/types";
import RecordThreadsPanel from "./threads/RecordThreadsPanel";
import "./threads/threads.css";
import "./RecordWorkspace.css";

type Props = Omit<React.ComponentProps<typeof MainContent>, "onOpenThreads"> & {
  onOpenThread: (documentId: string, threadId: string | null, create?: boolean, task?: ThreadTask) => void;
};

/** Surround the existing record tools with their related discussions. */
export default function RecordWorkspace({ onOpenThread, ...content }: Props) {
  const documentId = content.regestaEntry?.id.split("_")[0] ?? null;
  return <div className="record-workspace">
    <MainContent {...content} onOpenThreads={(id, create, task) => onOpenThread(id, null, create, task)} />
    {documentId && <RecordThreadsPanel documentId={documentId}
      onOpenThread={threadId => onOpenThread(documentId, threadId)}
      onNewThread={() => onOpenThread(documentId, null, true)} />}
  </div>;
}
