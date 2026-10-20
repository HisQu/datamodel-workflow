# LLM-gestütztes Ontology Engineering und Bottom-up-Modellierung aus Text und Daten, 2023–2026

## Executive Summary

Die peer-reviewte Literatur von 2023 bis Oktober 2026 zeigt einen deutlichen Übergang von **isolierten Ontology-Learning-Teilaufgaben** zu **integrierten, LLM-gestützten Ontology-Engineering-Workflows**. Gleichzeitig bleibt die empirische Evidenz fragmentiert: LLMs4OL misst Term Typing, Taxonomy Discovery und Non-taxonomic Relation Extraction gegen explizite Goldstandards; ESWC-Arbeiten wie *Navigating Ontology Development with Large Language Models* und *Ontology Generation Using Large Language Models* bewerten dagegen primär die Abdeckung von Competency Questions (CQs), OWL-Qualität und Modellierungsfehler; OntoGenix evaluiert aus strukturierten Datensätzen erzeugte Ontologien mittels OQuaRE, OOPS!, Expertenvergleich und Bearbeitungszeit. NeOn-GPT und OntoChat liegen dazwischen und koppeln LLM-Interaktion mit klassischen Ontology-Engineering-Methoden. citeturn16view0turn25search10turn13view0

Die wichtigste methodische Schlussfolgerung lautet: **„gute Ontologie“ ist in diesen Arbeiten keine einheitliche Zielvariable.** Eine hohe CQ-Abdeckung bedeutet nicht automatisch eine axiomatisch saubere Ontologie, und hohe Überdeckung eines Vokabulars bedeutet nicht automatisch gute Modellierungsentscheidungen. Besonders deutlich wird dies in der ESWC-2025-Studie: GPT-4 erreicht bei unabhängiger Generierung mit Memoryless-CQbyCQ eine strikte CQ-Abdeckung von **0,91**, während Ontogenia **0,84** erreicht; gleichzeitig finden OOPS!- und Expertenanalysen weiterhin falsche Domains/Ranges, überflüssige Elemente und modellspezifische Strukturfehler. citeturn24view3

Auf der elementaren Ontology-Learning-Ebene sind LLM-Ergebnisse ebenfalls stark aufgaben- und domänenabhängig. Im ursprünglichen LLMs4OL-Paper erreicht GPT-3.5 bei WordNet-Term-Typing **91,7 MAP@1**, während medizinische Ontologien deutlich schwieriger sind; bei nicht-taxonomischer Relationsextraktion liegt das beste Zero-shot-Ergebnis bei **49,5 F1**, Fine-Tuning steigert es auf **53,1 F1**. Die Ergebnisse sprechen gegen die Annahme, dass allgemeine LLM-Sprachkompetenz bereits ausreichendes ontologisches Domänenwissen oder taxonomisches Reasoning impliziert. citeturn20view0turn21view2

Für produktive Ontologieentwicklung ist OntoGenix besonders aufschlussreich. In sechs kommerziellen CSV-Datensätzen verkürzte der LLM-gestützte Ausgangsentwurf die gemessene Modellierungszeit in allen Fällen um **26,2 bis 218,6 Minuten beziehungsweise 8,2–58,3 %**. Gleichzeitig meldete OOPS! bei den OntoGenix-Ontologien **59 Pitfall-Vorkommen** gegenüber **38** bei menschlich entwickelten Ontologien, darunter **11 versus 4 kritische** und **22 versus 13 wichtige** Pitfalls. Automatisierung erzeugt hier also einen realen Produktivitätsgewinn, aber keineswegs eine Dominanz hinsichtlich Modellierungsqualität. fileciteturn2file0L1-L2 fileciteturn2file1

NeOn-GPT illustriert dasselbe Problem auf struktureller Ebene. Gegenüber der Stanford Wine Ontology als Referenz erzeugte die Pipeline **387 statt 911 Axiome**, **39 statt 77 Klassen**, **24 statt 13 Object Properties**, **12 statt 1 Data Property** und **25 statt 161 Individuals**. Die Ontologie war damit nicht schlicht „schlechter“, sondern modellierte die Domäne in einer deutlich anderen Granularität. Das Paper berichtet, dass iterative Validierung Syntax- und wichtige OOPS!-Probleme reduzieren kann, während kleinere Pitfalls und fachliche beziehungsweise prozedurale Modellierungsentscheidungen schwieriger bleiben. citeturn3view3turn4view1

OntoChat liefert einen anderen Evidenztyp: Human-in-the-loop-Anforderungsgewinnung, CQ-Extraktion, Clustering und Ontologietests. Aus der veröffentlichten Confusion Matrix von **TP=25, TN=24, FP=3, FN=4** ergeben sich rechnerisch **87,5 % Accuracy, 89,3 % Precision, 86,2 % Recall und 87,7 % F1** für den untersuchten CQ-basierten Testschritt. Die Stichproben sind allerdings klein — unter anderem 23 Personen in der allgemeinen Befragung, sechs Domänenexpert:innen bei der kollaborativen User-Story-Erzeugung und acht Ontologieexpert:innen bei Teilen der CQ-Evaluation — und die Evaluation konzentriert sich stark auf eine Musikdomäne. citeturn8view0turn8view1

Für die vom Nutzer besonders angesprochene **Bottom-up-Modellierung aus Textkorpora** besteht weiterhin eine bemerkenswerte Lücke. Keine der zentralen Arbeiten evaluiert in einem einzigen kontrollierten Experiment die ganze Kette

**Rohkorpus → Terme → Konzepte → Taxonomie → nicht-taxonomische Relationen → logische Axiome → CQ-Abdeckung → Qualitäts-/Pitfall-Analyse**

gegen einen einheitlichen, eingefrorenen Goldstandard. LLMs4OL isoliert primitive Lernaufgaben; die ESWC-Generierungsarbeiten starten überwiegend von Requirements/CQs; NeOn-GPT verwendet Domänenbeschreibungen und methodische Leitfäden; OntoGenix startet von strukturierten CSV-Dateien. DRAGON-AI kommt einem textgestützten Bottom-up-Szenario am nächsten, indem es Retrieval aus bestehenden Ontologien und unstrukturierten Textquellen zur Konstruktion neuer Ontologieelemente kombiniert, bewertet aber primär *de novo* erzeugte Terme in zehn bestehenden Ontologien und nicht eine vollständige Ontologieinduktion aus einem Rohkorpus. citeturn20view0turn25search4turn3view3

Die Literatur legt deshalb für einen fairen Vergleich zweier Modellierungsworkflows ein **mehrschichtiges Evaluationsprotokoll** nahe: dieselben eingefrorenen Textdokumente, derselbe Goldstandard, dieselben CQs und Modellversionen; getrennte Messung von Term-/Taxonomie-/Relationsqualität, logischer Konsistenz, CQ-Abdeckung, OOPS!-Pitfalls, Expertenqualität, Korrekturaufwand sowie Kosten und Laufzeit. Genau ein solches Protokoll wird weiter unten vorgeschlagen.

## Abgrenzung, Suchstrategie und Evidenzbild

Berücksichtigt wurden peer-reviewte Veröffentlichungen von 2023 bis einschließlich 20. Oktober 2026, deren Kernbeitrag entweder LLM-gestütztes Ontology Learning, Ontologieerzeugung, Ontologiepopulation, Requirements-to-OWL-Modellierung oder empirische Evaluation LLM-generierter Ontologien ist. Der Schwerpunkt liegt auf ISWC, ESWC und den LLMs4OL-Challenges sowie auf einschlägigen Journals. Ergänzend wurden inhaltlich besonders relevante peer-reviewte Arbeiten außerhalb dieser Venue-Liste berücksichtigt, insbesondere OntoGenix und DRAGON-AI. Die eingeschlossenen Primärarbeiten sind englischsprachig; eine gleichwertige deutschsprachige Originalpublikation in der untersuchten Kernmenge ließ sich nicht identifizieren.

Nicht jede Arbeit, die „LLM“ und „Ontology“ kombiniert, fällt in diesen Kern. So ist OLaLa auf der K-CAP 2023 eine relevante LLM-Arbeit, aber eine **Ontology-Matching**- und nicht eine Bottom-up-Ontology-Engineering-Arbeit; sie wird deshalb nicht als Generierungsstudie behandelt. OLaLa erschien als Hertling und Paulheim, *OLaLa: Ontology Matching with Large Language Models*, K-CAP 2023, S. 131–139, DOI **10.1145/3587259.3627571**. citeturn16view1 Text2KGBench wird aus demselben Grund nicht als Ontologieinduktion gezählt: dort dient eine bereits existierende Ontologie der textbasierten Knowledge-Graph-Erzeugung, nicht als zu lernendes Artefakt. citeturn16view1

Auch Sekundärliteratur wird von den empirischen Primärstudien getrennt. Die 2026 erschienene Semantic-Web-Übersichtsarbeit *Large Language Models for Ontology Engineering*, DOI **10.1177/22104968261465514**, ist als Kartierung des Feldes wertvoll, wird hier aber gemäß der Priorisierung auf Originalarbeiten nicht als eigenständiges Experiment gezählt. citeturn17search16 Analog ist Shimizu und Hitzlers *Accelerating Knowledge Graph and Ontology Engineering with Large Language Models*, *Journal of Web Semantics* 85 (2025), 100862, DOI **10.1016/j.websem.2025.100862**, eher eine konzeptionelle Forschungsagenda als ein Benchmark mit Goldstandard und quantitativen Workflow-Ergebnissen; für Felddesign und Begrifflichkeit ist sie relevant, aber nicht mit den folgenden Experimenten gleichzusetzen. citeturn12search2

