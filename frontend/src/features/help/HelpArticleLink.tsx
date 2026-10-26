import { useTranslation } from "react-i18next";
import FieldHelpLink from "../../ui/forms/FieldHelpLink";
import { helpArticleHref, type HelpArticleId } from "./helpArticles";

/** A field's link to its article, with the question the article answers (WA-6). */
export default function HelpArticleLink({ article }: { article: HelpArticleId }) {
  const { t } = useTranslation();
  return <FieldHelpLink href={helpArticleHref(article, t)}>{t(`help.articles.${article}.question`)}</FieldHelpLink>;
}
