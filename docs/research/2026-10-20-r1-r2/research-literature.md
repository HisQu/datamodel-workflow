# Wiederverwendbares prozedurales Lernen in Sprachmodell-Systemen: Forschungsstand bis 19. Oktober 2026

## Überblick und Gesamtbefund

**Leseschlüssel.** Im Folgenden bedeutet **[Messung, Pn]**, dass ein Ergebnis im bezeichneten Werk empirisch gemessen wurde; **[Interpretation, Pn]** bezeichnet die Darstellung oder Schlussfolgerung der Autor:innen bzw. eines Standards; **[Inferenz, Pn–Pm]** bezeichnet meine Synthese aus mehreren Quellen. Bei Preprints kennzeichne ich den Status ausdrücklich. Der Literaturstand ist auf den **19.10.2026** bezogen.

Die Literatur rechtfertigt derzeit **nicht** die pauschale Aussage, dass LLM-Agenten durch das Destillieren vergangener Interaktionen zuverlässig „ihren eigenen Prozess verbessern“. Sie zeigt vielmehr drei gleichzeitig wahre Befunde: Erstens können persistierte Skills, Workflows, Reflexionen oder optimierte Prompts erhebliche Verbesserungen auf denselben oder verwandten Aufgaben erzeugen; Beispiele reichen von Voyager und ExpeL über Prompt-Optimierer bis Agent Workflow Memory. **[Messung, P1–P12]** citeturn1search0turn1search1turn23view0turn23view1turn23view3 Zweitens zeigen neuere, gezielt auf **Skill-Transfer** ausgelegte Benchmarks, dass automatisch erzeugte Skills häufig schwach, instabil oder sogar schädlich sind und dass Roh-Trajektorien unter Verteilungsverschiebung teils besser funktionieren als daraus destillierte Prozeduren. **[Messung, P15–P18]** citeturn4search0turn6view0turn5view2turn5view3 Drittens hängt der Befund stark von Modell, Evaluator, Testverteilung und davon ab, ob das gelernte Artefakt vor dem Test tatsächlich eingefroren wurde. **[Inferenz, P15–P24]** citeturn6view2turn8search11turn10view0turn13search0turn14view2

Besonders aufschlussreich sind die **Null- und Gegenbefunde von 2026**. SkillsBench findet für kuratierte Skills im Mittel einen deutlichen Nutzen, aber mit erheblichen Unterschieden zwischen Modell-Agent-Konfigurationen; zugleich verschlechterten selbstgenerierte Skills den Durchschnitt gegenüber „keine Skills“ leicht, und auf zahlreichen Einzelaufgaben war selbst die kuratierte Skill-Bedingung negativ. **[Messung, P15]** citeturn4search0turn5view0 SkillLearnBench findet eine große Lücke zwischen menschlich verfassten und automatisch erzeugten Skills; keine Erzeugungsmethode dominiert über Aufgaben und Modellfamilien, und stärkere Modelle schreiben nicht zuverlässig bessere Skills. **[Messung, P16]** citeturn6view0turn6view2turn6view3 SkillEvolBench kommt unter eingefrorener Deployment-Evaluation zu einem noch skeptischeren Ergebnis: lokale Akquisitionsgewinne werden häufig nicht zu robust wiederverwendbaren Prozeduren, und das Wiederverwenden der ursprünglichen Trajektorie schlägt die destillierte Skill-Repräsentation häufig. **[Messung, P17]** citeturn5view2

Damit ist die wissenschaftlich sauberste Formulierung derzeit: **Das Ableiten wiederverwendbarer Prozeduren ist eine Form nichtparametrischer Adaptation bzw. Artefakt-Optimierung mit nachgewiesenen Erfolgen, aber nicht mit allgemein nachgewiesener monotoner Selbstverbesserung.** Ob eine Verbesserung vorliegt, muss für ein **eingefrorenes Artefakt auf unabhängigen Daten und möglichst unabhängiger Evaluation** gezeigt werden. **[Inferenz, P15–P25]** citeturn5view2turn5view3turn22view0

## Methodenfamilien und repräsentative Arbeiten

**Skill- und Codebibliotheken aus Exploration.** Voyager lässt einen Minecraft-Agenten autonom Aufgaben auswählen, Code-Skills erzeugen, sie anhand von Umgebungsfeedback reparieren und erfolgreiche Skills in einer Bibliothek ablegen. Das Paper berichtet unter anderem mehr entdeckte Items, größere erkundete Distanzen und schnellere Technologiebaum-Progression als Vergleichssysteme sowie Wiederverwendung von Skills in einer neuen Welt. **[Interpretation und Messung, P1]** citeturn1search0turn1search24 ProcMEM formalisiert 2026 die gleiche Grundidee stärker: Ein Skill hat Aktivierungs-, Ausführungs- und Terminierungsbedingungen; „semantic gradients“ schlagen Änderungen vor, während ein PPO-artiges Gate Kandidaten anhand von Erfahrungsdaten akzeptiert oder verwirft. **[Interpretation, P14]** citeturn22view1 ProcMEM berichtet Verbesserungen in In-Domain-, Cross-Task- und Cross-Agent-Szenarien und Ablationen zugunsten der Gradient-, Gate- und Maintenance-Komponenten. **[Messung, P14]** citeturn22view1

**Trajektorien → Einsichten bzw. textuelle Erfahrung.** ExpeL sammelt Erfahrungen auf Trainingsaufgaben, extrahiert daraus natürlichsprachliche Einsichten und erfolgreiche Beispiele und stellt diese später bei Testaufgaben bereit. **[Interpretation, P2]** citeturn1search1turn1search13 Reflexion erzeugt nach einem Fehlversuch verbale Reflexionen und speichert sie in episodischem Gedächtnis, statt Modellgewichte zu verändern. **[Interpretation, P3]** citeturn1search2turn1search6 Self-Refine ist verwandter, aber enger: dasselbe Sprachmodell generiert Feedback auf seinen eigenen Output und iteriert ihn; das ist eher eine **innerhalb eines Problems stattfindende Selbstkorrektur** als dauerhaftes organisationsweites Lernen. **[Interpretation, P4; Inferenz zur Einordnung]** citeturn1search3turn1search7

**Workflow-Induktion und strukturierte Agentenprogramme.** Agent Workflow Memory extrahiert wiederkehrende Routinen aus Trajektorien und selektiert passende Workflows für nachfolgende Web-Aufgaben; es funktioniert sowohl offline mit Trainingsbeispielen als auch online aus den während der Nutzung entstehenden Queries. **[Interpretation, P12]** citeturn23view3 Auf Mind2Web und WebArena meldet AWM relative Erfolgssteigerungen von 24,6 % bzw. 51,1 % gegenüber seinen Baselines und positive Cross-Task-, Cross-Website- und Cross-Domain-Ergebnisse. **[Messung, P12]** citeturn23view3 GPTSwarm repräsentiert eine strukturellere Variante: LLM-/Tool-Komponenten werden als optimierbarer Graph aus Knoten und Informationsfluss-Kanten modelliert; sowohl Prompts als auch Graphstruktur können Gegenstand der Optimierung werden. **[Interpretation, P13]** citeturn7search3turn7search14

**Prompt- und Programmsuche gegen eine Metrik.** Automatic Prompt Engineer erzeugt und bewertet Kandidateninstruktionen anhand von Aufgabendaten. **[Interpretation, P5]** citeturn2search0 ProTeGi erzeugt natürlichsprachliche Kritik als „textual gradient“, editiert einen Prompt semantisch in Gegenrichtung und verbindet dies mit Beam Search und Bandit-Selektion; auf den untersuchten NLP-Aufgaben und Jailbreak-Detection berichtet das Paper Verbesserungen bis zu 31 % gegenüber dem Ausgangsprompt. **[Interpretation und Messung, P6]** citeturn23view0 OPRO verwendet ein LLM selbst als Optimierer, indem frühere Lösungskandidaten und Scores in den Meta-Prompt zurückgeführt werden. **[Interpretation, P7]** citeturn2search2

**Evolutionäre und selbstreferentielle Prompt-Optimierung.** PromptBreeder mutiert eine Population von Task-Prompts anhand ihrer Fitness auf einem Trainingssatz; zusätzlich werden die Prompts, welche die Mutationen erzeugen, selbst evolviert. **[Interpretation, P8]** citeturn23view2 Das Paper berichtet bessere Ergebnisse als Chain-of-Thought- und Plan-and-Solve-Strategien auf seinen Arithmetik- und Commonsense-Benchmarks sowie die Evolution komplexer Instruktionen für Hate-Speech-Klassifikation. **[Messung, P8]** citeturn23view2 GEPA führt diesen Gedanken mit Reflexion über vollständige Agent-Trajektorien fort: Fehler werden sprachlich diagnostiziert, Prompts evolviert und komplementäre Kandidaten über eine Pareto-Struktur kombiniert; das 2026 auf ICLR erschienene Paper berichtet im eigenen Benchmark-Set im Mittel einen Vorteil gegenüber GRPO bei erheblich weniger Rollouts sowie Vorteile gegenüber MIPROv2. **[Interpretation und Messung, P11]** citeturn0search3turn0search31turn0search39

**Optimierung mehrstufiger LM-Programme.** MIPRO optimiert Instruktionen und Few-Shot-Demonstrationen mehrerer Module gemeinsam, nutzt programm- und datenabhängige Vorschläge, minibatch-basierte Zielfunktionsschätzungen und Meta-Optimierung; auf fünf von sieben untersuchten mehrstufigen Programmen mit Llama-3-8B übertraf es die Vergleichsoptimierer, maximal um 13 Prozentpunkte Genauigkeit. **[Interpretation und Messung, P9]** citeturn23view1 TextGrad generalisiert die Metapher textueller Gradienten auf Rechengraphen zusammengesetzter LM-Systeme und propagiert sprachliches Feedback rückwärts durch die Komponenten; es bleibt für diese Review als **Preprint** zu behandeln. **[Interpretation, P10]** citeturn3search2

Diese Familien unterscheiden sich weniger darin, **ob** sie „lernen“, als darin, **wo das gelernte Zustandsstück liegt**: in Gewichten, episodischen Texten, generalisierten Einsichten, expliziten Skills, einem Workflow-Graphen oder einem Prompt. **[Inferenz, P1–P14]** Für die Fragestellung dieser Review sind vor allem die nichtparametrischen Fälle relevant, weil dort die angeblich verbesserte Prozedur als explizites, auditierbares Artefakt vorliegt. **[Inferenz, P1–P14]**

## Evaluationsdesigns und methodische Evidenz