Eine wichtige terminologische Unterscheidung ist für die Interpretation der Tabellen nötig. **Ontology Learning** bezeichnet in LLMs4OL überwiegend einzelne Lernoperationen wie Term Typing oder Taxonomy Discovery. **Ontology Generation** in den ESWC-Arbeiten bedeutet meist Requirements/CQs → OWL. **Ontology Population** ordnet Instanzen oder neue Elemente in eine vorhandene Ontologie ein. **Bottom-up-Modellierung** im engeren Sinn beginnt dagegen mit Text- oder Datenevidenz und konstruiert daraus zunehmend abstrakte konzeptuelle Strukturen. Diese Paradigmen teilen Technologien, aber ihre Metriken sind nicht direkt austauschbar. citeturn20view0turn24view2turn25search4

Eine zweite Abgrenzung betrifft das Publikationsjahr. NeOn-GPT und OntoChat gehören fachlich zu den **ESWC-2024-Satellite-Events**, erschienen aber im LNCS-Band 15344 erst 2025 online. Im Folgenden wird jeweils beides angegeben, damit Konferenzjahr und formales Publikationsdatum nicht vermischt werden.

## Einzelstudien und Challenge-Berichte

**Babaei Giglou, H.; D’Souza, J.; Auer, S. (2023): “LLMs4OL: Large Language Models for Ontology Learning.” In: *The Semantic Web – ISWC 2023*, LNCS 14265, S. 408–427. DOI: 10.1007/978-3-031-47240-4_22.** Das Paper operationalisiert LLM-basiertes Ontology Learning als drei empirische Aufgaben: **A: Term Typing**, **B: Taxonomy Discovery** und **C: Non-taxonomic Relation Extraction**. Es ist damit weniger ein kompletter Ontology-Engineering-Agent als ein sauber zerlegter Benchmark ontologischer Grundoperationen. citeturn16view0turn25search0

Evaluiert werden WordNet, GeoNames, UMLS-Unterontologien beziehungsweise -Terminologien — NCI, MEDCIN und SNOMEDCT_US — sowie schema.org. Für Task A umfassen die Trainingsbestände laut Paper beispielsweise 40.559 WordNet-, 8.078.865 GeoNames-, 96.177 NCI-, 277.028 MEDCIN- und 278.374 SNOMEDCT_US-Einträge. Task B enthält unter anderem 689 GeoNames-, 127 UMLS- und 797 schema.org-Typen; positive und negative Taxonomiepaare werden explizit konstruiert. Task C verwendet UMLS mit 53 nicht-taxonomischen Relationstypen. Goldstandard ist jeweils die vorhandene ontologische beziehungsweise terminologische Struktur. citeturn20view0

Für Term Typing wird **MAP@1**, für Taxonomy Discovery und Relation Extraction **F1** verwendet. Untersucht werden elf Modellinstanzen aus neun Familien: BERT-Large, PubMedBERT, BART-Large, Flan-T5-Large/XL, BLOOM-1.7B/3B, GPT-3, GPT-3.5, LLaMA-7B und GPT-4. Das Zero-shot-Design vergleicht mehrere Promptvarianten, insbesondere Prefix- und Cloze-Formulierungen; Task C wird als Relation-True/False-Entscheidung formuliert. Zusätzlich werden Flan-T5-Large und -XL fine-getuned. Für das Fine-Tuning nennt das Paper AdamW mit Lernrate \(10^{-5}\), Batch-Größe 8 für Large und 4 für XL und datensatzabhängige Epochenzahlen. Ein Zufallsseed ist im Paper nicht angegeben. citeturn20view0turn21view0turn21view2

Quantitativ ist die Varianz über Domänen groß. Bei WordNet erreicht GPT-3.5 **91,7 MAP@1**. Für NCI erreicht GPT-4 **16,1**, während BLOOM-3B bei SNOMEDCT_US **37,7** und bei MEDCIN **29,8** erreicht. Für Taxonomy Discovery liegen die besten berichteten Zero-shot-Werte bei **67,8 F1** für GeoNames mit GPT-3.5, **78,1** für UMLS mit GPT-4 und **74,4** für schema.org mit GPT-3.5. Bei Task C erreicht Flan-T5-XL zero-shot **49,5 F1**; Fine-Tuning steigert diesen Wert auf **53,1**. Fine-Tuning verbessert außerdem einzelne medizinische Term-Typing-Aufgaben erheblich, etwa MEDCIN auf **51,8 MAP@1** mit Flan-T5-XL. Das Paper enthält bei GeoNames eine kleine interne Inkonsistenz zwischen Fließtext und Ergebnistabelle; für Vergleiche sollte deshalb die tabellierte Kennzahl zusammen mit der Originaltabelle archiviert werden, statt sie stillschweigend zu harmonisieren. citeturn20view0turn21view2

Qualitativ ist das zentrale Ergebnis, dass allgemeine LLMs zwar relevantes lexikalisches Wissen besitzen, aber domänenspezifisches ontologisches Wissen und hierarchisches Reasoning nicht zuverlässig aus ihrem Sprachwissen ableiten. Das Paper veröffentlicht Code, Prompt-Templates und Datensätze und ist damit für Replikationsstudien vergleichsweise gut aufgestellt; nicht vollständig kontrollierbar bleiben proprietäre Modellversionen und fehlende Seeds. citeturn20view0turn17search0

**Saeedizade, M. J.; Blomqvist, E. (2024): “Navigating Ontology Development with Large Language Models.” In: *The Semantic Web – ESWC 2024*, LNCS 14664, S. 143–161. DOI: 10.1007/978-3-031-60626-7_8.** Diese Arbeit verschiebt die Zielgröße von isolierten Ontology-Learning-Klassifikationen auf **Requirements-to-OWL-Modellierung**. Verglichen werden verschiedene Promptstrategien, darunter CQ-by-CQ, Chain-of-Thought, Chain-of-Thought Self-Consistency und Graph-of-Thought. In Vorversuchen werden außerdem Zero-shot/Waterfall-Varianten und GPT-3.5 untersucht; für die Hauptstudie wird GPT-4 verwendet, weil schwächere Varianten die vorab gesetzten Qualitätsanforderungen nicht erreichten. citeturn25search10turn18view2turn19view2

Der Gold-/Referenzbestand besteht aus drei „Ontology Stories“ aus den Domänen **Theatre, Music und Hospital**, jeweils mit ungefähr 14 CQs und einer zusätzlichen Aussage. Zum Vergleich stehen 60 studentische OWL-Dateien zur Verfügung: zehn Gruppen eines Master-Kurses erstellten für jede der drei Geschichten eine frühe und eine finale Ontologie. Die Studierenden hatten zuvor grundlegende Ontologie- und Protégé-Unterweisung, aber keine umfangreiche Ontology-Engineering-Erfahrung. Die finalen Ontologien enthalten im Mittel ungefähr 23±3 Klassen, 24±5 Object Properties und 8±3 Datatype Properties. citeturn18view1turn19view3

Die primäre Kennzahl ist **CQ Coverage**: Für jede CQ wird geprüft, ob auf Basis der erzeugten Ontologie eine passende SPARQL-Abfrage formulierbar ist. Berichtet werden eine strikte Variante und eine Variante, in der geringfügige Modellierungsfehler ignoriert werden. Zusätzlich prüfen die Autor:innen Syntax, Reasoner-Konsistenz beziehungsweise Inferenzfähigkeit sowie konkrete Modellierungskonstrukte wie `EquivalentClass`, Reifikation, Domains/Ranges, Subklassenhierarchien, Datatype Properties und Instanzen. Jede Kombination aus Technik und Story wird mehrfach — in der Hauptbeschreibung dreimal — ausgeführt und gemittelt. Die Azure-API-Konfiguration verwendet für GPT-4 Temperatur und Penalty von 0. citeturn18view1turn18view2turn19view3

Die detaillierte Auswertung zeigt keine universell beste Prompttechnik. Wenn geringfügige Fehler ignoriert werden, erreicht CQbyCQ beispielsweise in der Music-Story **1,00** bei Datatype-Property-CQs, **0,94** bei Object-Property-CQs und jeweils **1,00** bei Reifikation und Restriktionen. Im Theatre-Szenario fällt CQbyCQ bei Restriktionen dagegen auf **0,33**, während CoT und GoT dort **1,00** erreichen. Das zeigt, dass „ein Prompting-Verfahren“ nicht unabhängig vom modellierten OWL-Konstrukt bewertet werden sollte. citeturn19view1

Die LLM-Ergebnisse liegen insgesamt näher an den finalen studentischen Ontologien als an deren ersten Versionen; CQbyCQ ist besonders stark bei einfacheren Properties und Reifikationen, CoT/GoT können bei Restriktionen Vorteile besitzen. Die Autoren diskutieren selbst Risiken durch öffentliche Ontologiegeschichten, mögliche Datenkontamination, beschränkte Domänenzahl, Kosten und Kontextverlust. Modell-/API-Drift bleibt ein Reproduzierbarkeitsproblem; Seeds sind nicht angegeben. citeturn19view0turn19view1

