# Verbraucher-Abonnements als Backend für lokale Agenten und Team-Chats: Claude, ChatGPT/Codex, Gemini und KISSKI/GWDG

## Executive Summary

**Stand: 20. Oktober 2026, Deutschland/EWR.** Maßgeblich sind die an diesem Tag veröffentlichten offiziellen Produktdokumentationen, Nutzungsbedingungen und Policies der jeweiligen Anbieter. „Programmatisch“ wird hier eng verstanden: Ein lokales Programm steuert das Modell über einen ausdrücklich vorgesehenen CLI-, SDK-, Agent- oder API-Pfad. Ein **Shared-Team-Chat** bedeutet dagegen, dass mehrere andere Personen eigenständig Nachrichten an eine Anwendung senden und deren Prompts automatisiert über die Berechtigung beziehungsweise das Abonnement einer einzelnen Person an den Modellanbieter weitergereicht werden.

Die Kernaussage ist deutlich:

| Angebot | Consumer-Abo für eigene lokale Automatisierung | Ein Consumer-Abo als Backend für Prompts anderer Teammitglieder | Sauberer Weg für einen Team-Chat |
|---|---|---|---|
| **Anthropic Claude Pro/Max + Claude Code** | **Ja, eingeschränkt.** Anthropic nennt ausdrücklich „ordinary, individual usage of Claude Code and the Agent SDK“ für Pro/Max. | **Nein.** Anthropic verbietet ausdrücklich, Free-/Pro-/Max-Credentials zu verwenden, um Requests „on behalf of“ anderer Nutzer zu routen; bei eingebettetem Claude Code muss grundsätzlich jeder Endnutzer mit eigenen Credentials authentifizieren. ([Anthropic Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance), Abruf 20.10.2026.) citeturn17view2 | Anthropic API/Console-Key beziehungsweise kommerziell vereinbarte Organisationslösung; bei bereitgestelltem Claude Code eigener Login jedes Endnutzers. |
| **OpenAI ChatGPT Plus/Pro + Codex** | **Ja.** `Codex CLI` unterstützt „Sign in with ChatGPT“, der `Codex SDK` ist ausdrücklich zur programmatischen Steuerung lokaler Codex-Agenten bestimmt; zusätzlich gibt es „Sign in with ChatGPT“ mit ausdrücklicher Planfreigabe für geeignete lokale/OSS-Anwendungen. ([Codex Authentication](https://developers.openai.com/codex/auth), [Codex SDK](https://developers.openai.com/codex/codex-sdk), [Sign in with ChatGPT](https://developers.openai.com/siwc/token-sharing-open-source), jeweils Abruf 20.10.2026.) citeturn23search5turn21view2turn23search0 | **Nicht als Ein-Personen-Plan für einen autonomen Mehrnutzer-Gateway freigegeben.** Die EU-Verbraucherbedingungen verbieten, das eigene Konto „available to anyone else“ zu machen. **[Inference]** Ein Bot, der unabhängig eingehende Team-Prompts über genau dieses Plus-/Pro-Konto abrechnet, fällt sehr wahrscheinlich darunter; OpenAI dokumentiert hierfür keine Consumer-Ausnahme. ([Europe Terms](https://openai.com/policies/eu-terms-of-use/), Abruf 20.10.2026.) citeturn21view3 | Platform API als „Customer Application“ mit End Users; alternativ Business/Enterprise mit passenden Codex Access Tokens/Service-Identitäten für Organisations-Automation. |
| **Google AI Pro/Ultra + Antigravity** | **Ja, aber nur in Googles vorgesehenen Consumer-Surfaces.** `Antigravity CLI` kann headless für direkte Scripts/CI laufen; persönliche Free/Pro/Ultra-Accounts authentifizieren per OAuth. | **Nein für das beschriebene Wrapping.** Google sagt ausdrücklich, dass Drittsoftware zum Zugriff auf Antigravity gegen die Terms verstößt und dass das Einbetten von `agy -p` in Drittanwendungen unter Consumer-Plänen nicht unterstützt wird. ([Antigravity FAQ](https://antigravity.google/docs/faq/), Abruf 20.10.2026.) citeturn17view3 | Gemini API beziehungsweise Gemini Enterprise/Google Cloud. Die Gemini-API-Bedingungen erlauben ausdrücklich API Clients für Nutzer; im EWR müssen solche API Clients Paid Services verwenden. ([Gemini API Terms](https://ai.google.dev/gemini-api/terms), Abruf 20.10.2026.) citeturn23search2 |
| **KISSKI/GWDG Chat AI / SAIA API** | Kein klassisches Consumer-Abo; es handelt sich um einen akademischen beziehungsweise projektbezogenen Dienst mit AcademicID/API-Freischaltung. Die API ist ausdrücklich für Code und Python-Skripte vorgesehen. | **Nicht ausdrücklich als „ein persönlicher Key für die gesamte Gruppe“ freigegeben.** GWDG sagt unmissverständlich: „DO NOT share your API key with other users!“ Ein serverseitig geheim gehaltener Projekt-Bot ist davon nicht wörtlich erfasst, aber eine allgemeine Multi-User-Freigabe für den persönlichen SAIA-Key ist nicht dokumentiert. ([SAIA](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html), Abruf 20.10.2026.) citeturn16search2 | Projekt/Forschungsgruppe im Buchungsantrag transparent angeben und Freigabe einholen; für institutionelle kommerzielle Modellangebote dokumentiert GWDG zusätzlich ausdrücklich Delegation und Multi-Tenancy auf Personen und Projekte. ([Commercial Models](https://docs.hpc.gwdg.de/services/ai-services/commercial-models/index.html), Abruf 20.10.2026.) citeturn23search1 |

Der entscheidende Unterschied ist also **nicht, ob der Prozess auf dem Rechner des Abonnenten läuft**. Lokale Ausführung macht aus fremden Endnutzern nicht automatisch den Abonnenten. Bei Anthropic ist diese Trennung ausdrücklich geregelt; bei Google ist ein Consumer-Wrapper ausdrücklich ausgeschlossen; bei OpenAI ergibt sich die Grenze aus der Individual-Account-Regel und den separat vorgesehenen End-User-/API-Mechanismen. ([Anthropic Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance), [OpenAI Europe Terms](https://openai.com/policies/eu-terms-of-use/), [Google Antigravity FAQ](https://antigravity.google/docs/faq/), jeweils Abruf 20.10.2026.) citeturn17view2turn21view3turn17view3

Ebenso wichtig: **Agent Client Protocol (ACP), Model Context Protocol (MCP), ein SDK und ein API-Key sind rechtlich keine austauschbaren Konzepte.** Eine technische Adapter-Schicht kann nicht die Nutzungsrechte des darunterliegenden Accounts erweitern. In den untersuchten aktuellen Provider-Dokumenten findet sich insbesondere **keine allgemeine Aussage „ACP erlaubt Consumer-Abos als Mehrnutzer-Backend“**. Wo ACP nicht ausdrücklich dokumentiert ist, ist sein Status deshalb unten als **„nicht spezifiziert“** gekennzeichnet.

```mermaid
flowchart TD
    A[Prompt] --> B{Wer ist der eigentliche Nutzer?}
    B -->|Abonnent selbst| C{Offizielle lokale Schnittstelle?}
    C -->|Claude Code / Codex / Antigravity| D[Consumer-Plan kann je nach Anbieter zulässig sein]
    C -->|Eigenes API-Programm| E[API-Key / Enterprise-Pfad prüfen]

    B -->|Andere Teammitglieder senden selbständig Prompts| F{Ein persönliches Abo vermittelt?}
    F -->|Claude Pro/Max| G[Nein: keine Vermittlung für Endnutzer]
    F -->|ChatGPT Plus/Pro| H[Keine Consumer-Freigabe; Account darf nicht anderen verfügbar gemacht werden]
    F -->|Google AI Pro/Ultra| I[Nein für Third-Party Wrapper unter Consumer-Plänen]

    B -->|Organisations-/Projektanwendung| J[API oder kommerzielle Organisationsidentität]
    J --> K[Endnutzer / Rollen / Quoten / Datenschutz sauber zuordnen]
```

## Vergleich nach Plan, Schnittstelle und Mehrnutzer-Nutzung

### Gesamtmatrix

„Ja“ bedeutet hier eine **positive Grundlage in aktueller offizieller Dokumentation**. „Nein“ bedeutet eine ausdrückliche Einschränkung. „Nicht spezifiziert“ bedeutet, dass in den ausgewerteten offiziellen Quellen keine hinreichend konkrete Aussage zum betreffenden Sonderfall veröffentlicht ist.

| Anbieter / Plan | Programmatischer Zugriff über ACP / SDK / CLI | Dürfen andere Personen einen lokalen Shared Chat bedienen, der diesen einen Zugang nutzt? | Wesentliche Bedingungen | Explizite Zustimmung / Anwesenheit des Kontoinhabers |
|---|---|---|---|---|
| **Anthropic Claude Pro / Max** | **Ja für eigene individuelle Nutzung:** `Claude Code`, `Agent SDK`; Anthropic sagt, die Pro-/Max-Limits gingen von „ordinary, individual usage of Claude Code and the Agent SDK“ aus. **Generisches ACP: nicht spezifiziert.** ([Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance), Abruf 20.10.2026.) citeturn17view2 | **Nein, sobald das Programm Claude für andere Endnutzer vermittelt.** Free-/Pro-/Max-Credentials dürfen nicht verwendet werden, um Requests „on behalf of their users“ zu routen. ([gleiche Quelle](https://code.claude.com/docs/en/legal-and-compliance), Abruf 20.10.2026.) citeturn17view2 | Drittentwickler sollen für Produkte/Dienste mit Claude-Funktionen, ausdrücklich einschließlich `Agent SDK`, API-Key-Authentifizierung verwenden. Claude.ai-Credentials oder Session Tokens dürfen nicht gesammelt, gespeichert oder vermittelt werden. ([gleiche Quelle](https://code.claude.com/docs/en/legal-and-compliance), Abruf 20.10.2026.) citeturn17view2 | OAuth/Account-Login ist für Consumer-Nutzung erforderlich. Eine laufende physische Anwesenheit wird nicht verlangt; **Anwesenheit heilt die Mehrnutzer-Einschränkung aber nicht**. Letzteres folgt unmittelbar daraus, dass Anthropic auf die Endnutzeridentität abstellt, nicht auf den Standort des Rechners. **[Inference]** citeturn17view2 |
| **Anthropic Team / Enterprise** | Native Nutzung von Claude Code mit Organisationskonto; für Produkt-/Service-Integration empfiehlt/fordert die Dokumentation weiterhin API-Key beziehungsweise unterstützten Cloud Provider. ([Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance), Abruf 20.10.2026.) citeturn17view2 | Nicht als gemeinsam genutzter persönlicher Seat: Beim Anbieten von Claude Code in einem Produkt muss **jeder End User mit eigenem API-Key, eigener Claude-Subscription oder Provider-Credential authentifizieren**. ([gleiche Quelle](https://code.claude.com/docs/en/legal-and-compliance), Abruf 20.10.2026.) citeturn17view2 | Authentifizierung und Abrechnung müssen dem Endnutzer beziehungsweise dem zulässigen kommerziellen Credential-Modell zugeordnet bleiben. | Keine per-request Anwesenheit dokumentiert; Organisations- und Zugangsregeln bleiben maßgeblich. |
| **Anthropic API / Console / Cloud Provider** | **Ja.** Dies ist der von Anthropic vorgesehene Entwicklerpfad für eigene Produkte und Services. ([Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance), Abruf 20.10.2026.) citeturn17view2 | **Grundsätzlich der richtige Pfad** für intern programmatische Anwendungen. Anthropic erlaubt Kunden, eigene API-Keys für eigene autorisierte Nutzer in Entwicklungsumgebungen, Secret Managern oder Images zu verwalten, sofern die Nutzung dem Key-Inhaber berechnet und nicht unzulässig weiterverkauft/vermittelt wird. ([gleiche Quelle](https://code.claude.com/docs/en/legal-and-compliance), Abruf 20.10.2026.) citeturn17view2 | Commercial Terms und ggf. Cloud-Provider-Vertrag. | Keine interaktive Anwesenheit des Key-Inhabers erforderlich; Secret-Management statt Account-Sharing. |
| **OpenAI ChatGPT Plus / Pro** | **Ja für Codex.** `Codex CLI` unterstützt „Sign in with ChatGPT for subscription access“. Der `Codex SDK` ist ausdrücklich zur programmatischen Kontrolle lokaler Codex-Agenten gedacht. Zusätzlich kann eine berechtigte lokale/OSS-App mit „Sign in with ChatGPT“ nach OAuth-Zustimmung Plan-Nutzung erhalten. ([Authentication](https://developers.openai.com/codex/auth), [Codex SDK](https://developers.openai.com/codex/codex-sdk), [SIwC](https://developers.openai.com/siwc/token-sharing-open-source), Abruf 20.10.2026.) citeturn23search5turn21view2turn23search0 | **Kein positiver Mehrnutzer-Tatbestand. [Inference] Wahrscheinlich nein** für einen Chat-Bot, den andere selbständig bedienen: EU Terms verbieten, Account-Credentials zu teilen oder das Konto „available to anyone else“ zu machen. ([Europe Terms](https://openai.com/policies/eu-terms-of-use/), Abruf 20.10.2026.) citeturn21view3 | Das offizielle Consumer-Automationsmodell bleibt auf den authentifizierten Nutzer bezogen. Für „Sign in with ChatGPT“ wird ein `client_id` an Nutzer und Workspace gebunden; die App erhält nur bei erteilter Permission Plan-Nutzung. ([SIwC Overview](https://developers.openai.com/siwc/token-sharing-open-source), Abruf 20.10.2026.) citeturn23search0 | Bei SIwC **explizite OAuth-Zustimmung erforderlich**. Fehlt `chatgpt.tokens.use.direct`, darf die App nicht mit dem Plan inferieren. Danach ist keine Anwesenheit pro Request vorgesehen. ([Errors and recovery](https://developers.openai.com/siwc/token-sharing-open-source/errors-and-recovery), Abruf 20.10.2026.) citeturn23search3 |
| **OpenAI ChatGPT Business / Enterprise** | **Ja.** Zusätzlich zu normalen Logins gibt es `Codex access tokens` für nicht-interaktive lokale Workflows; derzeit Business und Enterprise. ([Access tokens](https://developers.openai.com/codex/enterprise/access-tokens), Abruf 20.10.2026.) citeturn21view1 | Für Team-Automation gibt es passendere Organisationsmechanismen, aber ein persönlicher Member-Token ist weiterhin eine konkrete Workspace-Identität; OpenAI warnt vor „shared identities“. ([gleiche Quelle](https://developers.openai.com/codex/enterprise/access-tokens), Abruf 20.10.2026.) citeturn21view1 | Admin muss lokale Codex-Nutzung und Token-Erstellung erlauben. OpenAI nennt `codex exec`, lokale Scripts und `app-server`-Automation als Einsatzfälle. ([gleiche Quelle](https://developers.openai.com/codex/enterprise/access-tokens), Abruf 20.10.2026.) citeturn21view1 | Nach Token-Ausstellung keine per-request Anwesenheit. Token repräsentiert aber weiterhin den Ersteller beziehungsweise eine dafür eingerichtete Workspace-Identität. |
| **OpenAI Platform API** | **Ja.** | **Ja, ausdrücklich.** Die Services Agreement räumt dem Kunden das Recht ein, die API in „Customer Applications“ zu integrieren und diese „End Users“ bereitzustellen. ([OpenAI Services Agreement](https://openai.com/policies/services-agreement/), Abruf 20.10.2026.) citeturn22search0 | Login-Credentials dürfen nicht zwischen Nutzern geteilt werden; End-User-Accounts sind personenbezogen. Der Kunde muss erforderliche End-User-Einwilligungen einholen. ([gleiche Quelle](https://openai.com/policies/services-agreement/), Abruf 20.10.2026.) citeturn22search0 | Keine Anwesenheit eines menschlichen Key-Inhabers erforderlich. Notwendige Endnutzer-Einwilligungen bleiben erforderlich. |
| **Google AI Free / Pro / Ultra via Antigravity** | **Ja für offizielle Antigravity-Surfaces:** persönliche OAuth-Authentifizierung; `agy -p` ist für direkte Scripts und CI vorgesehen. **Generisches ACP / Einbettung in Drittanwendung: nein beziehungsweise nicht freigegeben.** ([Authenticate](https://antigravity.google/docs/install/), [FAQ](https://antigravity.google/docs/faq/), Abruf 20.10.2026.) citeturn20view3turn17view3 | **Nein für den beschriebenen Drittanwendungs-Wrapper.** Google erklärt, Drittsoftware zum Zugriff auf Antigravity verletze die Terms; `agy` innerhalb von Dritt-Agenten oder Anwendungen zu wrappen sei unter Consumer Plans nicht unterstützt. ([FAQ](https://antigravity.google/docs/faq/), Abruf 20.10.2026.) citeturn17view3 | Offizielle App/CLI/IDE-Surfaces statt Credential-Reuse durch Drittsoftware. | Initial OAuth. Danach kann `agy` über gespeicherte Keyring-Tokens „silently“ authentifizieren; keine per-request Anwesenheit. ([Authenticate](https://antigravity.google/docs/install/), Abruf 20.10.2026.) citeturn20view3 |
| **Google Antigravity SDK** | **Ja, aber die dokumentierten programmatischen Auth-Methoden sind Gemini API Key oder Gemini Enterprise/Vertex AI.** Das SDK heißt `google-antigravity`, Python 3.10+. ([Authenticate](https://antigravity.google/docs/install/), [SDK Overview](https://antigravity.google/docs/sdk/overview/), Abruf 20.10.2026.) citeturn20view0turn19search0 | Mit API-/Enterprise-Identität nach deren Regeln; **nicht** als Umgehung des Consumer-Wrapper-Verbots. ([Antigravity FAQ](https://antigravity.google/docs/faq/), Abruf 20.10.2026.) citeturn17view3 | SDK-Quickstart verwendet `GEMINI_API_KEY`; Enterprise verwendet Vertex/GCP. ([SDK Overview](https://antigravity.google/docs/sdk/overview/), Abruf 20.10.2026.) citeturn19search0 | API-Key/ADC: keine menschliche Präsenz pro Request. |
| **Gemini Enterprise / Google Cloud** | **Ja.** Antigravity unterstützt Business Account, GCP-Projekt, WIF und ADC für automatisierte/headless Workflows. ([Authenticate](https://antigravity.google/docs/install/), [Enterprise](https://antigravity.google/docs/enterprise/), Abruf 20.10.2026.) citeturn18search0turn15search15 | Für Organisationen vorgesehener Pfad; konkrete Seats/Rollen müssen eingehalten werden. | Unter Google Cloud Terms; Projektauthentifizierung und organisatorische Governance. ([Plans](https://antigravity.google/docs/plans/), Abruf 20.10.2026.) citeturn18search4 | ADC/WIF erlaubt headless Betrieb ohne per-request Login. |
| **Gemini API** | **Ja.** | **Ja.** Die aktuellen Gemini API Additional Terms sprechen ausdrücklich davon, „API Clients“ Nutzern verfügbar zu machen. Im EWR/Schweiz/UK dürfen dafür nur **Paid Services** verwendet werden. ([Gemini API Terms](https://ai.google.dev/gemini-api/terms), Abruf 20.10.2026.) citeturn23search2 | Developer-/Business-Produkt, ausdrücklich „not for consumer use“; regionale und Paid-Service-Regeln beachten. ([gleiche Quelle](https://ai.google.dev/gemini-api/terms), Abruf 20.10.2026.) citeturn23search2 | Keine Kontoinhaber-Anwesenheit pro Request. |
| **KISSKI/GWDG SAIA API** | **Ja.** OpenAI-kompatible API; `curl`, Python und der `OpenAI`-Client werden offiziell dokumentiert. ([SAIA](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html), Abruf 20.10.2026.) citeturn16search2 | **Unklar für einen persönlichen Key als Mehrnutzer-Backend.** Der Key darf ausdrücklich nicht mit anderen Nutzern geteilt werden. Ein serverseitig verborgenes Projekt-Credential ist in dieser speziellen Dokumentation nicht ausdrücklich als Multi-User-Anwendung genehmigt. | API-Zugang wird beantragt; Formular verlangt Credentials und „intentions with the API key“. AcademicID und aktuelle Quoten gelten. ([SAIA](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html), [KISSKI Chat AI](https://kisski.gwdg.de/en/leistungen/2-02-llm-service/), Abruf 20.10.2026.) citeturn16search2turn17view0 | Keine per-request Anwesenheit dokumentiert. Der Antrag selbst und die Nutzungsbedingungen müssen durch die antragstellende Seite akzeptiert werden. ([KISSKI FAQ](https://kisski.gwdg.de/leistungen/faq/), Abruf 20.10.2026.) citeturn17view1 |

### Was „auf dem Rechner des Abonnenten“ rechtlich verändert

Technisch kann die gesamte Vermittlungssoftware lokal laufen. Für die entscheidenden Provider-Regeln ist das jedoch nur teilweise relevant. Anthropic stellt ausdrücklich darauf ab, **wer der Endnutzer ist** und wessen Credentials verwendet werden; der Anbieter erlaubt sogar, dass eine Plattform die unveränderte Claude-Code-Binary hostet, verlangt dann aber weiterhin eine eigene Authentifizierung des Endnutzers. ([Anthropic Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance), Abruf 20.10.2026.) citeturn17view2

OpenAI erlaubt zwar ausdrücklich lokale Anwendungen, Self-hosted VMs sowie programmatische Codex-Workflows; bei der Consumer-Plan-Freigabe bleibt das OAuth-Client-Objekt jedoch an **den authentifizierten Nutzer und dessen Workspace** gebunden. ([Sign in with ChatGPT](https://developers.openai.com/siwc/token-sharing-open-source), Abruf 20.10.2026.) citeturn23search0 **[Inference]** Ein lokaler Mattermost-/Matrix-/Slack-artiger Gateway wird daher nicht allein dadurch zu „persönlicher Verwendung“, dass dessen Prozess im Home-Verzeichnis des Plus-/Pro-Inhabers läuft.

Google ist noch deutlicher: Headless Consumer-Nutzung von `agy -p` ist für **direktes Scripting und CI** vorgesehen, aber das Wrapping dieses Befehls in eine Drittanwendung oder einen Dritt-Agenten wird unter Consumer-Plänen ausdrücklich nicht unterstützt. ([Antigravity FAQ](https://antigravity.google/docs/faq/), Abruf 20.10.2026.) citeturn17view3

## Anthropic Claude: Pro/Max, Claude Code und Agent SDK

Anthropics aktuelle Dokumentation liefert für die Fragestellung die klarste Trennlinie aller drei kommerziellen Anbieter.

Erstens ist die Nutzung eines Consumer-Abos mit **`Claude Code`** selbst ausdrücklich vorgesehen. Die Legal-and-Compliance-Seite bezeichnet OAuth als Authentifizierungsart für Käufer von Free-, Pro-, Max-, Team- und Enterprise-Plänen und sagt ausdrücklich, die beworbenen Pro-/Max-Nutzungslimits gingen von „ordinary, individual usage of Claude Code and the Agent SDK“ aus. ([Anthropic, Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance), Abruf 20.10.2026.) citeturn17view2

Damit lässt sich die Frage **„Darf ich mein eigenes Pro/Max-Abo programmatisch für meine eigenen Aufgaben ansteuern?“** mit **ja** beantworten, jedenfalls soweit dies gewöhnliche individuelle Nutzung von `Claude Code` beziehungsweise `Agent SDK` bleibt. Auch die Dokumentation nennt bei `claude -p` sowie Agent-SDK-Verwendung nicht-interaktive Ausführungsmöglichkeiten. ([Claude Code Skills](https://code.claude.com/docs/de/skills), Abruf 20.10.2026.) citeturn14search5

Die Grenze folgt unmittelbar danach. Anthropic schreibt für Entwickler von Produkten oder Diensten, die Claude-Funktionen verwenden, ausdrücklich einschließlich des **`Agent SDK`**, dass sie **API-Key-Authentifizierung über Claude Console oder einen unterstützten Cloud Provider verwenden sollen**. Insbesondere darf ein Drittentwickler **keinen Claude.ai-Login in seiner eigenen Anwendung anbieten und keine Requests über Free-, Pro- oder Max-Credentials im Namen seiner Nutzer routen**. Claude.ai-Credentials und Session Tokens dürfen nicht gesammelt, gespeichert oder vermittelt werden. ([Anthropic, Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance), Abruf 20.10.2026.) citeturn17view2

Noch expliziter ist Anthropic beim Bereitstellen von Claude Code innerhalb eines fremden Produkts. Das Unternehmen erlaubt unter Commercial Terms, die **unveränderte Claude-Code-Binary** in einer Plattform laufen zu lassen, verlangt jedoch, dass **jeder Endnutzer selbst** mit eigenem Anthropic-API-Key, eigenen Claude-Subscription-Credentials oder eigenen Credentials eines unterstützten Inference Providers authentifiziert. Kunden dürfen Claude-Nutzung nicht für ihre Endnutzer bezahlen, weiterverkaufen oder „intermediate“. ([Anthropic, Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance), Abruf 20.10.2026.) citeturn17view2

Für das konkrete Szenario ergibt sich deshalb:

> **Andere Teammitglieder → lokaler Team-Chat → Agent SDK/Claude Code → Pro/Max-OAuth des Maschinenbesitzers** ist gerade der Fall, den Anthropic mit der Regel gegen das Routing über Pro-/Max-Credentials „on behalf of their users“ ausschließt. ([Anthropic, Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance), Abruf 20.10.2026.) citeturn17view2

Das gilt auch dann, wenn kein Teammitglied das Passwort kennt und alle Tokens technisch ausschließlich auf der Maschine des Abonnenten liegen. **[Inference]** Der verbotene Sachverhalt ist hier die Vermittlung der Claude-Nutzung für andere Endnutzer, nicht nur das Offenlegen des Passworts; diese Auslegung folgt direkt aus der separaten „route requests … on behalf of their users“-Formulierung. citeturn17view2

Für **Team/Enterprise** ändert sich die Governance, aber nicht in dem Sinn, dass plötzlich zehn Personen denselben Seat über einen Bot konsumieren dürfen. Anthropic stellt beim eingebetteten Claude Code weiterhin auf die eigene Authentifizierung jedes Endnutzers ab. Für einen echten internen Mehrnutzer-Service ist daher die **API-/Commercial-Schicht** die belastbarere Architektur. Anthropic erlaubt einem Kunden ausdrücklich, eigene API-Keys beziehungsweise Cloud-Provider-Credentials etwa in Secret Managern oder Machine Images für seine autorisierten Nutzer zu verwalten, solange die Nutzung ordnungsgemäß dem Credential-Inhaber berechnet und nicht unzulässig weitervermittelt wird. ([Anthropic, Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance), Abruf 20.10.2026.) citeturn17view2

Zum **Agent Client Protocol** selbst enthält die ausgewertete aktuelle Anthropic-Dokumentation keine allgemeine Lizenzzusage. Deshalb ist die richtige Bewertung nicht „ACP = erlaubt“ oder „ACP = verboten“, sondern: **Das zugrunde liegende Authentifizierungs- und Endnutzer-Modell entscheidet.** **[Inference]** Ein lokaler ACP-Adapter, der nur die persönliche Sitzung des tatsächlichen Pro-/Max-Inhabers steuert und weder dessen Credentials vermittelt noch fremde Endnutzer bedient, ist materiell näher an der dokumentierten individuellen Agent-SDK-/Claude-Code-Nutzung. Sobald er Team-Prompts autonom vermittelt, greift dagegen die ausdrückliche Restriktion. ([Anthropic Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance), Abruf 20.10.2026.) citeturn17view2

Eine weitere wichtige Plantrennung: Claude Pro ist ein Consumer-Plan; API-Nutzung über Console ist grundsätzlich ein separates Produkt. Anthropic dokumentiert für Consumer-Nutzung und kommerzielle Nutzung außerdem unterschiedliche Datenregime; Free/Pro/Max werden als Consumer, Team/Enterprise/API als kommerziell behandelt. ([Claude Code Data Usage](https://code.claude.com/docs/en/data-usage), Abruf 20.10.2026.) citeturn14search3 Auch wenn Max beziehungsweise bestimmte andere Pläne inzwischen API-Guthaben enthalten können, macht dies den Claude.ai-OAuth-Token nicht zu einem allgemeinen API-Credential; die Legal-and-Compliance-Regeln trennen beide Authentifizierungswege weiterhin. ([Anthropic Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance), Abruf 20.10.2026.) citeturn17view2

**Ergebnis Anthropic:** persönlicher programmatischer Agent **ja**; persönliches Pro-/Max-Abo als automatischer Team-Bot **nein**; für einen Team-Bot **API/commercial credentials** oder eigene Endnutzer-Logins verwenden.

## OpenAI ChatGPT und Codex: Consumer-Automation ja, Mehrnutzer-Proxy nicht gleichbedeutend

Bei OpenAI muss man 2026 mindestens vier Authentifizierungsmodelle auseinanderhalten: normalen ChatGPT-Login, Codex-Login mit ChatGPT, die neue explizite **„ChatGPT plan usage“** via „Sign in with ChatGPT“, und Platform-API-Credentials.

### Plus/Pro mit `Codex CLI`

Die aktuelle Codex-Authentifizierungsdokumentation unterscheidet ausdrücklich:

> `Sign in with ChatGPT for subscription access`  
> `Sign in with an API key for usage-based access`

und nennt `Codex CLI`, Desktop App sowie IDE Extension als lokale Clients, die beide Varianten unterstützen. Für die CLI wird `codex login` dokumentiert; die API-Key-Variante verwendet `codex login --with-api-key`. ([OpenAI, Codex Authentication](https://developers.openai.com/codex/auth), Abruf 20.10.2026.) citeturn14search1turn23search5

Dass damit echte Automation möglich ist, ist ebenfalls nicht zweifelhaft. OpenAI dokumentiert sogar einen erweiterten Ansatz, bei dem ein nach `codex login` erzeugtes `auth.json` auf **vertrauenswürdiger privater CI/CD-Infrastruktur** persistiert wird und Codex selbst Tokens erneuert. OpenAI sagt zugleich, der grundsätzlich bevorzugte Authentifizierungsweg für Automation sei ein API-Key. Der ChatGPT-basierte Weg soll nur eingesetzt werden, wenn der Workflow ausdrücklich **als das betreffende Codex-Konto** laufen muss; pro `auth.json` soll nur eine Maschine oder serialisierte Jobfolge arbeiten. ([OpenAI, Maintain Codex account auth in CI/CD](https://developers.openai.com/codex/auth/ci-cd-auth), Abruf 20.10.2026.) citeturn21view0

Damit ist **„Consumer-Abo darf nie automatisiert werden“** spätestens 2026 eindeutig falsch. OpenAI dokumentiert selbst nicht-interaktive Codex-Automation mit ChatGPT-managed Auth; es empfiehlt dafür lediglich je nach Anwendungsfall andere Credential-Typen. ([gleiche Quelle](https://developers.openai.com/codex/auth/ci-cd-auth), Abruf 20.10.2026.) citeturn21view0

### `Codex SDK` und `Codex app-server`

OpenAI bezeichnet den **`Codex SDK`** ausdrücklich als Möglichkeit, „local Codex agents“ programmatisch zu kontrollieren. Genannte Anwendungsfälle sind CI/CD, eigene Agenten, interne Tools/Workflows und Integration von Codex in die eigene Anwendung. Die TypeScript-Bibliothek heißt `@openai/codex-sdk`; außerdem gibt es das Python-Paket `openai-codex`, das den lokalen Codex `app-server` per JSON-RPC steuert. ([OpenAI, Codex SDK](https://developers.openai.com/codex/codex-sdk), Abruf 20.10.2026.) citeturn21view2

Die ältere Integration `codex mcp-server` und die standalone Binary `codex-mcp-server` sind inzwischen **entfernt**; OpenAI verweist für Integrationen auf den **Codex app server**. Dieser verwendet ein eigenes JSON-RPC-Protokoll und ist ausdrücklich **kein MCP-Server** und kein Drop-in-Ersatz für einen MCP-Client. ([OpenAI, Codex MCP server removal](https://developers.openai.com/codex/mcp-server), Abruf 20.10.2026.) citeturn14search16

Für **ACP** dokumentiert OpenAI auf diesen Seiten keine eigene normative Consumer-Regel. Ein ACP-Frontend wäre daher lediglich eine zusätzliche Client-Schicht über den tatsächlich unterstützten Mechanismen. **[Inference]** Für den persönlichen Nutzer kann eine solche Schicht technisch/rechtlich auf einem legitim authentifizierten lokalen Codex-Workflow aufsetzen; daraus folgt aber keine Berechtigung, das eigene Consumer-Abo mehreren unabhängigen Endnutzern zur Verfügung zu stellen. Diese Grenze folgt aus den EU Terms. ([Europe Terms](https://openai.com/policies/eu-terms-of-use/), Abruf 20.10.2026.) citeturn21view3

### „Sign in with ChatGPT“ macht die Consumer-Nutzung programmatischer, aber nutzergebunden

Besonders relevant für Ende 2026 ist OpenAIs neuer Mechanismus **„ChatGPT plan usage“**. OpenAI erlaubt geeigneten Open-Source- beziehungsweise lokal gehosteten Anwendungen, während „Sign in with ChatGPT“ die Permission anzufordern, den ChatGPT-Plan des **authentifizierten Nutzers** für geeignete Responses-API-Anfragen zu verwenden. Dies gewährt keinen Zugriff auf dessen ChatGPT-Konversationen. Die Registrierung wird an den authentifizierten Nutzer und den gewählten Workspace gebunden. ([OpenAI, Sign in with ChatGPT – Overview](https://developers.openai.com/siwc/token-sharing-open-source), Abruf 20.10.2026.) citeturn23search0

Hier ist **explizite Zustimmung** tatsächlich technisch vorgeschrieben. OpenAI verlangt die Permission `chatgpt.tokens.use.direct`. Wird die Zustimmung abgelehnt oder fehlt der Scope, soll die Anwendung **nicht** mit dem ChatGPT-Plan inferieren; sie soll stattdessen etwa einen eigenen API-Key anbieten. ([OpenAI, Errors and recovery](https://developers.openai.com/siwc/token-sharing-open-source/errors-and-recovery), Abruf 20.10.2026.) citeturn23search3

Das ist jedoch kein allgemeines „Abo-Sharing“. Die Dokumentation formuliert diesen Mechanismus als Nutzung des Plans des **Users** durch dessen autorisierte App. Die Consumer-EU-Terms sagen zugleich, dass eine Person ihre Account-Credentials nicht teilen und ihr Konto **niemand anderem verfügbar machen** darf. ([OpenAI Europe Terms](https://openai.com/policies/eu-terms-of-use/), aktualisiert 16.01.2026, Abruf 20.10.2026.) citeturn21view3

Daraus folgt für den Team-Chat:

**[Inference]** Ein lokales Programm, das der Plus-/Pro-Inhaber selbst bedient, ist klar vom dokumentierten Consumer-Automationsmodell umfasst. Ein Serverprozess, an den Alice, Bob und Carol jeweils selbständig Team-Chat-Nachrichten schicken und der diese ohne Beteiligung des Abonnenten über dessen Plan ausführt, macht die planbasierte Fähigkeit faktisch anderen Personen verfügbar. Dafür findet sich keine Consumer-Freigabe; die offiziell dokumentierten Mehrnutzerwege sind vielmehr API-/Business-/Enterprise-Mechanismen. Diese Schlussfolgerung stützt sich auf die Kombination aus Individual-Account-Klausel und dem strikt nutzergebundenen SIwC-Modell. ([Europe Terms](https://openai.com/policies/eu-terms-of-use/), [SIwC Overview](https://developers.openai.com/siwc/token-sharing-open-source), Abruf 20.10.2026.) citeturn21view3turn23search0

Anders ist der rein menschliche Fall, dass der Abonnent eine Frage eines Kollegen liest und **selbst** in seinem Codex/ChatGPT stellt. Die Terms enthalten keine Regel, wonach ein Prompt geistig ausschließlich vom Kontoinhaber erfunden worden sein müsste. **Nicht spezifiziert** ist allerdings ein besonderer Safe Harbor für diese Situation. Entscheidend für die hier untersuchte Architektur ist deshalb die **selbständige programmatische Nutzung durch die anderen Personen**, nicht bloß die Urheberschaft des Textes.

### Business/Enterprise und Platform API

Für Business und Enterprise gibt es seit 2026 **Codex access tokens**. Sie sind ChatGPT-Workspace-Credentials für vertrauenswürdige nicht-interaktive lokale Workflows, darunter `codex exec`, Scripts und `app-server`-Automation. Sie werden derzeit für ChatGPT Business und Enterprise unterstützt und bleiben einer Workspace-Identität zugeordnet. OpenAI warnt ausdrücklich davor, eine Identität über nicht zusammengehörige Teams hinweg zu teilen; Token sollten einen spezifischen Workflow-Owner haben. ([OpenAI, Access tokens](https://developers.openai.com/codex/enterprise/access-tokens), Abruf 20.10.2026.) citeturn21view1

Für einen klassischen Mehrnutzer-Bot ist die **Platform API** rechtlich noch klarer: In der Services Agreement räumt OpenAI einem Geschäftskunden ausdrücklich das Recht ein, die API in eine **Customer Application** zu integrieren und diese **End Users** zugänglich zu machen. Gleichzeitig dürfen Login-Credentials nicht zwischen mehreren Nutzern geteilt werden, und individualisierte End-User-Accounts dürfen nur von einem Endnutzer verwendet werden. ([OpenAI Services Agreement](https://openai.com/policies/services-agreement/), Abruf 20.10.2026.) citeturn22search0

OpenAI verpflichtet den Kunden außerdem, erforderliche Einwilligungen seiner End Users einzuholen. Damit ist dies genau die Vertragsarchitektur, die ein interner Team-Chat benötigt: Der **Bot ist eine Customer Application**, nicht ein verdeckt von mehreren Menschen gemeinsam konsumierter Plus-/Pro-Seat. ([OpenAI Services Agreement](https://openai.com/policies/services-agreement/), Abruf 20.10.2026.) citeturn22search0

**Ergebnis OpenAI:** persönliches Plus-/Pro-Abo mit Codex programmatisch benutzen: **ja**. Einen unbeaufsichtigten Mehrnutzer-Team-Chat auf das persönliche Abo aufsetzen: **keine entsprechende Consumer-Freigabe und nach den Account-Regeln nicht belastbar; [Inference] als reguläre Architektur nein**. Für Team-Nutzung: Platform API oder passende Business-/Enterprise-Identitäten.

## Google Gemini: seit 2026 ist Antigravity die relevante Consumer-Agent-Schicht

Für Google ist eine zeitliche Besonderheit wichtig. Die heutige Agentenarchitektur kann nicht einfach nach alten Gemini-CLI-Regeln bewertet werden. Die aktuelle Google-Dokumentation positioniert **Google Antigravity** als lokale Agentenoberfläche mit Desktop-App, CLI, IDE-Erweiterungen und Python-SDK. Der aktuelle „Get started“-Text nennt **Antigravity App v2.5+**, **Antigravity CLI `agy` v1.2+**, fünf IDE-Integrationen und das **Antigravity SDK** als programmatische Runtime. Der Changelog dokumentiert bereits Antigravity **v2.23.1 vom 13.10.2026**; die v2.5+/v1.2+-Angaben sind daher Oberflächen-/Mindestangaben und nicht als „aktuellste Releaseversion“ zu verstehen. ([Google Antigravity Get started](https://antigravity.google/docs/getting-started/), [Changelog](https://antigravity.google/docs/changelog/), Abruf 20.10.2026.) citeturn18search2turn18search6

### Consumer-Login und direkte Automation

Google erlaubt die Anmeldung bei Antigravity mit einem **persönlichen Google Account** unter Free-, Pro- oder Ultra-Plan über browserbasiertes OAuth. Lokal gespeicherte gültige Tokenprofile können von `agy` später über den OS-Keyring verwendet werden, ohne bei jedem Start erneut einen Browser zu öffnen. ([Google Antigravity Authenticate](https://antigravity.google/docs/install/), Abruf 20.10.2026.) citeturn20view3

Die Headless-Dokumentation bezeichnet den nicht-interaktiven Modus ausdrücklich als Möglichkeit, Agent-Aufgaben zu skripten, in CI-Pipelines einzubauen und maschinenlesbare Ausgaben zu erfassen. ([Google Antigravity Headless mode](https://antigravity.google/docs/cli/headless/), Abruf 20.10.2026.) citeturn15search3

Google zieht jedoch eine außergewöhnlich explizite Grenze: Das Antigravity-FAQ sagt, **Drittsoftware, -tools oder -services zum Zugriff auf Antigravity zu verwenden, verstoße gegen die Terms of Service**. Wer einen Drittanbieter-Coding-Agenten mit Gemini verwenden möchte, soll Gemini Enterprise oder einen Google-AI-Studio-API-Key nutzen. Direkt anschließend sagt Google, `agy -p` sei zwar für direktes Scripting und CI gedacht, aber **das Wrapping von `agy` in Drittanbieter-Coding-Agenten oder Anwendungen beziehungsweise automatisiertes Account-Rotation sei unter Consumer-Plänen nicht unterstützt**. ([Google Antigravity FAQ](https://antigravity.google/docs/faq/), Abruf 20.10.2026.) citeturn17view3

Damit lässt sich der vom Nutzer beschriebene Shared-Chat bei Google besonders klar einordnen:

> **Google AI Pro/Ultra → persönlicher OAuth → `agy -p` → eigener Script-Job:** vorgesehen.  
> **Google AI Pro/Ultra → persönlicher OAuth → `agy -p` → selbstgebauter Team-Chat/ACP-Agent für andere Benutzer:** nicht unter Consumer-Plänen unterstützt. ([Antigravity FAQ](https://antigravity.google/docs/faq/), Abruf 20.10.2026.) citeturn17view3

### SDK ist nicht dasselbe wie Consumer-Account-Wrapping

Das offizielle **Google Antigravity SDK** heißt `google-antigravity`, ist ein Python-SDK und soll autonome Agenten mit Antigravity/Gemini bauen. Der offizielle Quickstart setzt jedoch **`GEMINI_API_KEY`**. Für Gemini Enterprise wird `LocalAgentConfig(vertex=True, project=..., location=...)` beziehungsweise Google Cloud ADC dokumentiert. ([Google Antigravity SDK Overview](https://antigravity.google/docs/sdk/overview/), Abruf 20.10.2026.) citeturn19search0

Die Authentifizierungsdokumentation führt unter **„Programmatic authentication“** für das SDK ebenfalls **Gemini API Key** und **Gemini Enterprise/Vertex AI** auf. Zwar verwendet die Antigravity-Produktfamilie grundsätzlich eine vereinheitlichte Authentifizierungsschicht, Google dokumentiert für den SDK-Programmierpfad aber gerade diese API-/Enterprise-Methoden. ([Google Antigravity Authenticate](https://antigravity.google/docs/install/), Abruf 20.10.2026.) citeturn20view0turn20view2

Daher wäre es falsch, aus der Existenz des SDK zu schließen, ein Google-AI-Pro-Abonnement sei damit automatisch ein frei einbettbares SDK-Kontingent.

### ACP und MCP nicht verwechseln

Google dokumentiert für Antigravity ausdrücklich **Model Context Protocol (MCP)**: Antigravity kann MCP-Server als Tools anbinden, und das SDK kann `McpStdioServer` beziehungsweise `McpStreamableHttpServer` programmatisch konfigurieren. ([Antigravity MCP](https://antigravity.google/docs/mcp/), [SDK MCP](https://antigravity.google/docs/sdk/mcp/), Abruf 20.10.2026.) citeturn15search0turn19search1

Das beantwortet aber nicht automatisch die Frage nach **Agent Client Protocol (ACP)**. Die ausgewerteten aktuellen Google-Produktbedingungen enthalten keine generische Erlaubnis, einen beliebigen ACP-Client vor einen persönlichen Antigravity-OAuth-Account zu setzen. Im Gegenteil steht einer generischen Drittanbieter-Wrapper-Architektur die ausdrückliche Consumer-Regel im FAQ entgegen. ([Antigravity FAQ](https://antigravity.google/docs/faq/), Abruf 20.10.2026.) citeturn17view3

Google bietet zwar eine **offizielle Zed-Integration** an; dort kann für individuelle Google-AI-Pläne einschließlich Free, Pro und Ultra `auth.type: "oauth-personal"` verwendet werden. Das ist aber eine von Google dokumentierte Integration und keine generelle Lizenz für beliebige Drittanbieter-ACP-Gateways. ([Google Antigravity Zed](https://antigravity.google/docs/ide/extensions/zed/), Abruf 20.10.2026.) citeturn18search1

### Gemini API und Enterprise als Mehrnutzerweg

Die **Gemini API Additional Terms** sind für den Shared-Chat nahezu spiegelbildlich zur OpenAI-API-Regel. Google bezeichnet Google AI Studio und Gemini API als Developer-Dienste für professionelle beziehungsweise geschäftliche Zwecke, nicht als Consumer-Dienste, und spricht ausdrücklich davon, dass Entwickler ihre **„API Clients“ Nutzern verfügbar machen** dürfen. Für Nutzer im EWR, in der Schweiz oder im Vereinigten Königreich dürfen solche API Clients nur **Paid Services** verwenden. ([Google Gemini API Additional Terms](https://ai.google.dev/gemini-api/terms), Abruf 20.10.2026.) citeturn23search2

Genau dieser API-Client-Fall ist ein interner Team-Bot. Der API-Key bleibt serverseitig; die Teammitglieder sind Nutzer der Customer-/API-Anwendung und müssen nicht den persönlichen Google-AI-Pro-OAuth einer einzelnen Person übernehmen. ([Gemini API Terms](https://ai.google.dev/gemini-api/terms), Abruf 20.10.2026.) citeturn23search2

Für Organisationen positioniert Google außerdem **Gemini Enterprise** unter Google Cloud Terms. Antigravity unterstützt Business Sign-in, GCP-Projekte, Workforce Identity Federation und ADC; ADC ist ausdrücklich für automatisierte/headless Workflows vorgesehen. ([Antigravity Plans](https://antigravity.google/docs/plans/), [Authenticate](https://antigravity.google/docs/install/), Abruf 20.10.2026.) citeturn18search4turn18search0

**Ergebnis Google:** persönliche Pro-/Ultra-Nutzung darf skriptbar/headless sein, aber **nicht über einen selbstgebauten Drittanwendungs-Wrapper als Team-Backend**. Für genau diesen Fall Gemini API oder Gemini Enterprise verwenden.

## KISSKI/GWDG Chat AI und SAIA für Forschungsgruppen

KISSKI/GWDG ist strukturell anders als Anthropic, OpenAI oder Google: Es gibt kein klassisches „ein Consumer-Abo mit enthaltenem Agentenbudget“. Relevant sind die **AcademicID**, der Chat-AI-Dienst, ein beantragter **SAIA API Key** und – für institutionelle oder weitergehende Bedarfe – projektbezogene GWDG/KISSKI-Angebote.

### API-Zugriff ist ausdrücklich vorgesehen

GWDG beschreibt **SAIA – Scalable Artificial Intelligence Accelerator** als API-Management-Schicht hinter unter anderem Chat AI und CoCo AI. SAIA-API-Keys können beantragt und ausdrücklich **„from within your code“** verwendet werden. Ein Benutzer mit Key kann die Modelle aus dem Terminal oder aus Python-Skripten aufrufen. Die API ist zum OpenAI-API-Standard kompatibel und dokumentiert unter anderem `/chat/completions`, `/completions`, `/embeddings`, `/models` und `/documents`. ([GWDG SAIA](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html), Abruf 20.10.2026.) citeturn16search2

Die Dokumentation zeigt sogar die Verwendung des offiziellen Python-Clients:

`from openai import OpenAI`

mit `base_url = "https://chat-ai.academiccloud.de/v1"`. ([GWDG SAIA](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html), Abruf 20.10.2026.) citeturn16search2

Programmatische Nutzung ist bei GWDG also **nicht bloß toleriert, sondern ein ausdrücklicher Kernfall**.

Der API-Zugang wird über die KISSKI-LLM-Service-Seite beantragt. Das Formular fragt laut Dokumentation nach den Credentials und den **„intentions with the API key“**; die E-Mail soll der Academic-Cloud-Adresse entsprechen. Danach steht unmissverständlich:

> „DO NOT share your API key with other users!“ ([GWDG SAIA](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html), Abruf 20.10.2026.) citeturn16search2

Diese Klausel ist entscheidend, aber sie ist enger als ein generelles Verbot von Mehrnutzeranwendungen. Ein Forschungsgruppen-Bot kann einen Key beispielsweise ausschließlich im serverseitigen Secret Store halten, sodass kein Gruppenmitglied den Key selbst erhält.

**[Inference]** Das ist technisch kein „Key sharing“ im wörtlichen Sinn. Dennoch dokumentiert die öffentliche SAIA-Seite **nicht ausdrücklich**, dass ein auf eine Einzelperson ausgestellter kostenloser API-Key als gemeinsames Backend für beliebig viele Gruppenmitglieder verwendet werden darf. Weil bereits im Antrag der beabsichtigte Nutzungszweck offenzulegen ist, ist eine Forschungsgruppe, die einen gemeinsamen Chat-Bot betreiben will, am belastbarsten aufgestellt, wenn sie genau diesen Mehrnutzer-/Projektzweck im Antrag nennt und ihn von GWDG/KISSKI freigeben lässt. Diese Schlussfolgerung ergibt sich aus dem Antragsprozess und dem expliziten Key-Sharing-Verbot. ([SAIA](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html), [KISSKI FAQ](https://kisski.gwdg.de/leistungen/faq/), Abruf 20.10.2026.) citeturn16search2turn17view1

### Zugang und Quoten

Der Chat-AI-Service verlangt grundsätzlich eine AcademicID, die für Studierende, Forschende und andere Angehörige von Hochschulen und Forschungseinrichtungen kostenlos erhältlich ist. Die öffentlich dokumentierte Basiskontingentierung beträgt **10 API-Requests/Minute, 200/Stunde, 400/Tag und 3.000/Monat**. ([KISSKI Chat AI](https://kisski.gwdg.de/en/leistungen/2-02-llm-service/), Abruf 20.10.2026.) citeturn17view0

Das Buchungsverfahren verlangt AcademicID-Login, Angaben zur geplanten Nutzung, Akzeptanz von Nutzungsbedingungen und Datenschutzbestimmungen sowie anschließend eine interne Prüfung durch KISSKI. ([KISSKI FAQ](https://kisski.gwdg.de/leistungen/faq/), Abruf 20.10.2026.) citeturn17view1

Für größere Infrastrukturprojekte erklärt KISSKI, dass Infrastrukturleistungen Firmen und Institutionen vorbehalten sind und bei besonders intensiver Ressourcennutzung ein Begutachtungsgremium über den Umfang entscheidet. Beratungs-/Entwicklungsangebote stehen breiter offen; service-spezifische Voraussetzungen gelten zusätzlich. ([KISSKI FAQ](https://kisski.gwdg.de/leistungen/faq/), Abruf 20.10.2026.) citeturn17view1

### Aktuell verlinkte KISSKI-Nutzungsbedingungen

Die am 20.10.2026 von der KISSKI-Website verlinkten allgemeinen Bedingungen tragen selbst den Versionsstand **„Version 2 vom 03.04.2024“**. Sie stellen KISSKI im Rahmen von Pilotprojekten ausschließlich für **nicht-kommerzielle Forschungszwecke** kostenfrei zur Verfügung, empfehlen synthetische Testdaten statt Produktionsdaten und verpflichten Nutzer bei Produktionsdaten zur Pseudonymisierung/Anonymisierung; persönliche beziehungsweise personenbezogene Daten sollen nicht im System gespeichert oder verarbeitet werden. Außerdem muss ein kurzer schriftlicher Nutzungsbericht abgegeben werden. ([KISSKI, „Allgemeine Geschäftsbedingungen zur Nutzung von KISSKI in Ergänzung zur Plattform Academic Cloud“, PDF](https://kisski.gwdg.de/dok/nutzungserklaerung.pdf), Version 2 vom 03.04.2024, weiterhin aktuell verlinkt; Abruf 20.10.2026.) citeturn22view0

Damit ist für eine **universitäre Forschungsgruppe** die nicht-kommerzielle Forschungsnutzung grundsätzlich genau der intendierte Kontext. Nicht daraus abzuleiten ist allerdings, dass ein beliebiger persönlicher SAIA-Key automatisch das gesamte Institut repräsentiert. Die API-Dokumentation bleibt insofern personenbezogen („If a user has an API key …“, „DO NOT share your API key“). ([GWDG SAIA](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html), Abruf 20.10.2026.) citeturn16search2

### Explizite Projekt-/Multi-Tenancy-Optionen

Für GWDGs **Commercial Models** dokumentiert GWDG ausdrücklich einen weitergehenden institutionellen Mechanismus. Im A2-Modell ermöglicht „Delegation and Multi-Tenancy“ Instituten, Ressourcen an **Einzelpersonen oder Projekte** weiterzugeben und bei Bedarf zusätzliche Ressourcen zu beantragen; autorisierte Administratoren können Top-ups vornehmen. ([GWDG, Commercial Models](https://docs.hpc.gwdg.de/services/ai-services/commercial-models/index.html), Abruf 20.10.2026.) citeturn23search1

Diese Regel sollte **nicht mit dem kostenlosen persönlichen SAIA-Basis-Key gleichgesetzt werden**. Sie zeigt jedoch, dass GWDG für institutionelle Forschungsgruppen ausdrücklich projektbezogene Multi-Tenant-Modelle anbietet. Für einen dauerhaft betriebenen gruppenweiten Bot ist das konzeptionell passender als eine stillschweigende gemeinsame Nutzung eines individuellen Keys. ([Commercial Models](https://docs.hpc.gwdg.de/services/ai-services/commercial-models/index.html), Abruf 20.10.2026.) citeturn23search1

GWDG dokumentiert darüber hinaus in seinen Datenschutzinformationen RAG/Arcana-Kontexte, die mit **beliebig vielen Personen** geteilt und sowohl in Chat AI als auch über API verwendet werden können. Das zeigt, dass Mehrpersonen-Szenarien als Produktfunktion existieren; auch dies ist jedoch keine Aussage, dass ein persönlicher API-Key ohne weitere Freigabe gruppenweit weitergegeben werden dürfte. ([GWDG Chat AI Datenschutz](https://docs.hpc.gwdg.de/services/ai-services/chat-ai/data-privacy.de/index.html), Abruf 20.10.2026.) citeturn16search4

**Ergebnis KISSKI/GWDG:** Für Forschung ist SAIA eine attraktive, ausdrücklich programmierbare Alternative. Den Key selbst niemals verteilen. Für einen Forschungsgruppen-Chat sollte der **Gruppen-/Projektzweck bei der Buchung ausdrücklich angegeben** und bei nennenswerter gemeinsamer Nutzung eine projekt- oder institutionsbezogene Freigabe gewählt werden. Die öffentlich verfügbaren SAIA-Regeln erlauben nicht mit hinreichender Eindeutigkeit die Annahme „ein kostenloser persönlicher Key darf ohne Rückfrage als Backend für alle Kollegen dienen“.

## Praktische rechtliche Architektur für einen Shared-Team-Chat

Für das konkret beschriebene System – mehrere Personen schreiben in einen Team-Chat, ein Prozess auf der Maschine einer Person empfängt die Nachrichten und ruft das Modell automatisch auf – lässt sich aus den aktuellen Provider-Regeln folgende belastbare Architektur ableiten.

### Architektur, die vermieden werden sollte

```text
Alice ─┐
Bob   ─┼─> Team-Chat ─> lokaler Bot ─> persönlicher Consumer-OAuth von Huong ─> Modell
Carol ─┘
```

Bei **Claude Pro/Max** kollidiert dies direkt mit dem Verbot, Free-/Pro-/Max-Credentials für Requests anderer Nutzer zu vermitteln. ([Anthropic Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance), Abruf 20.10.2026.) citeturn17view2

Bei **Google AI Pro/Ultra** entspricht es dem von Google ausdrücklich nicht unterstützten Wrapping von `agy` in eine Drittanwendung unter einem Consumer-Plan. ([Google Antigravity FAQ](https://antigravity.google/docs/faq/), Abruf 20.10.2026.) citeturn17view3

Bei **ChatGPT Plus/Pro** fehlt eine vergleichbar wörtliche „Prompts anderer Personen“-Klausel. Die EU Terms verbieten jedoch das Bereitstellen des eigenen Accounts für andere, während die neue Consumer-Plan-API-Berechtigung an den jeweils authentifizierten Nutzer gebunden wird. **[Inference]** Deshalb sollte auch hier ein solcher autonomer Mehrnutzer-Proxy nicht als zulässiger Plus-/Pro-Nutzungsfall behandelt werden. ([OpenAI Europe Terms](https://openai.com/policies/eu-terms-of-use/), [SIwC Overview](https://developers.openai.com/siwc/token-sharing-open-source), Abruf 20.10.2026.) citeturn21view3turn23search0

### Architektur mit API als Organisationsbackend

```text
Alice ─┐
Bob   ─┼─> interner Team-Chat ─> eigener Bot/Service ─> Organisations-/Projekt-API-Key ─> Modell
Carol ─┘
                   │
                   ├─ eigene User-IDs / ACLs
                   ├─ Audit / Rate Limits
                   ├─ serverseitiger Secret Store
                   └─ Datenschutz-/Consent-Regeln
```

Bei OpenAI ist dies ausdrücklich als **Customer Application für End Users** vertraglich vorgesehen. ([OpenAI Services Agreement](https://openai.com/policies/services-agreement/), Abruf 20.10.2026.) citeturn22search0

Bei Google ist das Bereitstellen eines **API Client** für Nutzer ausdrücklich vorgesehen; im EWR ist hierfür der Paid-Service-Pfad erforderlich. ([Gemini API Terms](https://ai.google.dev/gemini-api/terms), Abruf 20.10.2026.) citeturn23search2

Bei Anthropic ist der API-/Cloud-Provider-Pfad ausdrücklich der vorgesehene Weg für Entwickler, die Produkte oder Services mit Claude-Funktionen einschließlich Agent SDK bauen; API-Credentials können für die autorisierten Nutzer des Kunden in einem Secret-Management-Modell verwaltet werden. ([Anthropic Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance), Abruf 20.10.2026.) citeturn17view2

Bei KISSKI/GWDG ist SAIA ausdrücklich eine programmatische API; für eine Forschungsgruppe sollte der Projekt-/Mehrnutzerzweck schon beim Buchungsantrag angegeben und der Key selbst nicht an Gruppenmitglieder verteilt werden. ([GWDG SAIA](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html), [KISSKI FAQ](https://kisski.gwdg.de/leistungen/faq/), Abruf 20.10.2026.) citeturn16search2turn17view1

### Bedeutung der Anwesenheit des Kontoinhabers

Eine häufige Fehlannahme wäre: „Wenn der Abonnent am Rechner sitzt, darf das Team seinen Account verwenden.“ Dafür geben die untersuchten Bedingungen **keine allgemeine Grundlage**.

Bei Anthropic ist die Regel explizit endnutzerbezogen: Jeder End User soll bei bereitgestelltem Claude Code mit seinen **eigenen** Credentials authentifizieren; Pro-/Max-Routing im Namen fremder Nutzer ist untersagt. Die körperliche Anwesenheit des Planinhabers ändert dies nicht. ([Anthropic Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance), Abruf 20.10.2026.) citeturn17view2

Bei Google kann `agy` nach initialem OAuth über den sicheren lokalen Keyring ohne erneuten Browser-Login authentifizieren. Daraus folgt gerade, dass permanente Anwesenheit **technisch nicht verlangt** ist; trotzdem bleibt das Drittanwendungs-/Consumer-Verbot bestehen. ([Google Authenticate](https://antigravity.google/docs/install/), [FAQ](https://antigravity.google/docs/faq/), Abruf 20.10.2026.) citeturn20view3turn17view3

Bei OpenAI kann Codex ChatGPT-managed Credentials selbst erneuern und auf vertrauenswürdigen privaten Runnern nicht-interaktiv arbeiten. Auch hier ist menschliche Anwesenheit daher kein generelles Erfordernis. Entscheidend ist vielmehr, **welche Identität der Workflow repräsentiert und für wen er Leistungen erbringt**. ([OpenAI CI/CD auth](https://developers.openai.com/codex/auth/ci-cd-auth), Abruf 20.10.2026.) citeturn21view0

Eine echte explizite Zustimmungspflicht gibt es bei OpenAIs **„ChatGPT plan usage“**: Ohne den Scope `chatgpt.tokens.use.direct` darf die lokale/OSS-Anwendung den ChatGPT-Plan nicht zur Inferenz verwenden. Nach erteilter Berechtigung ist jedoch kein menschliches „OK“ bei jedem Prompt vorgesehen. ([OpenAI Errors and recovery](https://developers.openai.com/siwc/token-sharing-open-source/errors-and-recovery), Abruf 20.10.2026.) citeturn23search3

### Abschließende Bewertung nach dem konkreten Use Case

| Konkretes Szenario | Claude Pro/Max | ChatGPT Plus/Pro | Google AI Pro/Ultra | KISSKI/SAIA |
|---|---|---|---|---|
| Eigene Shell-/IDE-Nutzung | **Ja** | **Ja** | **Ja** | **Ja, mit API-Key** |
| Eigenes Script auf demselben Rechner | **Ja**, soweit ordinary individual use von Claude Code/Agent SDK | **Ja**, Codex/zulässige Plan-Integration | **Ja**, insbesondere direktes `agy -p`/CI | **Ja** |
| Eigenes SDK-Programm nur für den Kontoinhaber | **Ja**, mit enger Consumer-Grenze; für Produkt/Service API empfohlen | **Ja**, Codex SDK; SIwC bietet explizite Plan-Freigabe | Consumer-SDK-Pfad **nicht allgemein über OAuth dokumentiert**; SDK-Docs führen API-Key/Enterprise | **Ja** |
| Beliebige ACP-Schicht nur für den Kontoinhaber | **Nicht ausdrücklich dokumentiert; [Inference] möglich, sofern Claude-Code-/Auth-Regeln gewahrt bleiben** | **Nicht ausdrücklich ACP-spezifisch dokumentiert; [Inference] möglich über zulässige Codex-Schnittstellen** | **Generischer Drittanbieter-Wrapper unter Consumer-Plan problematisch/ausgeschlossen** | ACP-spezifisch nicht dokumentiert; API kann dahinterliegen |
| Teammitglieder senden selbständig Prompts; ein Consumer-Account zahlt/autorisiert alles | **Nein, ausdrücklich** | **[Inference] Nein / keine Consumer-Freigabe; Account-Verfügbarkeitsregel** | **Nein für Third-Party Wrapper, ausdrücklich** | **Nicht ausdrücklich erlaubt; Projektfreigabe einholen** |
| Jeder Teamnutzer hat eigenen Seat/Login | **Ja, nach Plan-/Org-Regeln** | **Ja, nach Workspace-Regeln** | **Ja, Enterprise-/Account-Modell** | AcademicID/API-Freigabe je Nutzer bzw. Projektmodell |
| Zentraler Team-Bot über offizielle API | **Richtiger Weg** | **Ausdrücklich als Customer Application vorgesehen** | **Ausdrücklich als API Client vorgesehen; im EWR Paid Service** | **Richtiger technischer Weg; konkreten Gruppen-/Projektzweck genehmigen lassen** |
| Kontoinhaber muss bei jedem Prompt anwesend sein | **Nein dokumentiert** | **Nein** | **Nein** | **Nein dokumentiert** |
| Anwesenheit macht sonst unzulässiges Account-Sharing zulässig | **Nein** | **Keine solche Ausnahme dokumentiert** | **Nein** | **Keine solche Ausnahme dokumentiert** |

Die **strengste und zugleich praktisch wichtigste Schlussfolgerung** lautet daher:

**Consumer-Abonnement ≠ allgemeiner Inference-Server für eine Gruppe.** Claude Pro/Max, ChatGPT Plus/Pro und Google AI Pro/Ultra können 2026 alle in unterschiedlichem Umfang lokal und programmatisch genutzt werden; daraus folgt aber bei keinem der drei Anbieter eine allgemeine Berechtigung, das persönliche Inklusivkontingent als automatisiertes Backend für eigenständig promptende Kollegen zu verwenden. Anthropic und Google schließen die naheliegende Vermittlungs-/Wrapper-Variante ausdrücklich aus; bei OpenAI ergibt sich die Grenze aus Individual-Account-Regeln, nutzergebundener Plan-Autorisierung und den separat angebotenen API-/Business-Mechanismen. ([Anthropic Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance), [OpenAI Europe Terms](https://openai.com/policies/eu-terms-of-use/), [OpenAI SIwC](https://developers.openai.com/siwc/token-sharing-open-source), [Google Antigravity FAQ](https://antigravity.google/docs/faq/), jeweils Abruf 20.10.2026.) citeturn17view2turn21view3turn23search0turn17view3

Für eine deutsche Forschungsgruppe ist deshalb die robusteste Rangfolge: **KISSKI/GWDG SAIA mit offengelegtem Projekt-/Gruppenzweck**, soweit Modelle und Limits genügen; andernfalls **offizielle Provider-API beziehungsweise institutioneller Enterprise-Vertrag**. Ein persönliches Claude-/ChatGPT-/Google-AI-Abo sollte dagegen nur die Automatisierung des **eigenen** Nutzers finanzieren, nicht als verdeckter Mehrnutzer-API-Key behandelt werden. ([GWDG SAIA](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html), [KISSKI Nutzungsbedingungen](https://kisski.gwdg.de/dok/nutzungserklaerung.pdf), [OpenAI Services Agreement](https://openai.com/policies/services-agreement/), [Gemini API Terms](https://ai.google.dev/gemini-api/terms), Abruf 20.10.2026.) citeturn16search2turn22view0turn22search0turn23search2