Die zentrale methodische Trennlinie ist, ob eine Arbeit lediglich zeigt, dass **während der Optimierung der beobachtete Score steigt**, oder ob sie zeigt, dass ein **vor dem Test eingefrorenes Artefakt** auf zuvor nicht für Auswahl oder Revision verwendeten Aufgaben besser abschneidet. Das zweite Design liefert wesentlich stärkere Evidenz für Wiederverwendbarkeit. **[Inferenz, P8–P18]** PromptBreeder illustriert die erste Gefahr besonders klar, weil Fitness ausdrücklich auf Trainingsbeispielen die Evolution antreibt; SkillEvolBench und SkillGenBench wurden später gerade so konstruiert, dass Akquisition und Deployment bzw. Skill-Erzeugung und verborgene Downstream-Aufgaben deutlicher getrennt werden. **[Interpretation, P8, P17, P18]** citeturn23view2turn5view2turn5view3

| Methode / Studie | Mechanismus | Evaluationsdesign und Split | Varianz im zentralen Ergebnis | Unabhängiger Scorer? | Wichtigste Einschränkung |
|---|---|---|---|---|---|
| **Voyager [P1]** | Code-Skill-Bibliothek aus Exploration, Fehlerfeedback und Selbstverifikation. **[Interpretation]** | Vergleich in Minecraft plus Skill-Transfer in neue Welt; kein klassisches i.i.d. Train/Val/Test-Lernprotokoll. **[Interpretation]** | Im Hauptbefund nicht als zentrale Unsicherheitsanalyse ausgewiesen. **[Inferenz]** | **Ja, weitgehend:** Zustands-/Umgebungsmetriken statt derselben LM als Richter. **[Inferenz]** | Spezifische simulierte Umgebung; Transfer ≠ beliebige neue Domäne. **[Inferenz]** citeturn1search0 |
| **ExpeL [P2]** | Erfolgs-/Fehltrajektorien → Einsichten und Retrieval. **[Interpretation]** | Erfahrungen aus Trainingsaufgaben, Anwendung auf Testaufgaben. **[Interpretation]** | Nicht durchgängig zentral berichtet. **[Inferenz]** | Überwiegend benchmark-/umgebungsbasierte Outcomes. **[Inferenz]** | Qualität der Einsichten hängt von gesammelten Erfahrungen und Extraktor ab. **[Inferenz]** citeturn1search1turn1search13 |
| **Reflexion [P3]** | Verbale Selbstreflexion im episodischen Speicher. **[Interpretation]** | Wiederholte Versuche mit Feedback; je Benchmark unterschiedliche automatische/humane Signale. **[Interpretation]** | Nicht einheitlich über alle Experimente. **[Inferenz]** | **Gemischt.** Manche Aufgaben besitzen Tests/Umgebungsfeedback, andere modellbasierte Signale. **[Inferenz]** | Die Reflexionsschleife und Evaluation können korreliert sein. **[Inferenz]** citeturn1search2 |
| **ProTeGi [P6]** | Minibatch-Fehler → textual gradient → Prompt-Edit + Beam Search. **[Interpretation]** | Datengestützte Prompt-Suche und anschließende Benchmark-Auswertung. **[Interpretation]** | Kein durchgehendes seed-basiertes Unsicherheitsprotokoll im publizierten Hauptbefund. **[Inferenz]** | **Ja, überwiegend:** annotierte Labels bzw. task-spezifische Metriken. **[Inferenz]** | Viele Optimierungsschritte auf Entwicklungsdaten ermöglichen Selektions-Overfitting. **[Inferenz]** citeturn23view0 |
| **PromptBreeder [P8]** | Evolution von Task- und Mutation-Prompts. **[Interpretation]** | Fitness explizit auf Trainingssatz; Evaluation auf Benchmarks. **[Interpretation]** | Stochastischer Optimierer; Unsicherheit ist nicht bei jeder Kernaussage das berichtete Objekt. **[Inferenz]** | **Ja** für die überwiegend labelbasierten Benchmarks. **[Inferenz]** | Optimierungsfitness und Zielverteilung können auseinanderlaufen. **[Inferenz]** citeturn23view2 |
| **MIPRO [P9]** | Gemeinsame Optimierung von Instruktionen und Demonstrationen in LM-Programmen. **[Interpretation]** | Proposal-/Minibatch-Optimierung; finale Bewertung auf mehreren Programmen. **[Interpretation]** | Experimentabhängig; keine einheitliche Varianzangabe für jede publizierte Verbesserung. **[Inferenz]** | **Überwiegend ja:** externe Downstream-Metrik. **[Inferenz]** | Optimierer kann an programmspezifische Entwicklungsdaten angepasst werden. **[Inferenz]** citeturn23view1 |
| **TextGrad [P10]** | Sprachliches Feedback als „Gradient“ in zusammengesetzten Rechengraphen. **[Interpretation]** | Mehrere Aufgaben mit task-spezifischen Scores; Preprint. **[Interpretation]** | Nicht als universell standardisiertes Seed-Protokoll. **[Inferenz]** | **Gemischt**, abhängig vom jeweiligen Loss/Feedbackkanal. **[Inferenz]** | Optimierungsfeedback selbst kann fehlerhaft oder modellabhängig sein. **[Inferenz]** citeturn3search2 |
| **GEPA [P11]** | Reflexion über Trajektorien + evolutionäre Prompt-Selektion. **[Interpretation]** | Vergleich mit GRPO/MIPROv2 auf mehreren Aufgaben; rollout-effiziente Optimierung. **[Messung]** | Aufgabenabhängig; nicht jeder Vergleich ist ein vollständiges Repeated-Run-Experiment. **[Inferenz]** | **Gemischt:** verifizierbare Aufgaben und bewertungsabhängige Aufgaben. **[Inferenz]** | Erfolgreiche Optimierung gegen den gewählten Reward beweist noch keinen OOD-Transfer. **[Inferenz]** citeturn0search3 |
| **AWM [P12]** | Induzierte wiederverwendbare Web-Workflows. **[Interpretation]** | Offline- und Online-Modus; zusätzlich Cross-Task-/Website-/Domain-Tests. **[Interpretation]** | Kein durchgehend zentrales Varianzmaß in der publizierten Zusammenfassung. **[Inferenz]** | **Ja, weitgehend:** Web-Task-Erfolg. **[Inferenz]** | Online-Induktion nutzt Informationen aus Deployment-Queries und ist daher nicht dasselbe wie komplett eingefrorenes Wissen. **[Inferenz]** citeturn23view3 |
| **ProcMEM [P14]** | Aktivierungs-/Ausführungs-/Terminierungs-Skills; semantische Gradienten + PPO-Gate. **[Interpretation]** | In-Domain-, Cross-Task-, Cross-Agent-Evaluation und Ablationen. **[Messung]** | Nicht als durchgängiges CI/Seed-Protokoll aller Hauptergebnisse ausgewiesen. **[Inferenz]** | **Ja, überwiegend:** Aufgabenscores/Umgebungsoutcomes. **[Inferenz]** | Preprint; Transferumfang bleibt benchmarkgebunden. **[Inferenz]** citeturn22view1 |
| **SkillsBench [P15]** | Vergleich: keine Skills, kuratierte Skills, selbstgenerierte Skills. **[Interpretation]** | Viele Aufgaben/Domänen und sieben Modell-Agent-Konfigurationen; deterministische Verifier. **[Interpretation]** | Modell-/Task-Streuung explizit sichtbar, aber nicht primär als Repeated-seed-CI aller Bedingungen. **[Inferenz]** | **Ja:** deterministische Verifier. **[Interpretation]** | Selbstgenerierte Skills können negative Transferwirkung haben. **[Messung]** citeturn4search0turn5view0 |
| **SkillLearnBench [P16]** | Mehrere Skill-Generatoren, gleicher Solver; Seed- und Held-out-Instanzen. **[Interpretation]** | Fixierter Solver; getrennte Generations- und Evaluationsinstanzen; zusätzliche Wiederholungsanalyse. **[Interpretation]** | **Ja:** drei Wiederholungen in der Robustheitsanalyse; Standardabweichungen bei generierten Methoden laut Paper ca. 13–17 %. **[Messung]** | **Ja** für primäre Task-Accuracy via Verifier; niedrigere Skill-Qualitätsstufen nutzen GPT-5-mini. **[Interpretation]** | Hauptbenchmark weitgehend Single-Trial; Wiederholungscheck nur Teil des Designs. **[Inferenz]** citeturn6view3 |
| **SkillEvolBench [P17]** | Skills aus episodischer Erfahrung evolvieren. **[Interpretation]** | Explizite Akquisitionsphase → **eingefrorenes** Deployment unter Context Shift, adversarialen Shortcuts und Komposition. **[Interpretation]** | Mehrere Modell-/Harness-Konfigurationen; Fokus stärker auf robustem Transfer als Seed-Varianz. **[Interpretation]** | **Ja, weitgehend:** Environment-/Task-Outcomes. **[Inferenz]** | Zeigt selbst substantiell negative/null Transferbefunde. **[Messung]** citeturn5view2 |
| **SkillGenBench [P18]** | Generator erzeugt standardisierte Skills aus Rohkorpora. **[Interpretation]** | Task-conditioned und task-agnostic/hidden-downstream; gepinnte Umgebungen, deterministische Checks. **[Interpretation]** | **Ja:** Bootstrap-Konfidenzintervalle werden berichtet. **[Interpretation]** | **Ja**, soweit deterministische Execution Checks die Zielmetrik bilden. **[Interpretation]** | Skill-Generationspipelines variieren stark; Fehlerquellen unterscheiden sich nach Setting. **[Messung]** citeturn5view3 |

**Was ist methodisch besonders stark?** Das überzeugendste Muster ist eine strikt getrennte Kette `Acquisition/Train → Model-/Prompt-/Skill-Auswahl auf Validation → Artefakt einfrieren → einmalige Held-out-Deployment-Evaluation`, kombiniert mit wiederholten Optimizer-Runs, Konfidenzintervallen, No-Skill-, Raw-Trajectory- und Human-Curated-Baselines sowie Cross-Task-, Cross-Environment- und Cross-Model-Tests. **[Inferenz, P15–P18, P25]** citeturn5view2turn5view3turn22view0

**Was ist methodisch schwächer?** Besonders problematisch ist, denselben Datensatz wiederholt zur Prompt-/Skill-Revision und anschließend als „Test“ zu verwenden; den besten von vielen stochastischen Optimierungsläufen ohne Selektionskorrektur zu berichten; nur Mittelwerte über heterogene Aufgaben zu zeigen; oder einen LLM-Judge aus derselben Modellfamilie zugleich als Feedbackquelle und finale Erfolgsmetrik zu verwenden. **[Inferenz, P21–P25]** citeturn8search6turn14view0turn14view1turn14view2turn22view0