**Fathallah, N.; Das, A.; De Giorgis, S.; Poltronieri, A.; Haase, P.; Kovriguina, L. (ESWC-2024-Satellite; LNCS-Publikation 2025): “NeOn-GPT: A Large Language Model-Powered Pipeline for Ontology Learning.” In: *The Semantic Web: ESWC 2024 Satellite Events*, LNCS 15344, S. 36–50. DOI: 10.1007/978-3-031-78952-6_4.** NeOn-GPT versucht explizit, eine klassische Ontology-Engineering-Methodik mit generativen Modellen zu verbinden: Requirements und CQs werden in Konzeptualisierung und schließlich Turtle/OWL überführt. Die Pipeline nutzt Rollenprompts, Chain-of-Thought-Elemente und Few-shot-Beispiele; RDFLib dient der Syntaxvalidierung, HermiT der Konsistenzprüfung und OOPS! der Pitfall-Analyse, wobei Validatorfeedback wiederum in den Generierungszyklus eingespeist werden kann. citeturn2view4turn3view3

Die Fallstudie basiert auf der **Stanford Wine Ontology** und einem Ontologieentwicklungsleitfaden. Verglichen werden grob eine direkte Zero-shot-Variante, eine leitfadengestützte Variante und die vollständige NeOn-GPT-Pipeline. GPT-3.5 wird nach einem vorgelagerten Vergleich mit unter anderem Llama und PaLM als Hauptmodell eingesetzt; für diesen Modellauswahlschritt berichtet das Paper keine vollständige numerische Benchmarkmatrix. Temperatur, `top_p` und Zufallsseeds sind für das Hauptexperiment nicht spezifiziert. citeturn3view3turn4view0

Die strukturelle Gegenüberstellung ist instruktiv. Gold versus NeOn-GPT: **911 vs. 387 Axiome**, **657 vs. 139 logische Axiome**, **77 vs. 39 Klassen**, **13 vs. 24 Object Properties**, **1 vs. 12 Data Properties**, **161 vs. 25 Individuals**. Die Referenzhierarchie reicht bis Ebene 3; die generierte Ontologie nur bis Ebene 2. Bei den 39 NeOn-GPT-Klassen sind 36 Blätter beziehungsweise Klassen ohne Unterklassen, bei der Referenz 67 von 77. citeturn4view1turn3view3

Qualitativ verbessert die methodisch strukturierte Pipeline die Ergebnisse gegenüber den einfacheren Promptvarianten: Syntaxprobleme, Redundanzen sowie kritische/wichtige OOPS!-Befunde können durch Feedbackschleifen behoben werden. Kleinere Pitfalls sowie fachlich anspruchsvolle Modellierungsentscheidungen bleiben schwieriger. Wichtig ist, dass hier **keine Precision-/Recall-/F1-Evaluation des gesamten Goldgraphen** vorliegt; die strukturellen Counts dürfen daher nicht als Genauigkeitswerte interpretiert werden. Der Code wird öffentlich bereitgestellt; Seeds bleiben unspezifiziert. citeturn2view4turn3view3

**Zhang, B.; Carriero, V. A.; Schreiberhuber, K.; Tsaneva, S.; Sánchez González, L.; Kim, J.; de Berardinis, J. (ESWC-2024-Satellite; 2025): “OntoChat: A Framework for Conversational Ontology Engineering Using Language Models.” In: *The Semantic Web: ESWC 2024 Satellite Events*, LNCS 15344, S. 102–121. DOI: 10.1007/978-3-031-78952-6_10.** OntoChat behandelt Ontologieentwicklung ausdrücklich als **konversationellen Human-in-the-loop-Prozess**. Der Workflow unterstützt Requirements Elicitation, User Stories, CQ-Erzeugung beziehungsweise -Extraktion, CQ-Clustering und CQ-basiertes Ontologietesten und wird unter anderem anhand der Music Meta Ontology beziehungsweise des Polifonia-Kontexts untersucht. citeturn7view0turn8view0

Die Evaluation ist stärker nutzerzentriert als bei LLMs4OL. Eine allgemeine Online-Befragung umfasst **23 Ontologieexpert:innen**, von denen 60,8 % eine starke Ontology-Engineering-Expertise angeben. Die kollaborative User-Story-Erzeugung wird mit **sechs** Domänenexpert:innen untersucht; CQ-Extraktion und -Clustering werden mit **acht** Ontologieexpert:innen evaluiert. Das CQ-basierte Ontologietesten verwendet 56 positive beziehungsweise künstlich negative CQ-Fälle. Exakte aggregierte Likert-Mittelwerte sind im zugänglichen Text nicht für alle User-Study-Schritte tabellarisch ausgewiesen und sollten deshalb nicht nachträglich geschätzt werden. citeturn8view0turn8view1

Für den Ontologietest berichtet die Arbeit die Confusion Matrix **25 TP, 24 TN, 3 FP, 4 FN**. Daraus ergeben sich rechnerisch Accuracy **87,5 %**, Precision **89,3 %**, Recall **86,2 %** und F1 **87,7 %**. Diese Zahlen sind nicht als End-to-end-Qualität einer automatisch erzeugten Ontologie zu interpretieren, sondern als Performanz des konkreten CQ-basierten Testschritts. citeturn8view1

Die qualitative Stärke von OntoChat liegt in der Einbettung des LLM in einen kollaborativen Prozess und nicht in einer Behauptung vollautomatischer Ontologieerzeugung. Die wesentlichen Limitierungen sind die kleinen Human-Study-Stichproben, die Konzentration auf wenige beziehungsweise eine zentrale Domäne und das Fehlen eines großen textkorpusbasierten Goldbenchmarks. Code und zusätzliche Artefakte werden öffentlich bereitgestellt; Modellseed und vollständige Inferenzparameter sind nicht durchgehend spezifiziert. citeturn7view0turn8view2

**Toro, S.; Anagnostopoulos, A. V.; Bello, S. M.; et al. (2024): “Dynamic Retrieval Augmented Generation of Ontologies using Artificial Intelligence (DRAGON-AI).” *Journal of Biomedical Semantics* 15, Art. 19. DOI: 10.1186/s13326-024-00320-3.** Obwohl nicht in einer der primär genannten Venue-Reihen erschienen, ist DRAGON-AI für die Frage nach Bottom-up-Modellierung besonders wichtig, weil das Verfahren Retrieval-Augmented Generation über **bestehende Ontologien und unstrukturierte Textquellen** einsetzt, um textuelle und logische Ontologiekomponenten zu erzeugen. citeturn25search4

Die Arbeit evaluiert *de novo term construction* über **zehn unterschiedliche Ontologien** und kombiniert automatische Strukturvergleiche mit umfangreicher manueller Expert:innenbewertung. Goldstandard beziehungsweise Referenz sind vorhandene Ontologieelemente, die im Evaluationsdesign rekonstruiert beziehungsweise vorhergesagt werden. Das Paper berichtet hohe Präzision bei der Relationserzeugung, allerdings etwas unter einem logikbasierten Reasoning-Verfahren; erzeugte Definitionen werden von Expert:innen häufig als akzeptabel eingestuft, aber im Mittel schlechter als menschliche Definitionen. Besonders domänenkundige Evaluator:innen erkennen Fehler in KI-generierten Definitionen häufiger. citeturn25search4

Für die hier geforderte Vergleichsmatrix ist eine Einschränkung wichtig: Die in den von mir verifizierten offiziellen Metadaten zugängliche Ergebniszusammenfassung gibt die exakten numerischen Precision-/Definition-Rating-Werte nicht vollständig wieder. Diese Zahlen werden daher **nicht rekonstruiert oder geschätzt**, sondern unten als „im Paper, hier nicht sicher extrahiert“ gekennzeichnet. Dasselbe gilt für einzelne Samplingparameter und Seeds. Die Arbeit ist dennoch methodisch zentral, weil sie zeigt, wie vorhandenes ontologisches Wissen und Textretrieval kombiniert werden können, statt das LLM aus einem nackten Prompt eine ganze Ontologie halluzinieren zu lassen. citeturn25search4

**Val-Calvo, M.; Egaña Aranguren, M.; Mulero-Hernández, J.; Almagro-Hernández, G.; Deshmukh, P.; Bernabé-Díaz, J.-A.; Espinoza-Arias, P.; Sánchez-Fernández, J.-L.; Mueller, J.; Fernández-Breis, J.-T. (2025): “OntoGenix: Leveraging Large Language Models for Enhanced Ontology Engineering from Datasets.” *Information Processing & Management* 62(3), 104042. DOI: 10.1016/j.ipm.2024.104042.** OntoGenix erzeugt aus strukturierten CSV-Datensätzen mit GPT-4 semi-automatisch OWL-Ontologien und RML-Mappings. Es ist damit eine ausgesprochen relevante Bottom-up-Arbeit, allerdings **data-to-ontology**, nicht im engeren Sinn raw-text-to-ontology. citeturn23search0turn23search8 fileciteturn1file3L61-L69

Evaluiert werden sechs kommerzielle Kaggle-Datensätze: **Airlines Customer Satisfaction, Amazon Ratings, BigBasket Products, Brazilian E-commerce, Consumer/Customer Complaint und E-commerce Transactions**. Für jeden Datensatz existieren sowohl eine OntoGenix- als auch eine unabhängig erstellte menschliche Ontologie. Zwei Ontology Engineers mit jeweils mindestens fünf Jahren Erfahrung erstellten je drei menschliche Ontologien; ein dritter Ontology Engineer mit mehr als zehn Jahren Erfahrung nahm die qualitative Gegenüberstellung vor. fileciteturn2file0L1-L2

