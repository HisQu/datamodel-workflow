import type * as MonacoApi from "monaco-editor/editor/editor.api";
import type { AppTheme } from "../../../../theme/themeTypes";

const LIGHT = "dmw-light";
const DARK = "dmw-dark";
const RETRO = "dmw-retro";

/** The editor theme per app theme: Monaco takes colours as values, not CSS variables. */
export const EDITOR_THEMES: Readonly<Record<AppTheme, string>> = {
  light: LIGHT,
  dark: DARK,
  neon: DARK,
  retro: RETRO,
};

/** The app's editor themes: token colours for Turtle, JSON and Markdown, and diff colours. */
export function defineEditorThemes(monaco: typeof MonacoApi): void {
  monaco.editor.defineTheme(LIGHT, {
    base: "vs",
    inherit: true,
    rules: [
      { token: "comment", foreground: "6b7280", fontStyle: "italic" },
      { token: "keyword", foreground: "3f5d86", fontStyle: "bold" },
      { token: "namespace", foreground: "7c3aed" },
      { token: "string", foreground: "2f6b52" },
      { token: "string.uri", foreground: "2f547a" },
      { token: "string.escape", foreground: "8c6a24" },
      { token: "type.identifier", foreground: "9f3a3a" },
      { token: "number", foreground: "8c6a24" },
      { token: "delimiter", foreground: "4b5563" },
      { token: "delimiter.bracket", foreground: "4b5563" },
    ],
    colors: {
      "editor.background": "#f6f8fb",
      "editor.foreground": "#1f2937",
      "editorLineNumber.foreground": "#6b7280",
      "editorCursor.foreground": "#4f6f9a",
      "editor.selectionBackground": "#dbe8f8",
      "editor.lineHighlightBackground": "#eef3f9",
      "editorIndentGuide.background1": "#d8dee8",
    },
  });

  // The retro palette (theme/themes/retro.css): olive keywords, rust names, ochre numbers on paper.
  monaco.editor.defineTheme(RETRO, {
    base: "vs",
    inherit: true,
    rules: [
      { token: "comment", foreground: "7b7262", fontStyle: "italic" },
      { token: "keyword", foreground: "5e7246", fontStyle: "bold" },
      { token: "namespace", foreground: "8f5a45" },
      { token: "string", foreground: "4e7a5f" },
      { token: "string.uri", foreground: "537285" },
      { token: "string.escape", foreground: "8f742f" },
      { token: "type.identifier", foreground: "8f5a45" },
      { token: "number", foreground: "8f742f" },
      { token: "delimiter", foreground: "5c5548" },
      { token: "delimiter.bracket", foreground: "5c5548" },
    ],
    colors: {
      "editor.background": "#fbf7ea",
      "editor.foreground": "#3f382b",
      "editorLineNumber.foreground": "#7b7262",
      "editorCursor.foreground": "#768f59",
      "editor.selectionBackground": "#e3ebd7",
      "editor.lineHighlightBackground": "#ebe3cc",
      "editorIndentGuide.background1": "#b8ad8e",
    },
  });

  monaco.editor.defineTheme(DARK, {
    base: "vs-dark",
    inherit: true,
    rules: [
      { token: "comment", foreground: "8b99ab", fontStyle: "italic" },
      { token: "keyword", foreground: "8ab8ff", fontStyle: "bold" },
      { token: "namespace", foreground: "c9a7ff" },
      { token: "string", foreground: "82c79f" },
      { token: "string.uri", foreground: "9ec6ef" },
      { token: "string.escape", foreground: "dec27a" },
      { token: "type.identifier", foreground: "e89c9c" },
      { token: "number", foreground: "dec27a" },
      { token: "delimiter", foreground: "b2bfcd" },
      { token: "delimiter.bracket", foreground: "b2bfcd" },
    ],
    colors: {
      "editor.background": "#161c24",
      "editor.foreground": "#e6edf3",
      "editorLineNumber.foreground": "#8b99ab",
      "editorCursor.foreground": "#8fb8ff",
      "editor.selectionBackground": "#26384f",
      "editor.lineHighlightBackground": "#1b222c",
      "editorIndentGuide.background1": "#2a3340",
    },
  });
}
