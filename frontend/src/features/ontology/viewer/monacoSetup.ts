import { loader } from "@monaco-editor/react";
import * as monaco from "monaco-editor/editor/editor.api";
import EditorWorker from "monaco-editor/editor/editor.worker?worker";

// Use the bundled Monaco instead of the CDN copy `@monaco-editor/react` loads by default,
// so the editor works offline and on local installs (C-1) and sends no requests elsewhere.
// Only the core editor is bundled: the Turtle language is registered by TtlMonacoEditor.
self.MonacoEnvironment = { getWorker: () => new EditorWorker() };
loader.config({ monaco });