Die quantitative Evaluation ist für das Feld ungewöhnlich breit. Sie umfasst **19 OQuaRE-Metriken** mit Rohwerten und auf 1–5 skalierten Qualitätsscores, **OOPS!** mit 41 Pitfall-Typen, strukturelle Vergleiche sowie Modellierungs- und Nachbearbeitungszeit. Je nach Datensatz stimmen menschliche und OntoGenix-Ontologien bei **10 bis 17 von 19 OQuaRE-Scores** überein. OntoGenix erzielt häufiger höhere Werte bei RFCOnto, NOMOnto, RROnto und ANOnto — also stärker inhalts-/annotationsbezogenen Kennzahlen — während menschliche Ontologien häufiger bei WMCOnto2, DITOnto und PROnto Vorteile haben, die stärker die strukturelle Komplexität widerspiegeln. fileciteturn2file0L1-L2

OOPS! identifiziert insgesamt **59 Pitfall-Vorkommen in OntoGenix-Ontologien gegenüber 38 in menschlichen Ontologien**. Die Aufschlüsselung lautet kritisch **11/4**, wichtig **22/13**, minor **26/21** für OntoGenix/Mensch. Auf Datensatzebene liegt die Zahl menschlich/LLM-generiert bei Airlines **4/13**, Amazon **6/7**, BigBasket **6/8**, Brazilian **8/9**, Customer **8/12**, E-commerce **6/10**; OntoGenix hat damit in allen sechs Fällen mehr gemeldete Pitfalls. Wiederkehrende Probleme sind unter anderem fehlende Disjointness, nicht explizit deklarierte inverse Relationen und problematische `equivalentClass`-Axiome. fileciteturn2file0L1-L2

Die Expertenanalyse zeigt zugleich Vorteile: OntoGenix erzeugt konsequent reichhaltigere Annotationen, teilweise mehrsprachig, und deckt die Datensätze weitgehend ab. Probleme entstehen durch konzeptuelle Fehlentscheidungen, etwa inkorrekte Äquivalenzen zu schema.org, Synonyme als separate Klassen oder denselben Sachverhalt in unpassenden Property-Typen. Besonders wichtig ist der beobachtete **Modellierungsstil-Effekt**: Ein Mensch modelliert beispielsweise kategoriale Ausprägungen als Individuals, während OntoGenix dafür eine Taxonomie erzeugt. Goldvergleich allein vermischt hier Fehler mit legitimen ontologischen Designalternativen. fileciteturn2file0L1-L2

Der praktische Nutzen ist trotzdem messbar: Die LLM-Vorlage spart über alle sechs Datensätze **8,2–58,3 %** der Modellierungszeit beziehungsweise **26,2–218,6 Minuten**; der Aufwand zur Transformation des OntoGenix-Ergebnisses in die menschliche Zielontologie wird stets mit höchstens 3 auf einer 1–5-Skala bewertet und überwiegend als gering eingestuft. Der Reproduzierbarkeitsstand ist gut: öffentliches OntoGenix-Repository, separates Evaluationsrepository, beide Ontologievarianten, OQuaRE-Rohdaten und OOPS!-Outputs sind vorhanden. LLM-Seeds sind nicht angegeben. fileciteturn2file1 fileciteturn2file0L1-L2

**Lippolis, A. S.; Saeedizade, M. J.; Keskisärkkä, R.; Zuppiroli, S.; Ceriani, M.; Gangemi, A.; Blomqvist, E.; Nuzzolese, A. G. (2025): “Ontology Generation Using Large Language Models.” In: *The Semantic Web – ESWC 2025*, LNCS 15718, S. 321–341. DOI: 10.1007/978-3-031-94575-5_18.** Diese Arbeit ist die bislang systematischste Fortsetzung des Requirements-to-OWL-Strangs. Der Benchmark enthält **zehn Ontologien, 100 unterschiedliche CQs und 29 User Stories** und vergleicht zwei neue Generierungsstrategien: **Memoryless CQbyCQ** und **Ontogenia**. citeturn13view0turn24view3

Es gibt zwei Experimente. Bei der **independent generation** wird GPT-4-1106 mit beiden Methoden auf dem vollständigen Datensatz untersucht. Bei der **incremental generation** werden GPT-4-1106, o1-preview und Llama-3.1-405-Instruct-16b anhand dreier SemanticWebCourse-Stories mit insgesamt 45 CQs verglichen; die studentischen ersten und finalen Ontologien sowie die ältere CQbyCQ-Methode dienen als Baselines. Für GPT-4 werden Temperatur und Penalty auf 0 gesetzt; o1-preview und Llama laufen mit den jeweiligen Default-Parametern. Seeds werden nicht spezifiziert. citeturn24view3

Die primäre Metrik bleibt die von zwei Ontology Engineers manuell geprüfte CQ-Abdeckung. Für die unabhängige Generierung erreicht Memoryless CQbyCQ **0,91** strikt beziehungsweise **0,94** bei Ignorieren kleiner Fehler; Ontogenia erreicht **0,84** beziehungsweise **0,89**. Bei komplexen CQs dreht sich das Bild: Memoryless erzielt in der ausgewiesenen Kategorie **0**, Ontogenia **0,66**. Die Arbeit bestätigt damit den bereits 2024 sichtbaren Befund, dass eine Methode für einfache lokale Modellierung sehr gut sein kann und bei Abhängigkeiten beziehungsweise komplexen Restriktionen trotzdem scheitert. citeturn24view3

Zusätzlich werden **OOPS!-Pitfalls, überflüssige Ontologieelemente und qualitative Expertenratings** erhoben. Die OOPS!-Analyse zeigt beispielsweise bei `P19` — mehreren Domains/Ranges — für Memoryless GPT-4/Llama/o1 **23/32/1** Vorkommen und für Ontogenia **4/15/0**; bei Zyklusproblemen `P06` erzeugt Ontogenia GPT-4/Llama/o1 **5/0/11** Vorkommen. Das unterstreicht, dass auch hohe CQ-Abdeckung strukturelle Probleme verbergen kann. citeturn24view3

In der qualitativen Bewertung erzielt Ontogenia mit o1-preview besonders hohe Adequacy-Werte: Music **0,96**, Theatre **1,00**, Hospital **1,00**; dieselbe Technik mit Llama erreicht **0,86/0,63/0,66**. Die Autor:innen beobachten zugleich inkorrekte Domains/Ranges in generierten Dateien, bei Llama außerdem inkonsistente Benennungen, Redundanzen, zirkuläre Referenzen und malformed cardinalities. Die vollständige mehrdimensionale Bewertung konnte aus Ressourcen- und Zeitgründen nicht für jede erzeugte Ontologie durchgeführt werden. citeturn24view3

Zur Reproduzierbarkeit stellt das Projekt Datensatz, Prompts, generierte OWL-Dateien und qualitative Auswertungen öffentlich bereit. Das ist ein deutlicher Fortschritt gegenüber reinen API-Demonstratoren; die fehlenden Seeds und die Verwendung proprietärer, versionierter Modelle verhindern dennoch bitgenaue Reproduktion. citeturn24view3

**Bhattacharya, U.; de Boer, M.; Sosnovsky, S. (2026): “Ontology Population Using LLMs: Which Factors Matter?” In: *The Semantic Web – ESWC 2026*, LNCS 16549, S. 3–23. DOI: 10.1007/978-3-032-25156-5_1.** Diese Arbeit fragt nicht primär, ob ein einzelnes LLM „gut“ ist, sondern **welche experimentellen Faktoren Ontology Population beeinflussen**. Drei leichtgewichtige Ontologien und vier LLMs werden unter Variationen von Prompting, Domänenkontext, Ontologiestruktur, Labelsemantik und Samplingtemperatur untersucht. citeturn25search6turn24view2

Die Experimente umfassen mindestens Zero-shot- und **3-shot**-Bedingungen sowie Temperaturwerte **0,0, 0,2, 0,4, 0,6, 0,8 und 1,0**. Die Autoren untersuchen außerdem semantische Distanzen zwischen Konzept- und Individuenlabels mittels Embeddings. Das öffentliche Repository enthält Ontologiedateien, Zero-/Few-shot-Datasets, Prompttemplates, Run-Argumente, Resultate, Zusatzfiguren und Quellcode. fileciteturn5file0L1-L2 fileciteturn9file0L1-L2

Das wichtigste qualitative Ergebnis ist, dass größere Modelle weniger Ergebnisvarianz zeigen, Few-shot-Prompting sowohl großen als auch kleineren Modellen hilft und höhere Temperatur die Performanz tendenziell verschlechtert. Besonders schwierig wird Population, wenn die semantische Distanz zwischen Individuenlabels und den korrekten Konzeptlabels groß ist; LLMs tendieren dann zu oberflächlicher Labelähnlichkeit statt stabiler hierarchischer Einordnung. citeturn24view2

