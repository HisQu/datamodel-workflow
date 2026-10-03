import { lazy, Suspense } from "react";
import type { TtlMonacoEditorProps } from "./turtleEditorTypes";

const TurtleEditor = lazy(() => import("../ui/TurtleEditor"));

export default function TtlMonacoEditor(props: TtlMonacoEditorProps) {
  return <Suspense fallback={<div className="app-code-panel app-text-muted p-4" role="status">Loading editor?</div>}>
    <TurtleEditor {...props} />
  </Suspense>;
}