ReproEvalCard bestätigt, dass dies kein rein theoretisches Problem ist: In einer Prüfung von 55 LLM-Pipeline-Papers aus 2022–2025 fehlten bei **75 % Angaben/Kontrollen zur Randomness** und bei **61 % Zwischen-Traces**, die für eine genaue Rekonstruktion der Evaluation benötigt würden. **[Messung, P25]** citeturn22view0

## Fehlerbilder, Gegenbefunde und Modellversions-Sensitivität

**Overfitting an Entwicklungs- und Optimierungsdaten.** Jede metrisch gesteuerte Prompt- oder Skill-Suche ist ein adaptiver Modellselektionsprozess: Wird derselbe Score oft genug betrachtet, kann der Optimierer idiosynkratische Regeln erzeugen, die den Entwicklungsdatensatz erklären, ohne eine allgemeinere Prozedur gelernt zu haben. **[Inferenz, P6–P11, P21]** ProTeGi und PromptBreeder machen diese Adaptivität explizit, da Daten die Promptänderungen bzw. Fitness bestimmen. **[Interpretation, P6, P8]** citeturn23view0turn23view2 Das 2026er Preprint *p1* berichtet darüber hinaus empirisch, dass Prompt-Optimierung besonders dann schwierig wird, wenn stochastische Antwortvarianz größer als die Qualitätsunterschiede zwischen Prompts ist, und dass das unselektierte Hinzufügen heterogener Optimierungsbeispiele die Unterscheidbarkeit von Kandidaten sogar verschlechtern kann. **[Messung/Interpretation, P21]** citeturn8search6

**Negative Transferwirkung.** SkillsBench ist hier der wichtigste Gegenbefund: Kuratierte Skills verbesserten den Mittelwert über sieben Konfigurationen um etwa **16,2 Prozentpunkte**, aber der Effekt reichte grob von **+13,6 bis +23,3 Punkten** je Konfiguration und war bei einer relevanten Teilmenge der Einzelaufgaben negativ; selbstgenerierte Skills lagen im Mittel ungefähr **1,3 Punkte unter der No-Skill-Bedingung**. **[Messung, P15]** citeturn4search0turn5view0 Für Codex/GPT-5.2 wurde im dortigen Self-Generated-Setting sogar ein Rückgang von etwa 5,6 Punkten berichtet, während Claude Opus 4.6 einen kleinen positiven Effekt zeigte. **[Messung, P15]** citeturn5view0 Das widerspricht einer einfachen Hypothese „mehr automatisch destilliertes Wissen ist immer besser“. **[Inferenz, P15]**

**Destillation kann Information vernichten.** SkillEvolBench findet, dass Agenten während der Akquisition durchaus lokal adaptieren können, die daraus gewonnenen Skills aber bei eingefrorenem Deployment häufig nicht robust bleiben; die direkte Wiederverwendung roher Trajektorien schlägt die stärker komprimierten Skills in vielen Settings. **[Messung, P17]** citeturn5view2 Das legt nahe, dass die Abstraktion eines Skills zugleich nützliche Regelmäßigkeit und für Ausnahmefälle wichtige Kontextinformation entfernen kann. **[Inferenz, P17]**

**Self-feedback drift und zirkuläre Evaluation.** Reflexion und Self-Refine zeigen, dass Sprachmodelle aus eigener Kritik Nutzen ziehen können; daraus folgt aber nicht, dass die Kritik unabhängig oder gut kalibriert ist. **[Messung/Interpretation, P3, P4]** citeturn1search2turn1search3 Panickssery, Bowman und Feng zeigen experimentell, dass LLM-Evaluatoren eigene Generationen erkennen und bevorzugen können; die Stärke der Selbstpräferenz korrelierte in ihren kontrollierten Fine-Tuning-Experimenten mit Selbst-Erkennungsfähigkeit. **[Messung, P24]** citeturn14view2 Daraus folgt methodisch: Ein „System hat sich verbessert“, das ausschließlich vom selben oder eng verwandten Modell beurteilt wird, ist ein deutlich schwächerer Befund als eine Verbesserung unter externem Verifier oder unabhängiger Humanbewertung. **[Inferenz, P22–P24]**

**LLM-as-Judge liefert gleichzeitig brauchbare und verzerrbare Signale.** Zheng et al. fanden für starke Richter wie GPT-4 auf ihren untersuchten Settings mehr als 80 % Übereinstimmung mit menschlichen Präferenzen und argumentierten daher für LLM-as-a-Judge als skalierbare Approximation; dasselbe Paper dokumentierte jedoch Positions-, Verbositäts- und Self-Enhancement-Bias sowie begrenzte Reasoning-Fähigkeiten. **[Messung und Interpretation, P22]** citeturn14view0 Wang et al. zeigten anschließend, dass bereits ein Vertauschen der Kandidatenreihenfolge Rankings stark ändern kann; in ihrem demonstrativen Setting konnte Vicuna-13B unter ChatGPT als Richter durch Positionsmanipulation auf 66 von 80 Queries „gewinnen“. **[Messung, P23]** citeturn14view1 Diese Resultate sind nicht widersprüchlich: Ein Judge kann **im Mittel stark mit Menschen korrelieren und zugleich systematisch manipulierbare Fehler haben**. **[Inferenz, P22–P24]**

**Environment drift.** AWM liefert positive Evidenz dafür, dass Workflows über Aufgaben, Websites und Domänen transferieren können und berichtet bei größerer Train-Test-Differenz Vorteile von etwa 8,9 bis 14 absoluten Punkten gegenüber seinen Baselines. **[Messung, P12]** citeturn23view3 SkillEvolBench findet dagegen unter gezielt konstruierten Context-Shift-, Shortcut- und Composition-Tests häufig instabile Deployment-Wirkung. **[Messung, P17]** citeturn5view2 Die Literatur stützt somit weder „Workflows transferieren“ noch „Workflows transferieren nicht“ als allgemeines Gesetz; Transfer hängt von Abstraktionsgrad, Taskfamilie und Testverschiebung ab. **[Inferenz, P12, P17]**

**Modellversions- und Familien-Sensitivität.** PromptBridge untersucht genau dieses Problem und berichtet, dass ein für ein Quellmodell optimierter Prompt beim direkten Transfer auf ein anderes Modell deutlich hinter einem zielmodellspezifisch optimierten Prompt liegen kann; die Autoren bezeichnen dies als Model Drift und lernen deshalb eine Cross-Model-Übertragung. **[Messung/Interpretation, P19]** citeturn8search11

Eine peer-reviewte 2026er Studie von Wang et al. replizierte elf ältere Prompt-Engineering-Ansätze auf GPT-4o und o1-mini für Software-Engineering-Aufgaben und fand, dass einige auf älteren Modellen hilfreiche komplexe Prompt-Strategien bei neueren Modellen stark an Zusatznutzen verlieren oder schaden können; beispielsweise ist o1-mini in mehreren Settings bereits mit einfachem Zero-Shot-Prompt sehr stark, während execution-feedback-basierte Techniken für Code weiterhin Nutzen zeigen können. **[Messung, P20]** citeturn10view0turn11search1 Der Befund ist damit **kein allgemeines „neue Modelle brauchen keine Instruktionen“**, sondern ein Interaktionseffekt zwischen Modellgeneration und Instruktionstyp. **[Inferenz, P20]**

SkillLearnBench liefert einen analogen Befund für komplette Skills: stärkere Generatormodelle erzeugten nicht zuverlässig bessere wiederverwendbare Skills, Modellrankings wechselten zwischen Aufgabenfamilien, und stärkere Modelle konnten übermäßig präskriptive bzw. hardcodierte Prozeduren erzeugen, die einen Solver einschränkten. **[Messung/Interpretation, P16]** citeturn6view2 **Daraus folgt für organisationsweite Skill Libraries, dass „mit Modell X validiert“ eine relevante Provenienzangabe ist; ein Modellupgrade sollte wie ein möglicher API-/Runtime-Wechsel behandelt und revalidiert werden. [Inferenz, P16, P19, P20]**

## Human-in-the-loop-Governance, Provenienz, Datenschutz und Einwilligung

Für kollaborative Wissenssysteme existiert bereits ein Governance-Modell, das auf gelernte LLM-Prozeduren übertragbar ist: **Änderungen werden versioniert, diskutiert, einer Person bzw. Aktivität zugeordnet und erst danach als geteilter Wissensstand behandelt.** WebProtégé wurde ausdrücklich als kollaborativer Ontologieeditor entwickelt und unterstützt kollaborative Bearbeitung, Änderungshistorien und Diskussionen rund um Ontologieänderungen. **[Interpretation, P29]** citeturn21search2turn21search10 Ein LLM-generierter Workflow sollte demnach eher wie ein vorgeschlagener Ontologie-Patch oder Pull Request als wie automatisch wahres Organisationswissen behandelt werden. **[Inferenz, P29]**

PROV-O stellt dafür ein generisches Provenienzvokabular aus **Entities, Activities und Agents** bereit: Ein Skill kann als Entity modelliert werden, seine Extraktions-/Optimierungsrunde als Activity und die beteiligten Menschen, Modelle und Organisationen als Agents. **[Interpretation, P26]** citeturn12search0 PROV-O sagt jedoch **nicht**, wer einen Skill genehmigen muss oder wann er wissenschaftlich valide ist; eine Approval-Policy muss die Organisation zusätzlich definieren. **[Inferenz, P26]**

RO-Crate verpackt Forschungsartefakte zusammen mit maschinenlesbaren Metadaten und wurde explizit für Austausch, Nachvollziehbarkeit und Wiederverwendung wissenschaftlicher Artefakte entwickelt. **[Interpretation, P27]** citeturn12search1turn12search21 Workflow Run RO-Crate erweitert dies um die Provenienz konkreter Workflow-Ausführungen, einschließlich Inputs, Outputs, Code und verschiedener Provenienzgranularitäten; die Spezifikation/Publikation richtet sich an wissenschaftliche Workflow-Systeme und ist mit W3C-PROV verbunden. **[Interpretation, P28]** citeturn12search6turn12search10 Für LLM-Skills wäre daher eine sinnvolle wissenschaftliche Einheit nicht bloß die Datei `skill.md`, sondern ein Paket aus **Quelltrajektorien bzw. deren IDs, Extraktionsmodell und Version, Extraktionsprompt, Optimierungsziel, Evaluationsdatensatzversion, Testergebnissen, Reviewer-Entscheidung und freigegebener Skill-Version**. **[Inferenz, P25–P29]**