Der Reproduzierbarkeitsstand ist unter den Arbeiten der Kernmenge einer der besten, weil Code, Daten, Prompttemplates, Ergebnisdateien und Run-Konfigurationen gemeinsam archiviert sind. fileciteturn5file0L1-L2 Die exakten Modellnamen und vollständigen numerischen Resultattabellen sind in den Supplementen beziehungsweise Run-Verzeichnissen enthalten; soweit sie in den hier verifizierten Proceedings-Metadaten nicht eindeutig extrahierbar waren, werden sie in der Vergleichstabelle bewusst als **nicht sicher extrahiert** statt als Schätzung angegeben.

**Giglou, H. B.; D’Souza, J.; Auer, S. (2024): “LLMs4OL 2024 Overview: The 1st Large Language Models for Ontology Learning Challenge.” *Open Conference Proceedings* 4, ISWC-assoziierte Challenge. DOI: 10.52825/ocp.v4i.2473.** Die erste LLMs4OL-Challenge operationalisiert den 2023 eingeführten Ansatz als Shared Task und behält die Kernaufgaben Term Typing, Taxonomy Discovery und Non-taxonomic Relation Extraction bei. Challenge-Daten, Wettbewerbssplits und Evaluationsinfrastruktur werden öffentlich bereitgestellt; damit ist die Challenge wichtiger als gemeinsamer Benchmark als als einzelne neue Modellierungsarchitektur. citeturn0search5turn17search9turn0search8

Für eine reproduzierbare Workflow-Studie ist besonders relevant, dass die Challenge feste Datensätze und Hidden-Evaluation-Splits erzwingt und dadurch die in freien Ontologie-Generierungsstudien häufige Vermischung von Promptentwicklung und Evaluation reduziert. Die Übersicht berichtet Teilnehmer-Rankings und Taskresultate; nicht alle per-Team/per-Subtask-Zahlen waren in den hier verifizierten offiziellen Metadaten eindeutig verfügbar und werden deshalb nicht nachträglich aus sekundären Darstellungen rekonstruiert. citeturn17search9turn17search18

**Giglou, H. B.; D’Souza, J.; Mihindukulasooriya, N.; et al. (2025): “LLMs4OL 2025 Overview: The 2nd Large Language Models for Ontology Learning Challenge.” *Open Conference Proceedings* 6. DOI: 10.52825/ocp.v6i.2913.** Die zweite Challenge setzt die standardisierte Evaluation von LLM-basiertem Ontology Learning fort und erweitert die Shared-Task-Infrastruktur. Der offizielle Challenge-Code und Datensatzbestand ist öffentlich und unter MIT-Lizenz verfügbar. citeturn22search1turn22search3 fileciteturn15file0L1-L10

Für den vorliegenden Bericht ist die Challenge vor allem als **Benchmark-Schicht** relevant: Sie standardisiert Teilaufgaben, ersetzt jedoch nicht die End-to-end-Bewertung eines vollständigen Ontology-Engineering-Workflows. Promptparameter, Seed-Strategien und einzelne Systemarchitekturen variieren zwischen den Challenge-Teilnehmenden; deshalb sollten Challenge-Scores nicht ohne Kontrolle dieser Variablen als reine Modellrankings interpretiert werden. citeturn22search1turn22search3

**Plu, J.; Moreno Escobar, O.; Trouillez, E.; Gapin, A.; Troncy, R. (HGAIS @ ISWC 2024): “A Comprehensive Benchmark for Evaluating LLM-Generated Ontologies.” CEUR-WS Vol. 3953. DOI: keiner vergeben.** Diese peer-reviewte Special-Session-Arbeit richtet den Fokus unmittelbar auf die Bewertung **vollständig LLM-generierter Ontologien**. Das Benchmarkdesign kombiniert quantitative Vergleiche zu menschlichen Referenzontologien mit qualitativer Nutzer-/Expertenbewertung über mehrere Domänen und untersucht Claude 3.5 Sonnet, GPT-4o und GPT-4o-mini. citeturn24view4turn23search13

Ein öffentliches Repository enthält Dokumente und getrennte Bereiche für qualitative und quantitative Evaluation. fileciteturn10file0L1-L12 fileciteturn11file0L1-L12 Die Publikation ist vor allem wegen ihres Benchmarkgedankens relevant; eine vollständige, kompakte Ergebnismatrix aus Datensatzname × Modell × Metrik ist in den von mir verifizierten offiziellen Metadaten nicht ausgewiesen. Entsprechend werden diese Detailwerte hier als **unspezifiziert beziehungsweise aus den konsultierten Primärartefakten nicht sicher extrahiert** behandelt, statt sekundäre Angaben einzusetzen.

## Vergleichende Synthese

Die folgende Tabelle konzentriert sich auf die empirischen Kernarbeiten. „Goldstandard“ bedeutet dabei nicht zwingend dieselbe Art von Ground Truth: Bei LLMs4OL ist es eine explizite Ontologiestruktur, bei ESWC Requirements-to-OWL häufig CQ-Erfüllbarkeit und studentische beziehungsweise kuratierte Referenzontologien, bei OntoGenix die unabhängig menschlich modellierte Ontologie.

| Paper | Jahr | Evaluierte Task(s) | Goldstandard / Referenz | Metriken | Zentrale quantitative Ergebnisse | DOI |
|---|---:|---|---|---|---|---|
| **LLMs4OL: Large Language Models for Ontology Learning** citeturn20view0 | 2023 | Term Typing; Taxonomy Discovery; Non-taxonomic Relation Extraction | WordNet, GeoNames, UMLS/NCI/MEDCIN/SNOMEDCT_US, schema.org | MAP@1; F1 | WordNet GPT-3.5 91,7 MAP@1; Taxonomy UMLS GPT-4 78,1 F1; Relation Extraction Flan-T5-XL 49,5 zero-shot / 53,1 fine-tuned | **10.1007/978-3-031-47240-4_22** |
| **Navigating Ontology Development with LLMs** citeturn19view1 | 2024 | Requirements/CQ → OWL; Property-, Reification-, Restriction-Modellierung | 3 Ontology Stories; 60 studentische OWL-Versionen | CQ Coverage, strict/minor-fix; manuelle Konstruktprüfung | Music CQbyCQ bis 1,00/0,94/1,00/1,00 je Konstrukt; Theatre Restrictions CQbyCQ 0,33 vs CoT/GoT 1,00 | **10.1007/978-3-031-60626-7_8** |
| **NeOn-GPT** citeturn3view3turn4view1 | 2024/25 | Requirements → CQs → Konzeptualisierung → OWL/Turtle; Pitfall-Reparatur | Stanford Wine Ontology | Strukturcounts; HermiT; OOPS!; qualitative Analyse | Gold/LLM: 911/387 Axiome, 77/39 Klassen, 161/25 Individuals | **10.1007/978-3-031-78952-6_4** |
| **OntoChat** citeturn8view1 | 2024/25 | User Stories; CQ extraction/clustering; ontology testing | Music Meta/Polifonia-CQs; positive/negative Testfälle | Human ratings; Confusion Matrix; daraus P/R/F1 | TP/TN/FP/FN 25/24/3/4 → Accuracy 87,5 %, F1 87,7 % | **10.1007/978-3-031-78952-6_10** |
| **DRAGON-AI** citeturn25search4 | 2024 | De-novo-Termkonstruktion; Relations- und Definitionsgenerierung mit RAG | 10 bestehende Ontologien + Expertenurteile | Relationspräzision; manuelle Definitionsevaluation | Hohe Relationspräzision, aber unter logikbasierter Methode; Definitionen akzeptabel, unter menschlichen Definitionen; exakte Werte hier nicht sicher extrahiert | **10.1186/s13326-024-00320-3** |
| **LLMs4OL 2024 Challenge Overview** citeturn0search5 | 2024 | Term Typing; Taxonomy; Relation Extraction | Challenge-Gold/Splits | Task-spezifische Challenge-Metriken | Team-/Track-Rankings im Overview; Detailwerte hier nicht sicher extrahiert | **10.52825/ocp.v4i.2473** |
| **Comprehensive Benchmark for Evaluating LLM-Generated Ontologies** citeturn24view4 | 2024 | komplette LLM-Ontologien; quant. + qual. Vergleich | menschliche Referenzontologien, mehrere Domänen | quantitative Ontologievergleiche + Human Evaluation | Claude 3.5 Sonnet, GPT-4o, GPT-4o-mini; vollständige Ergebnismatrix in konsultierten Metadaten nicht spezifiziert | **kein DOI** |
| **OntoGenix** citeturn23search0 | 2025 | CSV → OWL + RML; Qualität; Pitfalls; Aufwand | 6 menschlich entwickelte Vergleichsontologien | 19 OQuaRE-Metriken; OOPS!; Zeit; Expertenrating | OOPS! 59 vs 38; Zeiteinsparung 8,2–58,3 %; bei 10–17/19 OQuaRE-Metriken gleiche Scorestufe je Datensatz | **10.1016/j.ipm.2024.104042** |
| **Ontology Generation Using Large Language Models** citeturn24view3 | 2025 | CQ/User Story → OWL; incremental/independent generation | 10 Ontologien, 100 CQs, 29 Stories; studentische Baselines | CQ Coverage; OOPS!; superfluous elements; Expert Adequacy | GPT-4 Memoryless 0,91 strict; Ontogenia 0,84; bei komplexen CQs 0 vs 0,66; o1+Ontogenia Adequacy bis 1,00 | **10.1007/978-3-031-94575-5_18** |
| **LLMs4OL 2025 Challenge Overview** citeturn22search1 | 2025 | standardisierte OL-Shared Tasks | Challenge-Gold/Splits | task-spezifisch | Shared-task-Ergebnisse; Detailmatrix hier nicht sicher extrahiert | **10.52825/ocp.v6i.2913** |
| **Ontology Population Using LLMs: Which Factors Matter?** citeturn24view2 | 2026 | Ontology Population; Einfluss von Prompt, Kontext, Temperatur, Labelsemantik | 3 lightweight ontologies | populationsbezogene Qualitätsmetriken; Faktoranalysen | Few-shot verbessert mehrere Modelle; höhere Temperatur verschlechtert typischerweise; konkrete Gesamttabelle im Supplement | **10.1007/978-3-032-25156-5_1** |

