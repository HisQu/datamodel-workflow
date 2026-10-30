//! Tray words belong to the connector. Both runtimes embed the same bilingual catalogue.

use std::collections::BTreeMap;
use std::sync::OnceLock;

type Catalogue = BTreeMap<String, BTreeMap<String, String>>;

pub fn text(key: &str) -> &'static str {
    static WORDS: OnceLock<Catalogue> = OnceLock::new();
    let words = WORDS.get_or_init(|| serde_json::from_str(include_str!("../../../../src/locales/tray.json")).expect("connector tray texts"));
    let language = language_of(sys_locale::get_locale().as_deref());
    &words[language][key]
}

fn language_of(locale: Option<&str>) -> &'static str {
    match locale.and_then(|locale| locale.split(['-', '_', '.']).next()) {
        Some(language) if language.eq_ignore_ascii_case("de") => "de",
        _ => "en",
    }
}

pub fn render(key: &str, values: &[(&str, &str)]) -> String {
    values.iter().fold(text(key).to_string(), |line, (name, value)| line.replace(&format!("{{{name}}}"), value))
}

#[cfg(test)]
mod tests {
    use super::*;

    // Spec: the tray follows the PC's German locale; other languages use English.
    #[test]
    fn uses_the_pcs_language() {
        for locale in ["de-DE", "de_AT.UTF-8", "DE"] {
            assert_eq!(language_of(Some(locale)), "de");
        }
        assert_eq!(language_of(Some("en-DE")), "en");
        assert_eq!(language_of(None), "en");
    }
}
