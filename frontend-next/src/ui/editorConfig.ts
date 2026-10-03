import { loader } from "@monaco-editor/react";
import * as monaco from "monaco-editor/editor/editor.api.js";
import EditorWorker from "monaco-editor/editor/editor.worker.js?worker";

let configured = false;

/** Load the installed editor and Vite worker; never resolve Monaco from a CDN. */
export function configureLocalMonaco() {
  if (configured) return;
  globalThis.MonacoEnvironment = { getWorker: () => new EditorWorker() };
  loader.config({ monaco });
  configured = true;
}