Aus dieser Gegenüberstellung ergeben sich vier robuste Querschnittsbefunde.

**Erstens: Lokale Genauigkeit und globale Ontologiequalität sind verschiedene Variablen.** LLMs4OL kann sehr hohe Scores für einzelne lexikalische Aufgaben liefern, während komplette OWL-Generierung weiterhin Fehler bei Domains, Ranges, Restriktionen, Äquivalenzen und hierarchischer Struktur aufweist. Das ist kein Widerspruch: Die eine Evaluation misst Klassifikation beziehungsweise Relationserkennung, die andere kohärente Modellierung eines zusammenhängenden formalen Artefakts. citeturn20view0turn24view3

**Zweitens: CQ Coverage ist notwendig, aber als alleinige Metrik nicht ausreichend.** Die ESWC-2025-Arbeit demonstriert sehr hohe CQ-Abdeckung und gleichzeitig relevante OOPS!-Pitfalls sowie überflüssige Elemente. OntoGenix zeigt umgekehrt, dass reichhaltige Annotationen und hohe Datenabdeckung mit mehr Pitfalls koexistieren können. Eine Evaluation, die nur „Kann ich eine SPARQL-Abfrage formulieren?“ oder nur „Wie ähnlich ist die Ontologie zum Gold?“ fragt, übersieht jeweils einen Teil der Qualität. citeturn24view3 fileciteturn2file0L1-L2

**Drittens: Ein einziger Goldgraph kann legitime Designalternativen bestrafen.** OntoGenix zeigt ausdrücklich unterschiedliche Modellierungsstile — etwa Individuals versus Klassen beziehungsweise Taxonomien. NeOn-GPT erzeugt ebenfalls eine wesentlich kleinere, anders strukturierte Ontologie als die Stanford-Wine-Referenz. Für Bottom-up-Modelle sollte deshalb zwischen **semantisch falsch**, **semantisch unvollständig** und **anders, aber vertretbar modelliert** unterschieden werden. citeturn3view3 fileciteturn2file0L1-L2

**Viertens: Human-in-the-loop bleibt empirisch gerechtfertigt.** OntoGenix spart Zeit, obwohl menschliche Nachbearbeitung weiterhin erforderlich ist; OntoChat baut den menschlichen Dialog ausdrücklich in den Workflow ein; DRAGON-AI zeigt, dass domänenkundige Expert:innen subtilere Definitionsfehler besser erkennen; und die ESWC-Generierungsarbeiten verwenden Ontology Engineers für die finale CQ-/Adequacy-Beurteilung. Das aktuelle Evidenzbild spricht daher eher für **LLM als Modellierungsbeschleuniger plus Validatoren und Expert:innen** als für unbeaufsichtigte Ontologieerzeugung. citeturn25search4turn8view0turn24view3

Auch bei der Reproduzierbarkeit gibt es einen zeitlichen Fortschritt. LLMs4OL stellt Datensätze und Promptartefakte bereit; OntoGenix veröffentlicht sogar menschliche und LLM-generierte Ontologien sowie OQuaRE-/OOPS!-Ausgaben; ESWC 2026 stellt Daten, Prompttemplates, Run-Konfigurationen und Ergebnisse gemeinsam bereit. Dennoch bleiben gerade bei proprietären API-Modellen **exakte Modellrevision, Server-seitige Nondeterminismen und fehlende Seeds** relevante Hindernisse. citeturn17search0 fileciteturn2file0L1-L2 fileciteturn5file0L1-L2

## Publikationsverlauf

Die zeitliche Entwicklung zeigt, wie sich der Schwerpunkt von elementaren Ontology-Learning-Aufgaben über LLM-assistierte Ontologieentwicklung zu systematischen Generation- und Faktorstudien verschiebt. Konferenz- und formales Onlinejahr der ESWC-2024-Satellitenarbeiten sind getrennt markiert. citeturn16view0turn25search10turn25search6

```mermaid
timeline
    title Peer-reviewte Entwicklung LLM-gestützten Ontology Engineerings
    2023 : LLMs4OL — ISWC
         : OLaLa — K-CAP, Ontology Matching, außerhalb des Generierungskerns
    2024 : Navigating Ontology Development — ESWC
         : LLMs4OL 2024 — erste Challenge
         : DRAGON-AI — RAG + Text + Ontologien
         : HGAIS/ISWC Benchmark für LLM-generierte Ontologien
    2025 : NeOn-GPT — ESWC-2024-Satellite-Band
         : OntoChat — ESWC-2024-Satellite-Band
         : OntoGenix — Information Processing & Management
         : Ontology Generation Using LLMs — ESWC
         : LLMs4OL 2025 — zweite Challenge
         : JWS: Accelerating KG and Ontology Engineering with LLMs
    2026 : Ontology Population Using LLMs — ESWC
         : Semantic Web Review zu LLMs for Ontology Engineering
```

Inhaltlich lassen sich drei Entwicklungslinien erkennen:

| Linie | Typischer Input | Typischer Output | Stärkste vorhandene Evaluation | Zentrale Lücke |
|---|---|---|---|---|
| **Ontology Learning primitives** | Terme, Typen, bekannte Ontologiestrukturen | Typen, taxonomische/non-taxonomische Kanten | Goldstandard + MAP/F1 | keine Gesamtontologie |
| **Requirements-to-OWL** | User Stories, CQs, Domänenbeschreibung | komplette OWL-Ontologie | CQ Coverage + OOPS! + Experten | kleine Domänen, Designalternativen schwer zu gold-standardisieren |
| **Bottom-up data/text-to-ontology** | CSV, Retrievaltexte, vorhandene Ontologien | Konzepte, Axiome, Ontologien | Human-Gold, OQuaRE/OOPS!, manuelle Bewertung | bislang keine durchgängige Raw-Corpus→OWL-Benchmarkkette |

Diese letzte Lücke ist für ein Forschungsvorhaben zur Bottom-up-Modellierung besonders relevant. Statt ein einziges globales „Ontology Similarity“-Maß zu optimieren, sollte ein Experiment jede Transformationsebene separat instrumentieren und danach zusätzlich die Qualität des Gesamtartefakts prüfen.

## Wiederholbares Evaluationsprotokoll für zwei Workflow-Versionen

Im Folgenden ist ein bewusst **kleines, aber publikationsfähiges A/B-Protokoll** für zwei Versionen desselben Modellierungsworkflows formuliert. Es übernimmt die klaren Goldstandard-Metriken von LLMs4OL, die CQ-Perspektive der ESWC-Arbeiten, OOPS!/Reasoner-Prüfung aus NeOn-GPT/OntoGenix und die Aufwandsperspektive von OntoGenix, ohne deren unterschiedliche Evaluationsobjekte miteinander zu vermengen. Die folgenden Festlegungen sind ein methodischer Vorschlag, keine Behauptung, dass ein einzelnes bestehendes Paper sie bereits vollständig umsetzt.

**Grundprinzip.** Workflow A und Workflow B erhalten *exakt denselben eingefrorenen Corpus*. Zur Isolation der Workflowänderung müssen auch LLM-Modellrevision, Systemprompt-Basis, Dokumentreihenfolge, Chunking, Retrievalbestand, Max-Token-Limit und — soweit kontrollierbar — Samplingparameter identisch sein. Nur der experimentell interessierende Workflowbestandteil darf variieren. Läufe sollten randomisiert beziehungsweise alternierend durchgeführt werden, damit zeitliche API-Änderungen A und B nicht systematisch unterschiedlich treffen.

**Erforderliche Datenartefakte.** Der minimale Testbestand sollte aus einem versionierten Textkorpus \(D\), einer von Expert:innen kuratierten Goldontologie \(G\), einer CQ-Suite \(Q\) und einem Evidence-Alignment \(E\) bestehen. \(E\) verknüpft Goldkonzepte, Relationen und wichtige Axiome mit den Textstellen, aus denen sie tatsächlich ableitbar sind. Ohne diesen letzten Bestandteil lässt sich nicht sauber unterscheiden, ob ein vermeintlich „fehlendes“ Konzept im Corpus überhaupt evidenzbasiert lernbar war.

Für ein kleines, aber ausreichend reichhaltiges Experiment empfehle ich ungefähr **50–100 Dokumente beziehungsweise 100.000–500.000 Tokens**, mindestens **100 Goldkonzepte beziehungsweise relevante Terme**, **100 taxonomische Kanten**, **50 nicht-taxonomische Relationsinstanzen/-typen**, etwa **30 prüfbare logische Axiome** und **40–100 Competency Questions**. Diese Zahlen sind keine universellen Power-Grenzen; sie sind ein praktikabler Ausgangspunkt, der genügend unabhängige Evaluationsobjekte für gepaarte Vergleiche liefert. Die endgültige Power sollte anhand eines Piloten berechnet werden.