Ein robustes Governance-Modell ergibt sich daraus als: **Vorschlag → Review → Validierung → Freigabe → versionierte Veröffentlichung → Monitoring → Deprecation/Rollback**. Die Standards liefern Provenienz- und Verpackungsmechanismen, während die Skill-Benchmarks begründen, warum die menschliche bzw. unabhängige Validierung vor breiter Wiederverwendung nötig ist. **[Inferenz, P15–P18, P26–P29]** Ein „automatisch gelernter Skill“ sollte insbesondere nicht stillschweigend ältere menschlich freigegebene Regeln überschreiben; negative Transferbefunde machen einen expliziten Status wie *draft / reviewed / approved / deprecated* wissenschaftlich und operativ plausibel. **[Inferenz, P15–P18]** citeturn4search0turn5view2

**EU/GDPR.** Sobald Arbeits- oder Interaktionsprotokolle Informationen über identifizierte oder identifizierbare natürliche Personen enthalten, ist ihre Verarbeitung grundsätzlich vom Anwendungsbereich der DSGVO erfasst. Die zentralen Anforderungen umfassen insbesondere Rechtmäßigkeit, Zweckbindung, Datenminimierung und Rechenschaftspflicht nach Art. 5, eine Rechtsgrundlage nach Art. 6, gegebenenfalls eine Ausnahme für besondere Kategorien nach Art. 9, Informationspflichten nach Art. 13/14, Datenschutz durch Technikgestaltung nach Art. 25, Sicherheit nach Art. 32 und bei voraussichtlich hohem Risiko eine Datenschutz-Folgenabschätzung nach Art. 35. Wissenschaftliche Verarbeitung kann zusätzlich unter Art. 89 fallen. **[Interpretation, P30]** citeturn15search0turn15search8

Daraus folgt unmittelbar, dass **„wir speichern die Chats nur, um daraus einen Skill zu schreiben“ keine eigene Rechtsgrundlage ist**. Die Organisation muss festlegen und dokumentieren, zu welchem Zweck die ursprünglichen Daten verarbeitet werden und auf welcher Rechtsgrundlage die nachfolgende Skill-Extraktion beruht. **[Inferenz, P30–P32]** Für wissenschaftliche Weiterverarbeitung besteht nach der DSGVO eine besondere Kompatibilitätsregel, aber diese beseitigt weder die allgemeinen Anforderungen an Rechtmäßigkeit noch gegebenenfalls Art.-9-Anforderungen und Schutzmaßnahmen. **[Interpretation, P30, P32]** citeturn15search0turn17search4

Die im April 2026 angenommene **Version für öffentliche Konsultation** der EDPB Guidelines 1/2026 zu wissenschaftlicher Forschung konkretisiert dies: Weitere Verarbeitung zu echten wissenschaftlichen Forschungszwecken wird grundsätzlich als mit dem ursprünglichen Zweck kompatibel behandelt, doch die Rechtsgrundlage und bei sensitiven Daten eine einschlägige Art.-9-Ausnahme müssen weiterhin geprüft werden; die Guidelines empfehlen außerdem je nach Risiko Anonymisierung bzw. Pseudonymisierung, unabhängige oder ethische Aufsicht, sichere Verarbeitungsumgebungen und weitere technische/organisatorische Schutzmaßnahmen. **[Interpretation, P32]** citeturn17search4 Die offizielle EDPB-Seite wies das Dokument am 19.10.2026 noch im Kontext der inzwischen geschlossenen öffentlichen Konsultation aus; der endgültige konsolidierte Status sollte deshalb für eine konkrete Rechtsentscheidung nochmals anhand der jeweils aktuellen EDPB-Fassung geprüft werden. **[Interpretation/Stand, P32]** citeturn16search0turn16search2

**Einwilligung ist nicht automatisch die richtige Rechtsgrundlage.** Wenn sie verwendet wird, verlangt die DSGVO, dass sie freiwillig, spezifisch, informiert und eindeutig ist und widerrufen werden kann; die EDPB Guidelines 05/2020 konkretisieren diese Kriterien. **[Interpretation, P31]** citeturn15search1 Gerade in Beschäftigungsverhältnissen ist die Freiwilligkeit wegen des Machtungleichgewichts häufig problematisch; die europäischen Datenschutzgremien warnen deshalb davor, Beschäftigten-Tracking typischerweise auf Einwilligung zu stützen. **[Interpretation, P33]** citeturn18search0turn18search1 Eine Organisation, die aus E-Mails, Chats, Ticketverläufen oder IDE-Telemetrie von Mitarbeitenden „Best Practices“ extrahiert, sollte daher nicht einfach ein Opt-in-Dialogfeld als universelle Lösung behandeln. **[Inferenz, P30, P31, P33]**

**Forschungsethische Einwilligung und DSGVO-Einwilligung sind außerdem unterschiedliche Konzepte.** Das EDPB hat etwa im klinischen Forschungsbereich ausdrücklich hervorgehoben, dass die Teilnahme-Einwilligung eines Forschungsprotokolls nicht automatisch dieselbe Funktion wie eine Art.-6/Art.-9-Datenschutzrechtsgrundlage erfüllt. **[Interpretation, P30–P34]** citeturn15search17turn15search3

Ein abgeleiteter Skill kann selbst weiterhin personenbezogene Daten enthalten, wenn er Namen, charakteristische Formulierungen, Einzelfälle oder andere identifizierende Informationen konserviert; bloße Pseudonymisierung entfernt den DSGVO-Status personenbezogener Daten nicht automatisch. **[Inferenz, P30–P32]** Daher ist es sinnvoll, vor Freigabe eines aus menschlichen Arbeitsprotokollen abgeleiteten Skills zusätzlich eine **Privacy-/Memorisation-Prüfung** durchzuführen und die Herkunftsdatensätze nicht unnötig in das veröffentlichte Skill-Artefakt einzubetten. **[Inferenz, P30–P32]**

## Wie „das System hat seinen Prozess verbessert“ wissenschaftlich berichtet werden sollte

Eine belastbare Behauptung sollte das **Objekt der Veränderung** präzise benennen. „Self-improvement“ ist zu unspezifisch, wenn tatsächlich lediglich ein Prompt auf einem Entwicklungsdatensatz selektiert, eine Textnotiz in den Kontext geschrieben oder ein Workflow aus vorhandenen Trajektorien extrahiert wurde. **[Inferenz, P1–P18]** Die wissenschaftlich informativere Form lautet beispielsweise: „Nach Optimierung auf Split A wurde Prompt-Version v17 eingefroren und verbesserte die Erfolgsrate auf zuvor unberührtem Split C gegenüber dem vorregistrierten Baseline-Prompt um Δ, mit Konfidenzintervall und n unabhängigen Optimizer-Runs.“ **[Inferenz, P15–P18, P25]**

ReproEvalCard verlangt für reproduzierbare LLM-Pipelines gerade die Artefakte, die bei solchen Behauptungen oft fehlen: Prompts, Judge-Konfiguration, Daten-/Retrieval-Snapshots, Ausführungsdetails und Intermediate Traces. **[Interpretation, P25]** citeturn22view0 Der empirische Audit hinter dem Standard – 75 % ohne ausreichende Randomness-Kontrollen und 61 % ohne Zwischen-Traces – macht deutlich, dass „wir haben das System dreimal laufen lassen und der Score stieg“ ohne zusätzliche Dokumentation keine starke Reproduzierbarkeitsbasis ist. **[Messung und Inferenz, P25]** citeturn22view0

Für LLM-as-a-Judge sollte mindestens Modellname **und exakte Version**, Evaluationsprompt, Decoding-Konfiguration, Kandidatenreihenfolge, Wiederholungszahl und Human-/Gold-Kalibrierung berichtet werden. **[Inferenz, P22–P25]** Positions- und Selbstpräferenzbefunde begründen insbesondere Order-Swaps bzw. randomisierte Reihenfolgen sowie eine Prüfung mit einem unabhängigen Scorer. **[Inferenz, P22–P24]** citeturn14view0turn14view1turn14view2

Die folgenden Empfehlungen ergeben sich aus der Literatur:

| Empfehlung für einen Paper-Claim | Begründung und Quelle |
|---|---|
| **Artefakt explizit definieren:** Prompt, Skill, Workflow, Code, Memory oder Gewichtsupdate getrennt benennen. | Sonst werden inhaltlich verschiedene Adaptationsformen als „self-improvement“ vermischt. **[Inferenz, P1–P14]** |
| **Drei Rollen der Daten trennen:** Acquisition/Training, Auswahl/Validation und unangetasteter finaler Test. | SkillEvolBench zeigt den Wert des eingefrorenen Deployment-Tests; SkillGenBench nutzt u. a. verborgene Downstream-Aufgaben. **[Interpretation, P17, P18]** citeturn5view2turn5view3 |
| **Testartefakt vor Evaluation einfrieren.** | Sonst kann Testfeedback selbst Bestandteil des Lernens sein, besonders bei Online-Memory-Systemen. **[Inferenz, P12, P17]** |
| **Mehrere vollständige Optimierungsläufe durchführen, nicht nur mehrere finale Inferenz-Samples.** | SkillLearnBench findet trotz stabiler Methodenreihenfolge beträchtliche Streuung über Wiederholungen; ReproEvalCard findet häufig fehlende Randomness-Kontrollen. **[Messung, P16, P25]** citeturn6view3turn22view0 |
| **Konfidenzintervalle bzw. geeignete Bootstrap-/hierarchische Unsicherheitsmaße berichten.** | SkillGenBench verwendet Bootstrap-CIs; heterogene Multi-Task-Mittelwerte können Einzelaufgaben mit negativem Transfer verdecken. **[Interpretation/Inferenz, P15, P18]** citeturn4search0turn5view3 |
| **Mindestens No-Skill/No-Memory, Raw-Trajectory und human-kuratierte Baselines verwenden, soweit sinnvoll.** | SkillsBench und SkillEvolBench zeigen, dass gerade diese Baselines zwischen echtem Destillationsnutzen, zusätzlichem Kontext und schädlicher Kompression unterscheiden. **[Messung/Inferenz, P15, P17]** citeturn5view0turn5view2 |
| **Optimierungsbudget angleichen:** Tokens, Rollouts, Tool Calls und Anzahl getesteter Kandidaten berichten. | Sonst kann ein „besserer“ Optimierer lediglich mehr Suchbudget verwenden; GEPA macht Rollout-Effizienz selbst zum Vergleichsgegenstand. **[Inferenz, P11]** citeturn0search3 |
| **Für offene Aufgaben einen möglichst unabhängigen Evaluator einsetzen und LLM-Judges kalibrieren.** | Position-, Verbositäts- und Self-Preference-Bias sind empirisch nachgewiesen. **[Messung, P22–P24]** citeturn14view0turn14view1turn14view2 |
| **Nicht nur Mittelwertverbesserung, sondern Zahl und Ausmaß negativer Transfers berichten.** | SkillsBench zeigt gleichzeitig hohe mittlere Gewinne kuratierter Skills und negative Einzelaufgaben. **[Messung, P15]** citeturn4search0 |
| **Cross-Task-, Cross-Domain- und Cross-Model-Transfer getrennt ausweisen.** | AWM zeigt positiven Domain-Transfer, SkillEvolBench schwachen robusten Transfer und PromptBridge Modellfamilien-Sensitivität. **[Messung, P12, P17, P19]** citeturn23view3turn5view2turn8search11 |
| **Modellversion des Skill-Autors und des Skill-Nutzers dokumentieren.** | Prompts und Skills sind nicht modellinvariant; neuere Modelle können ältere Prompttechniken neutralisieren oder durch sie beeinträchtigt werden. **[Messung/Inferenz, P16, P19, P20]** citeturn6view2turn8search11turn10view0 |
| **Provenienz und Freigabestatus des gelernten Artefakts veröffentlichen.** | PROV-O, RO-Crate und Workflow Run RO-Crate liefern geeignete Provenienzbausteine; WebProtégé zeigt ein etabliertes kollaboratives Review-Modell. **[Inferenz, P26–P29]** citeturn12search0turn12search1turn12search6turn21search10 |
| **Bei menschlichen Interaktionslogs Datenschutzgrundlage, Zweck, Aufbewahrung, Zugriffe und De-Identifizierung angeben.** | DSGVO sowie EDPB/EDPS-Guidance machen diese Punkte rechtlich bzw. forschungsethisch relevant. **[Interpretation/Inferenz, P30–P34]** citeturn15search0turn15search1turn17search4turn18search0 |

