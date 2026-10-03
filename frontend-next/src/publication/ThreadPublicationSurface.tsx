import { useMemo } from "react";
import ThreadPublicationPanel from "./ThreadPublicationPanel";
import { publicationPort } from "./ports";
import type { ArtifactRef, RecipeThread, PublicationReceipt, PublishPublication } from "./types";

export interface ThreadPublicationSurfaceProps {
  thread: RecipeThread;
  /** Exact current model checkpoint, including its server-authored origin. */
  modelReference: ArtifactRef;
  shapeReviewText: string;
  onPublished?: (receipt: PublicationReceipt, command: PublishPublication) => void;
}

export default function ThreadPublicationSurface(props: ThreadPublicationSurfaceProps) {
  const port = useMemo(() => publicationPort(props.thread.thread_id), [props.thread.thread_id]);
  return <ThreadPublicationPanel {...props} onReadiness={port.readiness} onPrepare={port.prepare} onPublish={port.publish} />;
}