**Preprocessing.** Vor dem Experiment wird der Corpus eingefroren und gehasht. Unicode sollte normalisiert, Boilerplate entfernt, exakte Duplikate dedupliziert und Satz-/Dokumentoffsets unverändert nachvollziehbar gespeichert werden. Bei Near-Deduplication muss Schwelle und Algorithmus im Protokoll stehen. Chunking sollte für A und B identisch sein, beispielsweise 1.500–2.000 Tokens mit 10–15 % Überlappung. Es sollte **keine LLM-basierte Zusammenfassung vor der A/B-Verzweigung** stattfinden, weil bereits dieser Schritt unterschiedliche Information selektieren könnte.

Der Testgoldstandard, die Goldontologie und die erwarteten CQ-Antworten dürfen weder im Prompt noch im Retrievalindex erscheinen. Promptentwicklung sollte ausschließlich auf einem separaten Development-Split erfolgen.

**Evaluationsschichten.** Statt eines einzelnen Scores sollte die Auswertung folgendermaßen erfolgen:

| Schicht | Primäre Metriken | Warum sie benötigt wird |
|---|---|---|
| **Parsing / formale Validität** | Parse-Success-Rate; % reasoner-konsistent; OWL-Profilverletzungen | trennt syntaktische von semantischen Fehlern |
| **Term Extraction** | Precision, Recall, F1 auf normalisierten Terms/Spans | misst Bottom-up-Evidenzaufnahme |
| **Concept Typing** | Macro-F1, ggf. Micro-F1 | direkt vergleichbar mit LLMs4OL-artiger Klassifikation |
| **Taxonomy Induction** | Precision/Recall/F1 auf direkten `subClassOf`-Kanten; zusätzlich Ancestor-F1 | vermeidet, dass transitive Duplikate den Score verzerren |
| **Nicht-taxonomische Relationen** | Triple-/Relation-P/R/F1 | misst semantische Verknüpfungen jenseits der Taxonomie |
| **Axiom Generation** | P/R/F1 je Axiomtyp; Zahl widersprüchlicher Axiome | trennt `domain/range`, disjointness, equivalence, restrictions usw. |
| **CQ Coverage** | strict pass rate; minor-fix pass rate; executable-query rate | misst Anforderungsabdeckung analog den ESWC-Studien |
| **Ontology Pitfalls** | OOPS! critical/important/minor pro 100 Axiome | ermöglicht Vergleich unterschiedlich großer Outputs |
| **Strukturelle Qualität** | Klassen/Properties/Axiome; Tiefe; Branching; Zyklen; unverbundene Komponenten | deckt Über-/Untermodellierung auf |
| **Expert:innenrating** | Correctness, relevance, coherence, reuse potential, repair effort, jeweils ordinal | erfasst legitime Designalternativen |
| **Effizienz** | Wall-clock, Input-/Output-Tokens, Kosten, GPU-Zeit, Peak-VRAM/RAM | verhindert „Qualitätsverbesserung um jeden Preis“ |

Für **Term Matching** sollte eine strenge primäre und eine semantisch tolerant bewertete sekundäre Variante verwendet werden. Die primäre Variante normalisiert etwa Groß-/Kleinschreibung, Unicode und kontrollierte Morphologie, erlaubt aber keine freie LLM-Entscheidung über Synonymie. Ein semantischer Matcher kann sekundär berichten, dass `automobile` und `car` äquivalent sind; er darf nicht stillschweigend den Hauptscore verändern.

Bei der **Taxonomieevaluation** sollte der Goldgraph vor dem direkten Edge-F1 transitiv reduziert werden. Sonst kann ein System, das alle transitiv ableitbaren `subClassOf`-Kanten explizit ausschreibt, künstlich besser oder schlechter erscheinen. Zusätzlich sollte ein Ancestor-Score berichten, ob die richtige hierarchische Einordnung auch dann erreicht wird, wenn die unmittelbare Elternklasse abweicht.

Für **Axiom Generation** sollte nicht nur ein Gesamt-F1 angegeben werden. `subClassOf`, `disjointWith`, `equivalentClass`, `domain`, `range`, inverse Properties und Cardinality-/Restriction-Axiome haben sehr unterschiedliche Schwierigkeitsgrade und Fehlerrisiken. Die ESWC-2025-Ergebnisse zeigen gerade, dass hohe CQ-Abdeckung einzelne problematische OWL-Konstrukte nicht zuverlässig sichtbar macht. citeturn24view3

Für **CQ Coverage** sollte das strengere Saeedizade/Lippolis-Prinzip übernommen werden: Ein CQ gilt primär nur dann als erfüllt, wenn eine semantisch korrekte SPARQL-Abfrage auf Basis der erzeugten Ontologie formulierbar beziehungsweise ausführbar ist. Ein separater sekundärer Score darf kleinere Benennungs- oder Modellierungsfehler ignorieren. Die beiden Zahlen dürfen nicht zu einem einzigen Score vermischt werden. citeturn18view1turn24view3

OOPS!-Counts sollten **normalisiert** werden, beispielsweise als Pitfalls pro 100 logische Axiome oder pro 100 Entitäten. Die Rohzahl bleibt zusätzlich erhalten. Das ist notwendig, weil eine größere Ontologie bei gleicher Fehlerdichte naturgemäß mehr Pitfalls erzeugen kann; die OntoGenix-Ergebnisse zeigen, wie leicht absolute Pitfallzahlen sonst mit Modellierungsreichhaltigkeit konfundiert werden können. fileciteturn2file0L1-L2

**Human Evaluation.** Aus beiden Systemen werden Assertions beziehungsweise Modellierungsentscheidungen in identischer, randomisierter Reihenfolge und ohne Systemlabel vorgelegt. Mindestens zwei Ontology Engineers sollten unabhängig bewerten. Empfohlen sind fünfstufige Skalen für fachliche Korrektheit, ontologische Angemessenheit, Verständlichkeit/Wartbarkeit sowie erwarteten Reparaturaufwand. Zusätzlich sollte ein binäres Urteil „akzeptabel ohne Änderung / Änderung erforderlich“ erhoben werden.

Für die Inter-Rater-Reliabilität eignen sich bei ordinalen Ratings **gewichtetes Cohen-\(\kappa\)** für zwei Rater oder **Krippendorff-\(\alpha\)** bei mehr Ratern beziehungsweise Missing Values. Die individuelle Raterstreuung sollte nicht durch bloßes Mitteln unsichtbar gemacht werden.

Für eine kleine Studie sind **100 doppelt bewertete Assertions** ein sinnvoller explorativer Mindestumfang. Will man eine binäre Korrektheitsrate bei ungünstigster Varianz mit einer sehr engen Konfidenzspanne bestimmen, steigt der notwendige Umfang deutlich; daher sollte die finale Stichprobengröße über eine vorab festgelegte Präzisions- oder Poweranalyse bestimmt werden und nicht erst nach Sichtung der Ergebnisse.

**Stochastische Wiederholungen.** Wenn Temperatur nicht exakt deterministisch ist oder ein proprietäres API-Modell verwendet wird, sollte jede Workflowversion mindestens **5, vorzugsweise 10 unabhängige Läufe** erhalten. Wichtig ist: Diese zehn Runs sind nicht zehn unabhängige Ontologien im statistischen Sinn, wenn alle dasselbe Korpus und dieselben CQs verwenden. Die experimentelle Einheit muss klar benannt werden — typischerweise Dokument, Goldrelation, CQ oder Axiom — und die Run-Wiederholungen müssen als verschachtelte Stochastik behandelt werden.

**Statistische Tests.** Für binäre, gepaarte CQ-Ergebnisse („A korrekt/B falsch“ versus „A falsch/B korrekt“) ist der **exakte McNemar-Test** passend. Für gepaarte kontinuierliche oder bounded Scores pro Dokument/CQ ist ein **paired permutation test** sehr robust; alternativ kann bei entsprechenden Voraussetzungen der Wilcoxon Signed-Rank Test eingesetzt werden. Neben \(p\)-Werten müssen immer die absolute Differenz und ein **95-%-Konfidenzintervall** berichtet werden.

Bei vielen CQs oder Entitäten sollte das Konfidenzintervall über **clustered bootstrap** auf der natürlichen experimentellen Einheit erzeugt werden. Bei mehreren stochastic runs sollten Run und Evaluationseinheit nicht als unabhängige Beobachtungen zusammengeworfen werden; sinnvoll sind hier hierarchisches Bootstrapping oder Mixed-Effects-Modelle.

OOPS!-Counts können bei genügend Einheiten als **Rate Ratios** modelliert werden, etwa über Poisson- oder bei Overdispersion Negative-Binomial-Modelle mit Ontologiegröße als Exposure. Bei kleinen Stichproben ist ein gepaarter Permutationstest auf normalisierten Pitfallraten transparenter.

Wenn beispielsweise zehn primäre Metriken inferenzstatistisch getestet werden, sollte eine Korrektur für multiples Testen wie **Holm** vorab festgelegt werden. Besser noch: ein kleiner Satz primärer Endpunkte wird präregistriert, beispielsweise

\[
\text{Primary} =
\{\text{Taxonomy-F1},\ \text{Relation-F1},\ \text{strict CQ coverage},\ \text{critical OOPS rate}\}
\]

und alle übrigen Maße werden ausdrücklich als sekundär/explorativ deklariert.

