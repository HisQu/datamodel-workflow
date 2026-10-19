# R1/R2: Instruktionen und prozedurales Lernen

`2026-10-20` ist das übergebene Ordner-/Quelllabel. Die tatsächliche öffentliche Erfassung erfolgte am **2026-10-19 UTC**. Die Modellbezeichnung der gelieferten Berichte und Gemini-Shares ist **nicht angegeben**; sie wird weder aus Dateinamen noch aus dem Anbieter erschlossen.

## Quellen und Aufgaben

- **R1 – Industry practice:** Packaging, Scope, Aktivierung, Distribution, Versionierung, laufende Sessions, Erstellung aus Erfahrung, Evaluation und Retirement wiederverwendbarer Agenten-Instruktionen. Gelieferter deutscher Bericht: [industry-practice.md](industry-practice.md).
- **R2 – Research literature:** Verfahren zum Lernen prozeduralen Wissens, Evaluationsdesign, Übertragbarkeit, Fehlermodi sowie wissenschaftliche Governance und Datenschutz. Gelieferter deutscher Bericht: [research-literature.md](research-literature.md).

Die beiden Anhänge wurden mit PowerShell `Copy-Item` ohne Textkonvertierung übernommen. Ihre Bytes wurden anschließend unmittelbar mit den gelieferten Dateien verglichen; beide sind identisch. Die Dateinamen der Originalanhänge enden auf `3b1605e7-1f05-4e14-8a29-68620f3a622a-md.md` beziehungsweise `b4cf9a09-4ff4-4aa2-a434-2b568f423651-md.md`. Keine Quellenkorrektur wurde in diese Originale geschrieben. Die nachfolgenden Audits betreffen ausdrücklich die **Gemini-Berichte**, nicht die separate vollständige Prüfung der deutschen Anhänge.

## Capture-Zuordnung

Die Zuordnung wurde am Inhalt ermittelt, nicht an der Reihenfolge der URLs.