In Summe wäre ein Claim wie **„das System verbessert sich selbst“ methodisch zu stark**, wenn lediglich die Optimierungsmetrik auf denselben Beispielen steigt. Eine angemessen starke Evidenz wäre dagegen: *mehrere unabhängige Lernläufe; eingefrorenes Artefakt; unangetastete Testaufgaben; starke No-Memory/Raw-Trajectory/Human-Skill-Baselines; unabhängige Evaluation; Unsicherheitsintervalle; dokumentierte negative Transfers; Cross-Model- und Distribution-Shift-Tests; vollständige Artefakt- und Provenienzangaben*. **[Inferenz, P15–P29]**

## Literaturverzeichnis

**[P1]** Wang, Guanzhi; Xie, Yuqi; Jiang, Yunfan; Mandlekar, Ajay; Xiao, Chaowei; Zhu, Yuke; Fan, Linxi; Anandkumar, Anima. *Voyager: An Open-Ended Embodied Agent with Large Language Models.* arXiv preprint, 2023. arXiv:2305.16291. URL: https://arxiv.org/abs/2305.16291. Zugriff: 19.10.2026. **[Preprint]** citeturn1search0turn1search24

**[P2]** Zhao, Andrew; Huang, Daniel; Xu, Quentin; Lin, Matthieu; Liu, Yong-Jin; Huang, Gao. *ExpeL: LLM Agents Are Experiential Learners.* Proceedings of the AAAI Conference on Artificial Intelligence, 38(17), 19632–19642, 2024. DOI: 10.1609/aaai.v38i17.29936; arXiv:2308.10144. URL: https://doi.org/10.1609/aaai.v38i17.29936. Zugriff: 19.10.2026. **[Peer-reviewed]** citeturn1search1turn1search5

**[P3]** Shinn, Noah; Cassano, Federico; Gopinath, Ashwin; Narasimhan, Karthik; Yao, Shunyu. *Reflexion: Language Agents with Verbal Reinforcement Learning.* Advances in Neural Information Processing Systems 36, 2023. arXiv:2303.11366. URL: https://arxiv.org/abs/2303.11366. Zugriff: 19.10.2026. **[Peer-reviewed, NeurIPS]** citeturn1search2turn1search6

**[P4]** Madaan, Aman; Tandon, Niket; Gupta, Prakhar; Hallinan, Skyler; Gao, Luyu; Wiegreffe, Sarah; Alon, Uri; Dziri, Nouha; Prabhumoye, Shrimai; Yang, Yiming; Gupta, Shashank; Majumder, Bodhisattwa Prasad; Hermann, Katherine; Welleck, Sean; Yazdanbakhsh, Amir; Clark, Peter. *Self-Refine: Iterative Refinement with Self-Feedback.* Advances in Neural Information Processing Systems 36, 2023. arXiv:2303.17651. URL: https://arxiv.org/abs/2303.17651. Zugriff: 19.10.2026. **[Peer-reviewed, NeurIPS]** citeturn1search3turn1search7

**[P5]** Zhou, Yongchao; Muresanu, Andrei Ioan; Han, Ziwen; Paster, Keiran; Pitis, Silviu; Chan, Harris; Ba, Jimmy. *Large Language Models Are Human-Level Prompt Engineers.* International Conference on Learning Representations, 2023. arXiv:2211.01910. URL: https://arxiv.org/abs/2211.01910. Zugriff: 19.10.2026. **[Peer-reviewed, ICLR]** citeturn2search0

**[P6]** Pryzant, Reid; Iter, Dan; Li, Jerry; Lee, Yin; Zhu, Chenguang; Zeng, Michael. *Automatic Prompt Optimization with “Gradient Descent” and Beam Search.* EMNLP 2023, 7957–7968. DOI: 10.18653/v1/2023.emnlp-main.494. URL: https://aclanthology.org/2023.emnlp-main.494/. Zugriff: 19.10.2026. **[Peer-reviewed]** citeturn23view0

**[P7]** Yang, Chengrun; Wang, Xuezhi; Lu, Yifeng; Liu, Hanxiao; Le, Quoc V.; Zhou, Denny; Chen, Xinyun. *Large Language Models as Optimizers.* International Conference on Learning Representations, 2024. arXiv:2309.03409. URL: https://arxiv.org/abs/2309.03409. Zugriff: 19.10.2026. **[Peer-reviewed, ICLR]** citeturn2search2

**[P8]** Fernando, Chrisantha; Banarse, Dylan Sunil; Michalewski, Henryk; Osindero, Simon; Rocktäschel, Tim. *Promptbreeder: Self-Referential Self-Improvement via Prompt Evolution.* Proceedings of the 41st ICML, PMLR 235:13481–13544, 2024. arXiv:2309.16797. URL: https://proceedings.mlr.press/v235/fernando24a.html. Zugriff: 19.10.2026. **[Peer-reviewed]** citeturn23view2

**[P9]** Opsahl-Ong, Krista; Ryan, Michael J.; Purtell, Josh; Broman, David; Potts, Christopher; Zaharia, Matei; Khattab, Omar. *Optimizing Instructions and Demonstrations for Multi-Stage Language Model Programs.* EMNLP 2024, 9340–9366. DOI: 10.18653/v1/2024.emnlp-main.525; arXiv:2406.11695. URL: https://aclanthology.org/2024.emnlp-main.525/. Zugriff: 19.10.2026. **[Peer-reviewed]** citeturn23view1

**[P10]** Yuksekgonul, Mert; Bianchi, Federico; Boen, Joseph; Liu, Sheng; Huang, Zhi; Guestrin, Carlos; Zou, James. *TextGrad: Automatic “Differentiation” via Text.* arXiv preprint, 2024. arXiv:2406.07496. URL: https://arxiv.org/abs/2406.07496. Zugriff: 19.10.2026. **[Preprint in the source version reviewed here]** citeturn3search2

**[P11]** Agrawal, Lakshya A.; Tan, Shangyin; Soylu, Dilara; Ziems, Noah; Khare, Rishi; Opsahl-Ong, Krista; Singhvi, Arnav; Shandilya, Herumb; Ryan, Michael J.; Jiang, Meng; Potts, Christopher; Sen, Koushik; Dimakis, Alexandros G.; Stoica, Ion; Klein, Dan; Zaharia, Matei; Khattab, Omar. *GEPA: Reflective Prompt Evolution Can Outperform Reinforcement Learning.* International Conference on Learning Representations, 2026. arXiv:2507.19457. URL: https://arxiv.org/abs/2507.19457. Zugriff: 19.10.2026. **[Peer-reviewed, ICLR 2026]** citeturn0search3turn0search39

**[P12]** Wang, Zora Zhiruo; Mao, Jiayuan; Fried, Daniel; Neubig, Graham. *Agent Workflow Memory.* Proceedings of the 42nd ICML, PMLR 267:63897–63911, 2025. arXiv:2409.07429. URL: https://proceedings.mlr.press/v267/wang25bx.html. Zugriff: 19.10.2026. **[Peer-reviewed]** citeturn23view3

**[P13]** Zhuge, Mingchen; Wang, Wenyi; Kirsch, Louis; Faccio, Francesco; Khizbullin, Dmitrii; Schmidhuber, Jürgen. *GPTSwarm: Language Agents as Optimizable Graphs.* ICML 2024. arXiv:2402.16823. URL: https://arxiv.org/abs/2402.16823. Zugriff: 19.10.2026. **[Peer-reviewed]** citeturn7search3turn7search14

**[P14]** Mi, Qirui; Ma, Zhijian; Yang, Mengyue; Li, Haoxuan; Wang, Yisen; Zhang, Haifeng; Wang, Jun. *ProcMEM: Learning Reusable Procedural Memory from Experience via Non-Parametric PPO for LLM Agents.* arXiv preprint, 2026. arXiv:2602.01869. URL: https://arxiv.org/abs/2602.01869. Zugriff: 19.10.2026. **[Preprint]** citeturn22view1

**[P15]** Li, Xiangyi; Chen, Wenbo; Liu, Yimin; Zheng, Shenghan; Chen, Xiaokun; He, Yifeng; Li, Yubo; You, Bingran; Shen, Haotian; Sun, Jiankai; Wang, Shuyi; Zeng, Qunhong; Wang, Di; Zhao, Xuandong; Wang, Yuanli; Ben Chaim, Roey; Di, Zonglin; Gao, Yipeng; He, Junwei; He, Yizhuo; Jing, Liqiang; Kong, Luyang; Lan, Xin; Li, Jiachen; Li, Songlin; Li, Yijiang; Lin, Yueqian; Liu, Xinyi; Liu, Xuanqing; Lyu, Haoran; Ma, Ze; Wang, Bowei; Wang, Runhui; Wang, Tianyu; Ye, Wengao; Zhang, Yue; Xing, Hanwen; Xue, Yiqi; Dillmann, Steven; Lee, Han-chung. *SkillsBench: Benchmarking How Well Agent Skills Work Across Diverse Tasks.* arXiv preprint, 2026. arXiv:2602.12670. URL: https://arxiv.org/abs/2602.12670. Zugriff: 19.10.2026. **[Preprint]** citeturn4search0turn5view0

