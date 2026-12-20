import { useTranslation } from "react-i18next";
import type { DocumentViewBlock } from "../../../api/content/mergeBlockDecoders";
import { iriLocalName } from "../../../shared/references/shortReferences";

/**
 * DV-3: each term the project's document view names that a version would no longer have in that role, by its name, the
 * field that names it, and its new name where the change renames it. The review's merge blocks list them, and an import's
 * dry run before the import starts (#283, #289).
 */
export default function DocumentViewTerms({
  blocks,
  names,
  renamed,
}: {
  blocks: readonly DocumentViewBlock[];
  names: Readonly<Record<string, string>>;
  renamed: ReadonlyMap<string, string>;
}) {
  const { t } = useTranslation();
  const name = (iri: string) => names[iri] ?? iriLocalName(iri);
  return (
    <ul className="list-disc pl-5">
      {blocks.map((block) => {
        const to = block.term === null ? undefined : renamed.get(block.term);
        return (
          <li key={`${block.field}:${block.term ?? ""}`}>
            {block.term === null || block.role === null
              ? t("reviews.mergeBlocks.documentViewUnbound")
              : t(`reviews.mergeBlocks.documentViewTerm.${block.role}`, { term: name(block.term) })}{" "}
            <code className="break-all font-mono text-xs">{block.field}</code>
            {to === undefined ? null : <> {t("reviews.mergeBlocks.documentViewRenamed", { term: name(to) })}</>}
          </li>
        );
      })}
    </ul>
  );
}
