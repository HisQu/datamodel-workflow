import type { TFunction } from "i18next";
import type { ValueKind } from "../../../api/content/authoring/selectorDecoders";
import { coreTypeName } from "../../../api/content/processTerms";
import type { DataTypeRef } from "../../../api/content/workflowsApi";
import type { SourceItemKind } from "../model/graphSources";

/**
 * Types in words, the one wording for every card, port, plan and editor (F40, F61; ADR-0032
 * D1): a data type by its class, a kind of item by its class in the process vocabulary,
 * and the value kinds older definitions name.
 */

/** Value kinds in words, as `portType` says them: as a Thread names them. */
export function kindsText(kinds: readonly ValueKind[], t: TFunction): string {
  return unionText(
    kinds.map((kind) => t(`threads.toolTurn.valueKinds.${kind}`)),
    t,
  );
}

/**
 * Data types in words (ADR-0032 D1): a core type by its word, a project's type by its
 * class name in words; "several …" where it takes or gives many.
 */
export function typesText(types: readonly DataTypeRef[], t: TFunction): string {
  return unionText(
    types.map((reference) => {
      const core = coreTypeName(reference);
      const word = core !== null ? t(`workflows.node.dataTypes.${core}`, { defaultValue: spaced(core) }) : className(reference.type.slice(Math.max(reference.type.lastIndexOf("#"), reference.type.lastIndexOf("/")) + 1));
      return reference.many ? t("workflows.node.port.many", { type: word }) : word;
    }),
    t,
  );
}

function unionText(words: readonly string[], t: TFunction): string {
  const last = words.at(-1);
  if (last === undefined) {
    return t("workflows.node.port.typeNotDeclared");
  }
  return words.length === 1 ? last : t("workflows.node.port.typeUnion", { kinds: words.slice(0, -1).join(", "), last });
}

/** A kind of item in words, as the review and the library name it: each is a class of the process vocabulary. */
export function itemTypeText({ kind, many }: SourceItemKind, t: TFunction): string {
  const word = t(`reviews.kinds.${kind}`, { defaultValue: spaced(kind) });
  return many ? t("workflows.node.port.many", { type: word }) : word;
}

/** A project's class by its local name: `AnnualReport` → "Annual report", `review_comment` → "Review comment". */
function className(name: string): string {
  const words = spaced(name).replace(/([a-z0-9])([A-Z])/g, "$1 $2");
  const [first = "", ...rest] = words.split(" ");
  return [first, ...rest.map((word) => (/^[A-Z][a-z]/.test(word) ? word.toLowerCase() : word))].join(" ");
}

/** `review_comment` → "review comment". */
export function spaced(name: string): string {
  return name.replaceAll("_", " ");
}