**[P16]** Zhong, Shanshan; Lu, Yi; Ning, Jingjie; Wan, Yibing; Feng, Lihan; Ao, Yuyi; Ribeiro, Leonardo F. R.; Dreyer, Markus; Ammirati, Sean; Xiong, Chenyan. *SkillLearnBench: Benchmarking Continual Learning Methods for Agent Skill Generation on Real-World Tasks.* COLM 2026 / arXiv:2604.20087. URL: https://arxiv.org/abs/2604.20087. Zugriff: 19.10.2026. **[COLM 2026; arXiv-Fassung ausgewertet]** citeturn4search14turn5view1

**[P17]** Lei, Yingtie; Wan, Zhongwei; Zhang, Jiankun; Alam, Samiul; Zhong, Zixuan; Huang, Peizhou; Wang, Xin; Zhang, Jingxuan; Zhou, Donghao; Hsieh, Yunta; Dou, Zhihao; Shen, Hui; Xu, Yan; Dimitriadis, Dimitrios; Zhang, Tuo; Zhang, Mi. *SkillEvolBench: Benchmarking the Evolution from Episodic Experience to Procedural Skills.* arXiv preprint, 2026. arXiv:2605.24117. URL: https://arxiv.org/abs/2605.24117. Zugriff: 19.10.2026. **[Preprint]** citeturn5view2

**[P18]** Zhou, Yifan; Zhang, Zhentao; Cheng, Ziming; Zhang, Shuo; Lan, Qizhen; Chen, Zhangquan; Yang, Zhi; Xu, Qianyu; Chen, Ronghao; Wang, Huacan; Hu, Sen. *SkillGenBench: Benchmarking Skill Generation Pipelines for LLM Agents.* arXiv preprint, 2026. arXiv:2605.18693. URL: https://arxiv.org/abs/2605.18693. Zugriff: 19.10.2026. **[Preprint]** citeturn4search3turn5view3

**[P19]** Wang, Yaxuan; Liu, Quan; Wang, Zhenting; Li, Zichao; Wei, Wei; Liu, Yang; Bao, Yujia. *PromptBridge: Cross-Model Prompt Transfer for Large Language Models.* arXiv preprint, 2025. arXiv:2512.01420. URL: https://arxiv.org/abs/2512.01420. Zugriff: 19.10.2026. **[Preprint]** citeturn8search11

**[P20]** Wang, Guoqing; Sun, Zeyu; Gong, Zhihao; Ye, Sixiang; Chen, Yizhou; Zhao, Yifan; Liang, Qingyuan; Hao, Dan. *Do Advanced Language Models Eliminate the Need for Prompt Engineering in Software Engineering?* ACM Transactions on Software Engineering and Methodology, 2026. DOI: 10.1145/3771933; arXiv:2411.02093. URL: https://doi.org/10.1145/3771933. Zugriff: 19.10.2026. **[Peer-reviewed]** citeturn10view0turn11search1

**[P21]** Gao, Zhaolin; Wang, Yu (Sid); Liu, Bo; Joachims, Thorsten; Brantley, Kianté; Sun, Wen. *p1: Better Prompt Optimization with Fewer Prompts.* arXiv preprint, 2026. arXiv:2604.08801. URL: https://arxiv.org/abs/2604.08801. Zugriff: 19.10.2026. **[Preprint]** citeturn8search6

**[P22]** Zheng, Lianmin; Chiang, Wei-Lin; Sheng, Ying; Zhuang, Siyuan; Wu, Zhanghao; Zhuang, Yonghao; Lin, Zi; Li, Zhuohan; Li, Dacheng; Xing, Eric P.; Zhang, Hao; Gonzalez, Joseph E.; Stoica, Ion. *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena.* Advances in Neural Information Processing Systems 36, Datasets and Benchmarks Track, 2023. DOI: 10.52202/075280-2020. URL: https://proceedings.neurips.cc/paper_files/paper/2023/hash/91f18a1287b398d378ef22505bf41832-Abstract-Datasets_and_Benchmarks.html. Zugriff: 19.10.2026. **[Peer-reviewed]** citeturn14view0

**[P23]** Wang, Peiyi; Li, Lei; Chen, Liang; Cai, Zefan; Zhu, Dawei; Lin, Binghuai; Cao, Yunbo; Kong, Lingpeng; Liu, Qi; Liu, Tianyu; Sui, Zhifang. *Large Language Models are not Fair Evaluators.* ACL 2024, 9440–9450. DOI: 10.18653/v1/2024.acl-long.511. URL: https://aclanthology.org/2024.acl-long.511/. Zugriff: 19.10.2026. **[Peer-reviewed]** citeturn14view1

**[P24]** Panickssery, Arjun; Bowman, Samuel R.; Feng, Shi. *LLM Evaluators Recognize and Favor Their Own Generations.* Advances in Neural Information Processing Systems 37, 2024. DOI: 10.52202/079017-2197; arXiv:2404.13076. URL: https://proceedings.neurips.cc/paper_files/paper/2024/hash/7f1f0218e45f5414c79c0679633e47bc-Abstract-Conference.html. Zugriff: 19.10.2026. **[Peer-reviewed]** citeturn14view2

**[P25]** Pattnayak, Priyaranjan; Bhatia, Apoorv. *ReproEvalCard: A Reporting Standard for Reproducible Evaluation of LLM Pipelines.* ACL 2026, Short Papers, 238–249. DOI: 10.18653/v1/2026.acl-short.22. URL: https://aclanthology.org/2026.acl-short.22/. Zugriff: 19.10.2026. **[Peer-reviewed]** citeturn22view0

**[P26]** Lebo, Timothy; Sahoo, Satya; McGuinness, Deborah; Belhajjame, Khalid; Cheney, James; Corsar, David; Garijo, Daniel; Soiland-Reyes, Stian; Zednik, Stephan; Zhao, Jun. *PROV-O: The PROV Ontology.* W3C Recommendation, 30 April 2013. DOI/arXiv: keiner. URL: https://www.w3.org/TR/prov-o/. Zugriff: 19.10.2026. **[Normativer Standard]** citeturn12search0

**[P27]** Soiland-Reyes, Stian; Sefton, Peter; Crosas, Mercè; Castro, Leyla Jael; Coppens, Frederik; Fernández, José M.; Garijo, Daniel; Grüning, Björn; La Rosa, Marco; Leo, Simone; Ó Carragáin, Eoghan; Portier, Marc; Trisovic, Ana; RO-Crate Community; Groth, Paul; Goble, Carole. *Packaging research artefacts with RO-Crate.* Data Science 5(2):97–138, 2022. DOI: 10.3233/DS-210053. URL: https://doi.org/10.3233/DS-210053. Zugriff: 19.10.2026. **[Peer-reviewed]** citeturn12search1turn12search21

**[P28]** Leo, Simone; Crusoe, Michael R.; Rodríguez-Navas, Laura; Sirvent, Raül; Kanitz, Alexander; De Geest, Paul; Wittner, Rudolf; Pireddu, Luca; Garijo, Daniel; Fernández, José M.; Colonnelli, Iacopo; Gallo, Matej; Ohta, Tazro; Suetake, Hirotaka; Capella-Gutierrez, Salvador; de Wit, Renske; Kinoshita, Bruno P.; Soiland-Reyes, Stian. *Recording provenance of workflow runs with RO-Crate.* PLOS ONE, 19, e0309210, 2024. DOI: 10.1371/journal.pone.0309210; arXiv:2312.07852. URL: https://doi.org/10.1371/journal.pone.0309210. Zugriff: 19.10.2026. **[Peer-reviewed]** citeturn12search6turn12search10

**[P29]** Tudorache, Tania; Nyulas, Csongor; Noy, Natalya F.; Musen, Mark A. *WebProtégé: A Collaborative Ontology Editor and Knowledge Acquisition Tool for the Web.* Semantic Web 4(1):89–99, 2013. DOI: 10.3233/SW-2012-0057. URL: https://doi.org/10.3233/SW-2012-0057. Zugriff: 19.10.2026. **[Peer-reviewed]** citeturn21search10turn21search34

**[P30]** Europäisches Parlament und Rat. *Verordnung (EU) 2016/679 … (Datenschutz-Grundverordnung / GDPR).* Amtsblatt der Europäischen Union, 2016. DOI/arXiv: keiner. URL: https://eur-lex.europa.eu/eli/reg/2016/679/oj. Zugriff: 19.10.2026. **[Rechtsquelle]** citeturn15search0turn15search24

**[P31]** European Data Protection Board. *Guidelines 05/2020 on consent under Regulation 2016/679.* 2020. DOI/arXiv: keiner. URL: https://www.edpb.europa.eu/documents/guideline/guidelines-052020-on-consent-under-regulation-2016679_en. Zugriff: 19.10.2026. **[Behördliche Guidance]** citeturn15search1

**[P32]** European Data Protection Board. *Guidelines 1/2026 on processing of personal data for scientific research purposes.* Adopted version for public consultation, 15 April 2026; consultation closed 25 June 2026. DOI/arXiv: keiner. URL: https://www.edpb.europa.eu/public-consultations/guidelines-12026-on-processing-of-personal-data-for-scientific-research_en. Zugriff: 19.10.2026. **[Behördliche Guidance; konsultierte Fassung]** citeturn16search0turn17search4

**[P33]** Article 29 Data Protection Working Party. *Opinion 2/2017 on data processing at work – WP249.* 2017. DOI/arXiv: keiner. URL: https://ec.europa.eu/newsroom/article29/item-detail.cfm?item_id=610169. Zugriff: 19.10.2026. **[Behördliche Guidance]** citeturn18search0

**[P34]** European Data Protection Supervisor. *A Preliminary Opinion on data protection and scientific research.* 6 January 2020. DOI/arXiv: keiner. URL: https://www.edps.europa.eu/sites/default/files/publication/20-01-06_opinion_research_en.pdf. Zugriff: 19.10.2026. **[Behördliche Opinion]** citeturn15search3

**BibTeX**

