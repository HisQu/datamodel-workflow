import { useTranslation } from "react-i18next";
import type { ClassDefinition, DefinitionChange } from "../../../api/content/classDefinitionDecoders";
import type { Review } from "../../../api/content/reviewDecoders";
import { iriLocalName } from "../../../shared/references/shortReferences";
import { changeToneClass } from "../../../ui/styles/changeStyles";
import { classNames } from "../../../ui/styles/classNames";
import { labelIn } from "../conflicts/conflictTermNames";
import { classExpressionText } from "../diff/classExpressionText";

/**
 * A changed class's definition as a whole, before and after, in words with labels (3 Dec, IM-DATA-MODEL; Johannes, 11:16:
 * "this does not actually give us input on what actually is the conflict"). The sentence above names the change as module
 * B's term verdict judged it; B can't tell wider from narrower, so neither does this: both sides are shown instead.
 */
export default function DefinitionChangeView({
  change,
  term,
  name,
  review,
}: {
  change: DefinitionChange;
  term: string;
  name: string;
  review: Review;
}) {
  const { t, i18n } = useTranslation();
  const kinds =
    review.items.flatMap((item) => item.triples?.termChanges ?? []).find((termChange) => termChange.iri === term)
      ?.kinds ?? [];
  const changes = kinds.map((kind) => t(`reviews.termChanges.${kind}`)).join(", ");
  const side = (definition: ClassDefinition | null, tone: "removed" | "added") => {
    if (definition === null || definition.statements.length === 0)
      return <p className="app-text-muted text-sm">{t("reviews.definition.none")}</p>;
    const termName = (iri: string) => labelIn(definition.labels[iri] ?? [], i18n.language) ?? iriLocalName(iri);
    const words = (key: string, values: Readonly<Record<string, string>>) =>
      t(`reviews.definition.words.${key}`, values);
    return (
      <ul className="space-y-1 text-sm">
        {definition.statements.map((statement) => {
          const text = classExpressionText(statement.expression, termName, words);
          return (
            <li key={`${statement.axiom}:${text}`} className="[overflow-wrap:anywhere]">
              {name}{" "}
              {t(`reviews.predicates.${statement.axiom === "equivalent_class" ? "equivalentClass" : "subClassOf"}`)}{" "}
              <span className={classNames(changeToneClass(tone), "rounded px-1")}>{text}</span>
            </li>
          );
        })}
      </ul>
    );
  };
  return (
    <section className="space-y-2">
      <p className="text-sm">
        {changes === ""
          ? t("reviews.definition.changed", { name })
          : t("reviews.definition.changedAs", { name, changes })}
      </p>
      <div>
        <h4 className="app-subsection-title text-sm">{t("reviews.curation.before")}</h4>
        {side(change.before, "removed")}
      </div>
      <div>
        <h4 className="app-subsection-title text-sm">{t("reviews.curation.after")}</h4>
        {side(change.after, "added")}
      </div>
    </section>
  );
}