**Effektgrößen** sind mindestens so wichtig wie Signifikanz. Für CQ Coverage sollte die Differenz in Prozentpunkten plus gepaarte Odds Ratio berichtet werden; für kontinuierliche gepaarte Metriken die mittlere/mediane Differenz und beispielsweise rank-biserial correlation; für ordinale Expertenratings eine Verteilungsdarstellung plus geeignete ordinale Effektgröße.

**Sample-Size-Guidance.** Für eine erste reproduzierbare Studie würde ich mindestens **50 CQs** als explorativ und **100 CQs** als deutlich belastbarer ansehen. Für Taxonomie- und Relationsvergleiche sollten jeweils mindestens ungefähr **100 evaluierbare Goldentscheidungen** vorhanden sein, damit ein einzelner Fehler nicht mehrere Prozentpunkte bewegt. Die eigentliche Power für McNemar wird nicht primär durch \(N\), sondern durch die Zahl der **discordant pairs** bestimmt; deshalb sollte ein Pilot mit etwa 20–30 % der späteren Einheiten genutzt werden, um diese Rate zu schätzen und anschließend die finale Stichprobe zu planen.

Ein sinnvoller Zielpunkt wäre beispielsweise, einen **10–15-Prozentpunkte-Unterschied in strict CQ coverage** als praktisch relevant vorab festzulegen. Das schützt vor dem häufigen Fehler, ein statistisch messbares Plus von ein oder zwei Prozentpunkten bei großem \(N\) als Engineering-Durchbruch zu interpretieren.

**Compute- und Runtime-Reporting.** Jeder Lauf sollte automatisch ein maschinenlesbares Manifest erzeugen mit:

- exakter Modell-ID und Provider, nicht nur „GPT-4“ oder „Llama“;
- API-/Checkpoint-Datum beziehungsweise Revision;
- `temperature`, `top_p`, `max_tokens`, Seed, Stop-Sequences und Retry-Policy;
- vollständigem Systemprompt und Hash jedes Prompttemplates;
- Hash des Korpus und des Retrievalindex;
- Input-/Output-/Cached Tokens;
- Zahl der LLM-Calls und Retries;
- Wall-clock-Zeit pro Pipelinephase;
- API-Kosten beziehungsweise GPU-Stunden;
- CPU, RAM, GPU-Modell und Peak-VRAM bei lokaler Inferenz;
- Git-Commit des Workflows und Container-/Dependency-Lockfile.

Gerade bei LLMs ist diese Schicht kein optionaler Appendix. Die ESWC-2026-Faktorstudie zeigt explizit, dass Prompting und Temperatur Resultate verändern; ohne deren Protokollierung ist ein Workflowvergleich wissenschaftlich schwer interpretierbar. citeturn24view2

## Berichtsvorlage, Reproduzierbarkeit und Schlussfolgerungen

Für eine spätere Publikation oder interne Modellierungsentscheidung würde ich die Ergebnisse nicht in einem einzigen „Ontology Quality Score“ verdichten. Eine kompakte, wiederholbare Haupttabelle kann stattdessen so aussehen:

| Metrik | Einheit | Workflow A | Workflow B | Δ B−A | 95-%-KI für Δ | Effektgröße | \(p_\text{Holm}\) | Vorab-Kriterium |
|---|---|---:|---:|---:|---|---|---:|---|
| Term F1 | Term | … | … | … | […] | … | … | ≥ +0,05 |
| Direct Taxonomy F1 | Edge | … | … | … | […] | … | … | ≥ +0,05 |
| Ancestor F1 | Concept | … | … | … | […] | … | … | sekundär |
| Non-tax Relation F1 | Triple | … | … | … | […] | … | … | ≥ +0,05 |
| Axiom Precision | Axiom | … | … | … | […] | … | … | kein Rückgang >0,02 |
| Strict CQ Coverage | CQ | … | … | … pp | […] | OR=… | … | ≥ +10 pp |
| Minor-fix CQ Coverage | CQ | … | … | … pp | […] | OR=… | … | sekundär |
| Critical OOPS!/100 Axiome | Ontologie/Run | … | … | … | […] | Rate Ratio | … | ≤ A |
| Expert Acceptability | Assertion | … | … | … pp | […] | OR=… | … | ≥ +10 pp |
| Repair Time | Aufgabe | … min | … min | … % | […] | … | … | ≤ −15 % |
| Runtime | Run | … | … | … % | […] | … | explorativ | berichten |
| Kosten | Run | €… | €… | … % | […] | — | — | berichten |

Dazu sollte eine Konfigurationstabelle gehören:

| Reproduzierbarkeitsfeld | Berichteter Wert |
|---|---|
| Corpus-Version / SHA-256 | … |
| Gold-Ontologie-Version / Commit | … |
| CQ-Suite-Version | … |
| Workflow-A-Commit | … |
| Workflow-B-Commit | … |
| LLM Provider / Model ID | … |
| Modellrevision / Zugriffstag | … |
| Temperature / top_p / max tokens | … |
| Seeds | … |
| Prompt-Template-Commit | … |
| Retrievalmodell / Indexhash | … |
| Runs je Workflow | … |
| Software-/Container-Version | … |
| Hardware | … |
| Gesamt-Inputtokens | … |
| Gesamt-Outputtokens | … |
| Kosten A / B | … |
| Wall-clock A / B | … |
| OOPS!-Version | … |
| Reasoner + Version | … |
| Statistisches Analyse-Skript / Commit | … |

Für qualitative Befunde ist zusätzlich eine **Fehlertaxonomie mit konkreten Beispielen** empfehlenswert. Die Literatur deutet auf mindestens fünf wiederkehrende Kategorien: falsche Hierarchie, falsche beziehungsweise unnötige Äquivalenz, Domain-/Range-Fehler, ungeeignete Wahl zwischen Klasse und Individual beziehungsweise Object/Data Property sowie überflüssige oder redundante Modellierung. Diese Fehler treten in unterschiedlichen Formen bei NeOn-GPT, OntoGenix und der ESWC-2025-Generation auf. citeturn3view3turn24view3 fileciteturn2file0L1-L2

Aus Forschungsdesign-Sicht wäre eine besonders starke Studie deshalb **nicht** „Workflow B hat 7 % mehr Klassen als Workflow A“, sondern beispielsweise:

> Auf demselben eingefrorenen Fachkorpus verbessert B gegenüber A die direkte Taxonomie-F1 und strict CQ coverage, ohne Critical-OOPS-Rate oder Experten-Reparaturzeit zu verschlechtern; der Effekt reproduziert sich über zehn Läufe, bleibt unter gepaartem Bootstrap beziehungsweise McNemar signifikant und kostet X zusätzliche Tokens beziehungsweise Y Minuten.

Das wäre wesentlich aussagekräftiger als die in der Literatur noch häufige Bewertung über einzelne Strukturcounts oder ein einzelnes Expert:innenurteil.

Die stärkste gegenwärtige Evidenz spricht letztlich für ein **hybrides Architekturprinzip**. LLMs sind gut darin, Kandidaten, Annotationen, Requirements und erste konzeptuelle Strukturen zu produzieren; ihre Leistung steigt mit geeigneten Prompts, Few-shot-Beispielen, Retrieval und methodischer Zerlegung. Gleichzeitig zeigen alle stärker formal evaluierten End-to-end-Arbeiten verbleibende Probleme bei Ontologiehierarchien, Restriktionen, Äquivalenzen, Domains/Ranges oder anderen Modellierungsentscheidungen. citeturn20view0turn24view2turn25search4

Für Bottom-up-Modellierung aus Textkorpora ist daher die erfolgversprechendste Forschungsfrage nicht mehr schlicht **„Kann ein LLM eine Ontologie generieren?“**, sondern:

**Welche Pipelinezerlegung verbessert welche ontologische Ebene, unter welcher Corpus-Evidenz, mit welchem Qualitäts-/Kosten-Trade-off und wie viel menschliche Korrektur bleibt anschließend erforderlich?**

Genau an dieser Stelle ergänzt das vorgeschlagene Protokoll den Stand der Forschung: LLMs4OL liefert die Goldstandardlogik für elementare Lernaufgaben; Saeedizade/Blomqvist und Lippolis et al. liefern die CQ-basierte funktionale Evaluation; NeOn-GPT liefert Validator-Feedbackschleifen; OntoGenix liefert OQuaRE/OOPS! sowie Aufwand und menschliche Referenzmodelle; OntoChat liefert eine Human-in-the-loop-Perspektive; und die ESWC-2026-Studie zeigt, warum Modell-, Prompt-, Temperatur- und Kontextfaktoren als experimentelle Variablen kontrolliert werden müssen. citeturn20view0turn24view3turn24view2 fileciteturn2file0L1-L2

Der wichtigste offene Benchmark wäre folglich ein öffentlich versionierter, mehrdomäniger **raw-text-to-ontology benchmark** mit Evidence-Spans, Goldterminologie, direkter Goldtaxonomie, nicht-taxonomischen Relationen, ausgewählten OWL-Axiomen, CQs mit ausführbaren Tests, OOPS!/Reasoner-Prüfung und doppelt verblindeter Expertenannotation. Ein solcher Benchmark würde erstmals erlauben, die derzeit getrennten Evidenzwelten — Information Extraction, Ontology Learning und Ontology Engineering — in einem kontrollierten Experiment zusammenzuführen.