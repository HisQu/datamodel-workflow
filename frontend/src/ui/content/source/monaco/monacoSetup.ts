import { loader } from "@monaco-editor/react";
import * as monaco from "monaco-editor/editor/editor.api";
import EditorWorker from "monaco-editor/editor/editor.worker?worker";
// The core API holds no editor features. These are the ones a source view and comparison
// need: find, folding, the diff editor, copy, the context menu, bracket and word highlights,
// line and word commands, go-to-line, and the icon font their widgets use. Nothing else
// is bundled.
import "monaco-editor/editor/browser/coreCommands.js";
import "monaco-editor/editor/browser/widget/codeEditor/codeEditorWidget.js";
import "monaco-editor/editor/browser/widget/diffEditor/diffEditor.contribution.js";
import "monaco-editor/editor/contrib/bracketMatching/browser/bracketMatching.js";
import "monaco-editor/editor/contrib/clipboard/browser/clipboard.js";
import "monaco-editor/editor/contrib/contextmenu/browser/contextmenu.js";
import "monaco-editor/editor/contrib/cursorUndo/browser/cursorUndo.js";
import "monaco-editor/editor/contrib/find/browser/findController.js";
import "monaco-editor/editor/contrib/folding/browser/folding.js";
import "monaco-editor/editor/contrib/lineSelection/browser/lineSelection.js";
import "monaco-editor/editor/contrib/linesOperations/browser/linesOperations.js";
import "monaco-editor/editor/contrib/multicursor/browser/multicursor.js";
import "monaco-editor/editor/contrib/readOnlyMessage/browser/contribution.js";
import "monaco-editor/editor/contrib/wordHighlighter/browser/wordHighlighter.js";
import "monaco-editor/editor/contrib/wordOperations/browser/wordOperations.js";
import "monaco-editor/editor/standalone/browser/quickAccess/standaloneGotoLineQuickAccess.js";
import "monaco-editor/features/codicon/register.js";
import "monaco-editor/features/find/register.js";
import "monaco-editor/languages/definitions/javascript/register.js";
import "monaco-editor/languages/definitions/markdown/register.js";
import "monaco-editor/languages/definitions/python/register.js";
import type { SourceLanguage } from "../sourceLanguage";
import { defineEditorThemes } from "./editorThemes";
import { registerJson, registerTurtle } from "./languages";

// Use the bundled Monaco instead of the CDN copy `@monaco-editor/react` loads by default,
// so the editor works offline and on local installs (C-1) and sends no requests elsewhere.
self.MonacoEnvironment = { getWorker: () => new EditorWorker() };
loader.config({ monaco });

/** The editor's language ID per source language. */
export const EDITOR_LANGUAGES: Readonly<Record<SourceLanguage, string>> = {
  plaintext: "plaintext",
  json: "dmw-json",
  turtle: "dmw-turtle",
  markdown: "markdown",
  python: "python",
  javascript: "javascript",
};

registerTurtle(monaco, EDITOR_LANGUAGES.turtle);
registerJson(monaco, EDITOR_LANGUAGES.json);
defineEditorThemes(monaco);
