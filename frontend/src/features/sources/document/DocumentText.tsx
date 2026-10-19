import { useTranslation } from "react-i18next";

/** The document's full text, as imported. */
export default function DocumentText({ text }: { text: string }) {
  const { t } = useTranslation();

  return (
    <section>
      <div className="px-4 sm:px-0">
        <h3 className="app-title text-base font-semibold">{t("sources.document.fullText")}</h3>
      </div>
      <div className="app-divider-top mt-6">
        <div className="px-4 py-6 sm:px-0">
          <p className="app-text-muted whitespace-pre-line text-sm">
            {text === "" ? t("sources.document.noFullText") : text}
          </p>
        </div>
      </div>
    </section>
  );
}