| Aufgabe | Öffentlicher Share / ursprünglicher Sharetitel | Unveränderter Capture | Tatsächlicher Capture UTC | Body-Zeichen | Zitations-IDs | Share-URLs |
|---|---|---|---|---:|---:|---:|
| R1 | [2tcr1NZ1ALqU](https://share.gemini.google/2tcr1NZ1ALqU), AI Agent Reusable Instructions Research | [gemini-2tcr1NZ1ALqU.md](gemini-2tcr1NZ1ALqU.md) | 2026-10-19 19:06:47.713613 | 100856 | 90 | 452 |
| R2 | [V2x4eeA4wbm3](https://share.gemini.google/V2x4eeA4wbm3), Procedural Knowledge Learning in LLMs | [gemini-V2x4eeA4wbm3.md](gemini-V2x4eeA4wbm3.md) | 2026-10-19 19:06:51.708627 | 91798 | 107 | 478 |

Ergebnis: **2/2 vollständige Captures**, 192654 Body-Zeichen, **197 originale Zitations-IDs** und 930 URLs über die beiden separat deduplizierten Share-Inventare. Diese Inventare enthalten auch UI-Assets, Visualisierungs-/Discovery-Links und Wrapper. Sie sind kein Literaturdenominator.

## Methode und Grenzen

Die bestehende [fetch_gemini.py](../tools/fetch_gemini.py) wurde unverändert und genau im bisherigen Workflow verwendet: öffentlichen Kurzlink auflösen, öffentliche `ujx1Bf`-RPC-Anfrage ohne Login/Cookies/Accountparameter, vollständige Frames dekodieren, eindeutigen Reportknoten mit identischem wiederholtem Body und vollständiger Zitationszuordnung validieren. Aufrufe aus `docs/research`:

```powershell
python tools/fetch_gemini.py 2tcr1NZ1ALqU 2026-10-20-r1-r2/gemini-2tcr1NZ1ALqU.md --source-label 2026-10-20
python tools/fetch_gemini.py V2x4eeA4wbm3 2026-10-20-r1-r2/gemini-V2x4eeA4wbm3.md --source-label 2026-10-20
```

Die Toolgrenzen bleiben: 30 Sekunden Socket-Timeout, höchstens zwei Versuche, 64 MiB je Antwort. Berichtskörper bleiben zwischen Metadatenkommentar und `End of verbatim report body` unverändert. Metadaten, Zitationsauflösung und URL-Inventar sind Capture-Anhänge, keine nachträgliche Berichtsredaktion. Separate HTML-Visualisierungen wurden nicht als Datenbeleg interpretiert.

Roh-RPC und Status: ignoriertes `../corpus/gemini-rpc/{Sharecode}.rpc.txt` beziehungsweise `.status.json`. Audit-Abrufe, PDFs, extrahierte Volltexte und Abrufprotokolle liegen ausschließlich im ignorierten `../corpus/r1-r2-audit/`. `git check-ignore` wurde für diese Pfade geprüft. Capture-Erfolg bestätigt weder Quellenidentität noch Aussageinhalt.

## Audits und Übergabe

- [R1-Audit](../literature/gemini/r1-instruction-packaging.md) und [R1-Quellenmanifest](gemini-r1-instruction-packaging-sources.json).
- [R2-Audit](../literature/gemini/r2-procedural-learning.md) und [R2-Quellenmanifest](gemini-r2-procedural-learning-sources.json).

Jedes Manifest enthält vorgeschlagene Schlüssel, Titel, Autoren, Jahr, Venue, DOI/URL, einzeln geprüfte Routen und tatsächliche UTC-Zeitpunkte, Identitäts-/Zugriffsstatus, originale cite- und S-/P-IDs, exakte Berichtspassagen, Primärstellen, Claim-Ergebnisse und Lesescope. Unbekannte bibliografische Felder bleiben leer/null. Vorhandene Katalogschlüssel/LIT-IDs werden ausschließlich bei exaktem URL-Treffer referenziert; **neue LIT-IDs vergibt später der Integrator**. Revisionen, Sammelreferenzen und Primär-/Sekundärseiten bleiben getrennt. Bibliografische Korrekturen umfassen auch die Aufteilung synthetischer Sammelzitate und das Zurücknehmen unbelegter Datums-/Venue-Felder; sie sind keine Fehlerzählung atomarer Behauptungen.

Die endgültigen Zahlen und Grenzen stehen pro Bericht am Audit-Anfang und in `counts` des zugehörigen Manifests. Die sieben ausgeschlossenen personenbezogenen Profilseiten, gesperrte OpenReview-Diskussionen, fehlende Primärbelege für Folgearbeiten und nicht verifizierte Rechtsfolgen werden offengelegt. Ein nicht zugänglicher Beleg wird nicht als Widerlegung ausgegeben. Lesestatus höchstens `skimmed`, keine vollständige `read`-/`studied`-Behauptung und kein eigener Modellbenchmark.

Endstand **R1**: 90/90 cite-IDs; 44 Bibliografieeinträge (0 verified, 43 corrected/normalisiert, 1 unresolvable); Quellenattributionen 25 supported, 55 qualified, 10 unsupported. 69 Hauptaussagenbündel: 57 qualified, 11 unsupported, 1 contradicted. 87 Routen liefern Text, 3 nur Shell/Listing; 5 ergänzende Primärrouten.

Endstand **R2**: 107/107 cite-IDs; 29 Bibliografieeinträge (5 verified, 24 corrected/normalisiert, 0 vollständig unresolvable; offene Teilfelder bleiben markiert); Quellenattributionen 102 qualified, 5 unsupported. 62 Hauptaussagenbündel: 47 qualified, 13 unsupported, 2 contradicted. 63 Routen liefern Text, 29 sind nicht zugänglich, 8 nur Shell/Challenge, 7 aus Datenschutzgründen nicht geöffnet; 24 ergänzende Primärrouten. Nicht lesbare Originalrouten können über separat geprüfte Primärquellen aufgelöst sein, ohne dass ihre Zugriffsgrenze verschwindet.

Geschrieben wurden nur die zugewiesenen Dateien und ignorierte Corpus-Belege. `papers.toml`, `meta/`, `wiki/`, der übergeordnete Research-README und andere Agentendateien wurden nicht geändert. Kein Commit/Push, keine Delegation, keine Container. Die Rohbelege bleiben für die geplante Integration erhalten; entsorgbare Buildoutputs fielen nicht an, zurückgewonnener Speicher: **0 Byte**.
