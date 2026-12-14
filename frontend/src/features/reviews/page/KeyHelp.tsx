import { useTranslation } from "react-i18next";
import Section from "../../../ui/forms/Section";
import { KEY_HELP } from "../state/keyboard";

/** The review's keys and what each does (`?`). */
export default function KeyHelp() {
  const { t } = useTranslation();
  return (
    <Section title={t("reviews.curation.keys.title")}>
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
        {KEY_HELP.map(([keys, label]) => (
          <div key={label} className="contents">
            <dt className="font-mono">{keys}</dt>
            <dd>{t(`reviews.curation.keys.${label}`)}</dd>
          </div>
        ))}
      </dl>
    </Section>
  );
}