```bibtex
@article{wang2023voyager,
  author = {Wang, Guanzhi and Xie, Yuqi and Jiang, Yunfan and Mandlekar, Ajay and Xiao, Chaowei and Zhu, Yuke and Fan, Linxi and Anandkumar, Anima},
  title = {Voyager: An Open-Ended Embodied Agent with Large Language Models},
  journal = {arXiv preprint arXiv:2305.16291},
  year = {2023},
  eprint = {2305.16291},
  archivePrefix = {arXiv},
  url = {https://arxiv.org/abs/2305.16291},
  note = {Accessed 2026-10-19}
}

@inproceedings{zhao2024expel,
  author = {Zhao, Andrew and Huang, Daniel and Xu, Quentin and Lin, Matthieu and Liu, Yong-Jin and Huang, Gao},
  title = {ExpeL: LLM Agents Are Experiential Learners},
  booktitle = {Proceedings of the AAAI Conference on Artificial Intelligence},
  volume = {38},
  number = {17},
  pages = {19632--19642},
  year = {2024},
  doi = {10.1609/aaai.v38i17.29936},
  eprint = {2308.10144},
  archivePrefix = {arXiv},
  url = {https://doi.org/10.1609/aaai.v38i17.29936},
  note = {Accessed 2026-10-19}
}

@inproceedings{shinn2023reflexion,
  author = {Shinn, Noah and Cassano, Federico and Gopinath, Ashwin and Narasimhan, Karthik and Yao, Shunyu},
  title = {Reflexion: Language Agents with Verbal Reinforcement Learning},
  booktitle = {Advances in Neural Information Processing Systems},
  volume = {36},
  year = {2023},
  eprint = {2303.11366},
  archivePrefix = {arXiv},
  url = {https://arxiv.org/abs/2303.11366},
  note = {Accessed 2026-10-19}
}

@inproceedings{madaan2023selfrefine,
  author = {Madaan, Aman and Tandon, Niket and Gupta, Prakhar and Hallinan, Skyler and Gao, Luyu and Wiegreffe, Sarah and Alon, Uri and Dziri, Nouha and Prabhumoye, Shrimai and Yang, Yiming and Gupta, Shashank and Majumder, Bodhisattwa Prasad and Hermann, Katherine and Welleck, Sean and Yazdanbakhsh, Amir and Clark, Peter},
  title = {Self-Refine: Iterative Refinement with Self-Feedback},
  booktitle = {Advances in Neural Information Processing Systems},
  volume = {36},
  year = {2023},
  eprint = {2303.17651},
  archivePrefix = {arXiv},
  url = {https://arxiv.org/abs/2303.17651},
  note = {Accessed 2026-10-19}
}

@inproceedings{zhou2023ape,
  author = {Zhou, Yongchao and Muresanu, Andrei Ioan and Han, Ziwen and Paster, Keiran and Pitis, Silviu and Chan, Harris and Ba, Jimmy},
  title = {Large Language Models Are Human-Level Prompt Engineers},
  booktitle = {International Conference on Learning Representations},
  year = {2023},
  eprint = {2211.01910},
  archivePrefix = {arXiv},
  url = {https://arxiv.org/abs/2211.01910},
  note = {Accessed 2026-10-19}
}

@inproceedings{pryzant2023protegi,
  author = {Pryzant, Reid and Iter, Dan and Li, Jerry and Lee, Yin and Zhu, Chenguang and Zeng, Michael},
  title = {Automatic Prompt Optimization with ``Gradient Descent'' and Beam Search},
  booktitle = {Proceedings of the 2023 Conference on Empirical Methods in Natural Language Processing},
  pages = {7957--7968},
  year = {2023},
  doi = {10.18653/v1/2023.emnlp-main.494},
  url = {https://aclanthology.org/2023.emnlp-main.494/},
  note = {Accessed 2026-10-19}
}

@inproceedings{yang2024opro,
  author = {Yang, Chengrun and Wang, Xuezhi and Lu, Yifeng and Liu, Hanxiao and Le, Quoc V. and Zhou, Denny and Chen, Xinyun},
  title = {Large Language Models as Optimizers},
  booktitle = {International Conference on Learning Representations},
  year = {2024},
  eprint = {2309.03409},
  archivePrefix = {arXiv},
  url = {https://arxiv.org/abs/2309.03409},
  note = {Accessed 2026-10-19}
}

@inproceedings{fernando2024promptbreeder,
  author = {Fernando, Chrisantha and Banarse, Dylan Sunil and Michalewski, Henryk and Osindero, Simon and Rockt{\"a}schel, Tim},
  title = {Promptbreeder: Self-Referential Self-Improvement via Prompt Evolution},
  booktitle = {Proceedings of the 41st International Conference on Machine Learning},
  series = {Proceedings of Machine Learning Research},
  volume = {235},
  pages = {13481--13544},
  year = {2024},
  url = {https://proceedings.mlr.press/v235/fernando24a.html},
  eprint = {2309.16797},
  archivePrefix = {arXiv},
  note = {Accessed 2026-10-19}
}

@inproceedings{opsahlong2024mipro,
  author = {Opsahl-Ong, Krista and Ryan, Michael J. and Purtell, Josh and Broman, David and Potts, Christopher and Zaharia, Matei and Khattab, Omar},
  title = {Optimizing Instructions and Demonstrations for Multi-Stage Language Model Programs},
  booktitle = {Proceedings of the 2024 Conference on Empirical Methods in Natural Language Processing},
  pages = {9340--9366},
  year = {2024},
  doi = {10.18653/v1/2024.emnlp-main.525},
  eprint = {2406.11695},
  archivePrefix = {arXiv},
  url = {https://aclanthology.org/2024.emnlp-main.525/},
  note = {Accessed 2026-10-19}
}

@article{yuksekgonul2024textgrad,
  author = {Yuksekgonul, Mert and Bianchi, Federico and Boen, Joseph and Liu, Sheng and Huang, Zhi and Guestrin, Carlos and Zou, James},
  title = {TextGrad: Automatic ``Differentiation'' via Text},
  journal = {arXiv preprint arXiv:2406.07496},
  year = {2024},
  eprint = {2406.07496},
  archivePrefix = {arXiv},
  url = {https://arxiv.org/abs/2406.07496},
  note = {Accessed 2026-10-19}
}

@inproceedings{agrawal2026gepa,
  author = {Agrawal, Lakshya A. and Tan, Shangyin and Soylu, Dilara and Ziems, Noah and Khare, Rishi and Opsahl-Ong, Krista and Singhvi, Arnav and Shandilya, Herumb and Ryan, Michael J. and Jiang, Meng and Potts, Christopher and Sen, Koushik and Dimakis, Alexandros G. and Stoica, Ion and Klein, Dan and Zaharia, Matei and Khattab, Omar},
  title = {GEPA: Reflective Prompt Evolution Can Outperform Reinforcement Learning},
  booktitle = {International Conference on Learning Representations},
  year = {2026},
  eprint = {2507.19457},
  archivePrefix = {arXiv},
  url = {https://arxiv.org/abs/2507.19457},
  note = {Accessed 2026-10-19}
}

@inproceedings{wang2025awm,
  author = {Wang, Zora Zhiruo and Mao, Jiayuan and Fried, Daniel and Neubig, Graham},
  title = {Agent Workflow Memory},
  booktitle = {Proceedings of the 42nd International Conference on Machine Learning},
  series = {Proceedings of Machine Learning Research},
  volume = {267},
  pages = {63897--63911},
  year = {2025},
  eprint = {2409.07429},
  archivePrefix = {arXiv},
  url = {https://proceedings.mlr.press/v267/wang25bx.html},
  note = {Accessed 2026-10-19}
}

@inproceedings{zhuge2024gptswarm,
  author = {Zhuge, Mingchen and Wang, Wenyi and Kirsch, Louis and Faccio, Francesco and Khizbullin, Dmitrii and Schmidhuber, J{\"u}rgen},
  title = {GPTSwarm: Language Agents as Optimizable Graphs},
  booktitle = {Proceedings of the 41st International Conference on Machine Learning},
  year = {2024},
  eprint = {2402.16823},
  archivePrefix = {arXiv},
  url = {https://arxiv.org/abs/2402.16823},
  note = {Accessed 2026-10-19}
}

@article{mi2026procmem,
  author = {Mi, Qirui and Ma, Zhijian and Yang, Mengyue and Li, Haoxuan and Wang, Yisen and Zhang, Haifeng and Wang, Jun},
  title = {ProcMEM: Learning Reusable Procedural Memory from Experience via Non-Parametric PPO for LLM Agents},
  journal = {arXiv preprint arXiv:2602.01869},
  year = {2026},
  eprint = {2602.01869},
  archivePrefix = {arXiv},
  url = {https://arxiv.org/abs/2602.01869},
  note = {Accessed 2026-10-19}
}

@article{li2026skillsbench,
  author = {Li, Xiangyi and Chen, Wenbo and Liu, Yimin and Zheng, Shenghan and Chen, Xiaokun and He, Yifeng and Li, Yubo and You, Bingran and Shen, Haotian and Sun, Jiankai and Wang, Shuyi and Zeng, Qunhong and Wang, Di and Zhao, Xuandong and Wang, Yuanli and Ben Chaim, Roey and Di, Zonglin and Gao, Yipeng and He, Junwei and He, Yizhuo and Jing, Liqiang and Kong, Luyang and Lan, Xin and Li, Jiachen and Li, Songlin and Li, Yijiang and Lin, Yueqian and Liu, Xinyi and Liu, Xuanqing and Lyu, Haoran and Ma, Ze and Wang, Bowei and Wang, Runhui and Wang, Tianyu and Ye, Wengao and Zhang, Yue and Xing, Hanwen and Xue, Yiqi and Dillmann, Steven and Lee, Han-chung},
  title = {SkillsBench: Benchmarking How Well Agent Skills Work Across Diverse Tasks},
  journal = {arXiv preprint arXiv:2602.12670},
  year = {2026},
  eprint = {2602.12670},
  archivePrefix = {arXiv},
  url = {https://arxiv.org/abs/2602.12670},
  note = {Accessed 2026-10-19}
}

@inproceedings{zhong2026skilllearnbench,
  author = {Zhong, Shanshan and Lu, Yi and Ning, Jingjie and Wan, Yibing and Feng, Lihan and Ao, Yuyi and Ribeiro, Leonardo F. R. and Dreyer, Markus and Ammirati, Sean and Xiong, Chenyan},
  title = {SkillLearnBench: Benchmarking Continual Learning Methods for Agent Skill Generation on Real-World Tasks},
  booktitle = {Conference on Language Modeling},
  year = {2026},
  eprint = {2604.20087},
  archivePrefix = {arXiv},
  url = {https://arxiv.org/abs/2604.20087},
  note = {COLM 2026; arXiv version accessed 2026-10-19}
}

@article{lei2026skillevolbench,
  author = {Lei, Yingtie and Wan, Zhongwei and Zhang, Jiankun and Alam, Samiul and Zhong, Zixuan and Huang, Peizhou and Wang, Xin and Zhang, Jingxuan and Zhou, Donghao and Hsieh, Yunta and Dou, Zhihao and Shen, Hui and Xu, Yan and Dimitriadis, Dimitrios and Zhang, Tuo and Zhang, Mi},
  title = {SkillEvolBench: Benchmarking the Evolution from Episodic Experience to Procedural Skills},
  journal = {arXiv preprint arXiv:2605.24117},
  year = {2026},
  eprint = {2605.24117},
  archivePrefix = {arXiv},
  url = {https://arxiv.org/abs/2605.24117},
  note = {Accessed 2026-10-19}
}

@article{zhou2026skillgenbench,
  author = {Zhou, Yifan and Zhang, Zhentao and Cheng, Ziming and Zhang, Shuo and Lan, Qizhen and Chen, Zhangquan and Yang, Zhi and Xu, Qianyu and Chen, Ronghao and Wang, Huacan and Hu, Sen},
  title = {SkillGenBench: Benchmarking Skill Generation Pipelines for LLM Agents},
  journal = {arXiv preprint arXiv:2605.18693},
  year = {2026},
  eprint = {2605.18693},
  archivePrefix = {arXiv},
  url = {https://arxiv.org/abs/2605.18693},
  note = {Accessed 2026-10-19}
}

@article{wang2025promptbridge,
  author = {Wang, Yaxuan and Liu, Quan and Wang, Zhenting and Li, Zichao and Wei, Wei and Liu, Yang and Bao, Yujia},
  title = {PromptBridge: Cross-Model Prompt Transfer for Large Language Models},
  journal = {arXiv preprint arXiv:2512.01420},
  year = {2025},
  eprint = {2512.01420},
  archivePrefix = {arXiv},
  url = {https://arxiv.org/abs/2512.01420},
  note = {Accessed 2026-10-19}
}

@article{wang2026promptengineering,
  author = {Wang, Guoqing and Sun, Zeyu and Gong, Zhihao and Ye, Sixiang and Chen, Yizhou and Zhao, Yifan and Liang, Qingyuan and Hao, Dan},
  title = {Do Advanced Language Models Eliminate the Need for Prompt Engineering in Software Engineering?},
  journal = {ACM Transactions on Software Engineering and Methodology},
  year = {2026},
  doi = {10.1145/3771933},
  eprint = {2411.02093},
  archivePrefix = {arXiv},
  url = {https://doi.org/10.1145/3771933},
  note = {Accessed 2026-10-19}
}

@article{gao2026p1,
  author = {Gao, Zhaolin and Wang, Yu and Liu, Bo and Joachims, Thorsten and Brantley, Kiant{\'e} and Sun, Wen},
  title = {p1: Better Prompt Optimization with Fewer Prompts},
  journal = {arXiv preprint arXiv:2604.08801},
  year = {2026},
  eprint = {2604.08801},
  archivePrefix = {arXiv},
  url = {https://arxiv.org/abs/2604.08801},
  note = {Accessed 2026-10-19}
}

@inproceedings{zheng2023llmjudge,
  author = {Zheng, Lianmin and Chiang, Wei-Lin and Sheng, Ying and Zhuang, Siyuan and Wu, Zhanghao and Zhuang, Yonghao and Lin, Zi and Li, Zhuohan and Li, Dacheng and Xing, Eric P. and Zhang, Hao and Gonzalez, Joseph E. and Stoica, Ion},
  title = {Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena},
  booktitle = {Advances in Neural Information Processing Systems},
  volume = {36},
  year = {2023},
  doi = {10.52202/075280-2020},
  url = {https://proceedings.neurips.cc/paper_files/paper/2023/hash/91f18a1287b398d378ef22505bf41832-Abstract-Datasets_and_Benchmarks.html},
  note = {Accessed 2026-10-19}
}

@inproceedings{wang2024fairevaluators,
  author = {Wang, Peiyi and Li, Lei and Chen, Liang and Cai, Zefan and Zhu, Dawei and Lin, Binghuai and Cao, Yunbo and Kong, Lingpeng and Liu, Qi and Liu, Tianyu and Sui, Zhifang},
  title = {Large Language Models are not Fair Evaluators},
  booktitle = {Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics},
  pages = {9440--9450},
  year = {2024},
  doi = {10.18653/v1/2024.acl-long.511},
  url = {https://aclanthology.org/2024.acl-long.511/},
  note = {Accessed 2026-10-19}
}

@inproceedings{panickssery2024selfpreference,
  author = {Panickssery, Arjun and Bowman, Samuel R. and Feng, Shi},
  title = {LLM Evaluators Recognize and Favor Their Own Generations},
  booktitle = {Advances in Neural Information Processing Systems},
  volume = {37},
  year = {2024},
  doi = {10.52202/079017-2197},
  eprint = {2404.13076},
  archivePrefix = {arXiv},
  url = {https://proceedings.neurips.cc/paper_files/paper/2024/hash/7f1f0218e45f5414c79c0679633e47bc-Abstract-Conference.html},
  note = {Accessed 2026-10-19}
}

@inproceedings{pattnayak2026reproevalcard,
  author = {Pattnayak, Priyaranjan and Bhatia, Apoorv},
  title = {ReproEvalCard: A Reporting Standard for Reproducible Evaluation of LLM Pipelines},
  booktitle = {Proceedings of the 64th Annual Meeting of the Association for Computational Linguistics (Volume 2: Short Papers)},
  pages = {238--249},
  year = {2026},
  doi = {10.18653/v1/2026.acl-short.22},
  url = {https://aclanthology.org/2026.acl-short.22/},
  note = {Accessed 2026-10-19}
}

@misc{lebo2013provo,
  author = {Lebo, Timothy and Sahoo, Satya and McGuinness, Deborah and Belhajjame, Khalid and Cheney, James and Corsar, David and Garijo, Daniel and Soiland-Reyes, Stian and Zednik, Stephan and Zhao, Jun},
  title = {PROV-O: The PROV Ontology},
  howpublished = {W3C Recommendation},
  year = {2013},
  url = {https://www.w3.org/TR/prov-o/},
  note = {30 April 2013; accessed 2026-10-19}
}

@article{soilandreyes2022rocrate,
  author = {Soiland-Reyes, Stian and Sefton, Peter and Crosas, Merc{\`e} and Castro, Leyla Jael and Coppens, Frederik and Fern{\'a}ndez, Jos{\'e} M. and Garijo, Daniel and Gr{\"u}ning, Bj{\"o}rn and La Rosa, Marco and Leo, Simone and {\'O} Carrag{\'a}in, Eoghan and Portier, Marc and Trisovic, Ana and {RO-Crate Community} and Groth, Paul and Goble, Carole},
  title = {Packaging research artefacts with RO-Crate},
  journal = {Data Science},
  volume = {5},
  number = {2},
  pages = {97--138},
  year = {2022},
  doi = {10.3233/DS-210053},
  url = {https://doi.org/10.3233/DS-210053},
  note = {Accessed 2026-10-19}
}

@article{leo2024workflowrunrocrate,
  author = {Leo, Simone and Crusoe, Michael R. and Rodr{\'i}guez-Navas, Laura and Sirvent, Ra{\"u}l and Kanitz, Alexander and De Geest, Paul and Wittner, Rudolf and Pireddu, Luca and Garijo, Daniel and Fern{\'a}ndez, Jos{\'e} M. and Colonnelli, Iacopo and Gallo, Matej and Ohta, Tazro and Suetake, Hirotaka and Capella-Gutierrez, Salvador and de Wit, Renske and Kinoshita, Bruno P. and Soiland-Reyes, Stian},
  title = {Recording provenance of workflow runs with RO-Crate},
  journal = {PLOS ONE},
  volume = {19},
  pages = {e0309210},
  year = {2024},
  doi = {10.1371/journal.pone.0309210},
  eprint = {2312.07852},
  archivePrefix = {arXiv},
  url = {https://doi.org/10.1371/journal.pone.0309210},
  note = {Accessed 2026-10-19}
}

@article{tudorache2013webprotege,
  author = {Tudorache, Tania and Nyulas, Csongor and Noy, Natalya F. and Musen, Mark A.},
  title = {WebProt{\'e}g{\'e}: A Collaborative Ontology Editor and Knowledge Acquisition Tool for the Web},
  journal = {Semantic Web},
  volume = {4},
  number = {1},
  pages = {89--99},
  year = {2013},
  doi = {10.3233/SW-2012-0057},
  url = {https://doi.org/10.3233/SW-2012-0057},
  note = {Accessed 2026-10-19}
}

@misc{eu2016gdpr,
  author = {{European Parliament and Council of the European Union}},
  title = {Regulation (EU) 2016/679 (General Data Protection Regulation)},
  year = {2016},
  url = {https://eur-lex.europa.eu/eli/reg/2016/679/oj},
  note = {Accessed 2026-10-19}
}

@misc{edpb2020consent,
  author = {{European Data Protection Board}},
  title = {Guidelines 05/2020 on consent under Regulation 2016/679},
  year = {2020},
  url = {https://www.edpb.europa.eu/documents/guideline/guidelines-052020-on-consent-under-regulation-2016679_en},
  note = {Accessed 2026-10-19}
}

@misc{edpb2026research,
  author = {{European Data Protection Board}},
  title = {Guidelines 1/2026 on processing of personal data for scientific research purposes},
  year = {2026},
  url = {https://www.edpb.europa.eu/public-consultations/guidelines-12026-on-processing-of-personal-data-for-scientific-research_en},
  note = {Adopted version for public consultation, 15 April 2026; accessed 2026-10-19}
}

@misc{wp292017work,
  author = {{Article 29 Data Protection Working Party}},
  title = {Opinion 2/2017 on data processing at work -- WP249},
  year = {2017},
  url = {https://ec.europa.eu/newsroom/article29/item-detail.cfm?item_id=610169},
  note = {Accessed 2026-10-19}
}

@misc{edps2020research,
  author = {{European Data Protection Supervisor}},
  title = {A Preliminary Opinion on data protection and scientific research},
  year = {2020},
  url = {https://www.edps.europa.eu/sites/default/files/publication/20-01-06_opinion_research_en.pdf},
  note = {6 January 2020; accessed 2026-10-19}
}
```