import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { labelAsRead, type ServedLabelTexts } from "../../../api/content/authoring/labelTexts";
import type { LabelListContent } from "../../../api/content/authoring/processContentDecoders";
import { iriLocalName } from "../../../shared/references/shortReferences";
import MarkdownRenderer from "../../../ui/content/MarkdownRenderer";
import Chip from "../../../ui/feedback/Chip";
import Section from "../../../ui/forms/Section";

interface LabelListViewProps {
  readonly list: LabelListContent;
  /** The list's description and its labels' texts, in the person's language as the server gives them (P-21). */
  readonly description: string;
  readonly texts: ServedLabelTexts | null;
}

/** A label list as people read it: what it is for, then each label in the list's order. What a label has none of is
 * left out. The caller names the list. */
export default function LabelListView({ list, description, texts }: LabelListViewProps) {
  const { t } = useTranslation();
  return (
    <div className="space-y-4 text-sm [overflow-wrap:anywhere]">
      {description === "" ? null : <p className="whitespace-pre-wrap">{description}</p>}
      {list.labels.map((label) => {
        const read = labelAsRead(label, texts);
        const { examples, ontology_terms: terms } = label;
        return (
          <Section key={label.key} title={read.name}>
            {read.description === "" ? null : <p className="whitespace-pre-wrap">{read.description}</p>}
            <dl className="space-y-3">
              {read.guidelines === "" ? null : (
                <Part name={t("reviews.collaboration.labels.fields.guidelines")}>
                  <MarkdownRenderer content={read.guidelines} className="app-markdown" />
                </Part>
              )}
              {examples.length === 0 ? null : (
                <Part name={t("reviews.collaboration.labels.fields.examples")}>
                  <ul className="list-disc pl-5">
                    {examples.map((example, index) => (
                      <li key={index} className="whitespace-pre-wrap">
                        {example}
                      </li>
                    ))}
                  </ul>
                </Part>
              )}
              {terms.length === 0 ? null : (
                <Part name={t("reviews.collaboration.labels.fields.ontology_terms")}>
                  <span className="flex flex-wrap gap-2">
                    {terms.map((iri) => (
                      <Chip key={iri} title={iri}>
                        {iriLocalName(iri)}
                      </Chip>
                    ))}
                  </span>
                </Part>
              )}
            </dl>
          </Section>
        );
      })}
    </div>
  );
}

function Part({ name, children }: { readonly name: string; readonly children: ReactNode }) {
  return (
    <div>
      <dt className="app-subsection-title text-sm">{name}</dt>
      <dd>{children}</dd>
    </div>
  );
}
