# Serverschlüssel

Mit Serverschlüsseln arbeiten Menschen im Browser, ohne Connector auf ihrem PC: Ihre Agenten
laufen über API-Schlüssel, die der Server hält. Die Kontoadministration entscheidet, welche
Gruppen sie nutzen dürfen, Projekte wählen unter diesen Gruppen, und jeder Schlüssel hat ein
Monatsbudget.

## Einen Schlüssel hinzufügen {#add-a-key}

1. Öffnen Sie **Administration › Serverschlüssel** und füllen Sie **Schlüssel hinzufügen**
   aus: einen Routennamen, den Anbieter und den API-Schlüssel.
2. Geben Sie dem Schlüssel ein Budget in Aufrufen und Tokens je Monat, oder lassen Sie ein
   Feld leer für keine Grenze. DMW zählt jeden Turn dagegen und lehnt einen Turn ab, sobald
   das Budget aufgebraucht ist.
3. Drücken Sie **Schlüssel hinzufügen**. DMW prüft den Schlüssel beim Anbieter, bevor es ihn
   verschlüsselt speichert. Er wird nie wieder angezeigt, nur seine letzten vier Zeichen.

Nutzen Sie für DMW einen eigenen Schlüssel und setzen Sie auch beim Anbieter eine
Ausgabengrenze dafür. Ein Widerruf in DMW löscht DMWs Kopie; widerrufen Sie ihn auch beim
Anbieter.

Sagt die Seite, dass Serverschlüssel aus sind, fehlt dem Server noch ein
Schlüsselverschlüsselungsschlüssel: Wer den Server betreibt, setzt
`[vault] key_encryption_key_file` in seiner Konfiguration.

## Wer sie nutzen darf {#who-may-use-them}

Die Kontoadministration entscheidet, welche Gruppen die Schlüssel nutzen dürfen, wie es die
Organisationseinstellungen der großen Anbieter tun; jedes Projekt wählt dann unter diesen
Gruppen:

1. Die Kontoadministration legt unter **Administration › Gruppen** eine Gruppe an, etwa
   „Serverschlüssel“, und nimmt die Personen auf.
2. Unter **Administration › Installation** kreuzt sie diese Gruppe unter **Gruppen, die die
   bezahlten API-Schlüssel des Servers nutzen dürfen** an. Nimmt sie das Kreuz später weg,
   gilt die Gruppe sofort in keinem Projekt mehr.
3. Die Projektadministration kreuzt die Gruppe in den **Einstellungen › Regeln** des Projekts
   unter **Wer die API-Schlüssel des Servers nutzen darf** an. Wählbar sind nur freigegebene
   Gruppen.

Jede dieser Personen bekommt einen **DMW-Server** unter ihren Connectoren und kann Durchläufe
darauf live schalten. Alle anderen nutzen den Connector auf ihrem eigenen PC. In einem
geteilten Durchlauf laufen die Nachrichten jeder Person als ihre eigenen: Auf einem DMW-Server
wird abgelehnt, wer nicht in den freigegebenen Gruppen ist, und nutzt stattdessen den eigenen
Connector.

Eine Person behält den Zugang zum DMW-Server, solange mindestens ein Projekt ihre Gruppe zulässt.

## Die Ausgaben bei den Anbietern sehen {#provider-spend}

**Ausgaben bei den Anbietern** zeigt, was die Anbieter in diesem Monat zählen, neben DMWs
eigener Zählung je Schlüssel. Das dient nur zum Beobachten; DMW entscheidet nichts danach.
Dafür braucht es einen **Admin-Schlüssel** je Anbieter, der die Kosten liest, aber kein LLM
aufrufen kann. Eine Datei je Schlüssel, die nur den Schlüssel enthält und für den Server
lesbar ist (unter Docker ein schreibgeschütztes Secret).

**OpenAI**

1. Öffnen Sie als Inhaber:in der OpenAI-Organisation
   [Admin keys](https://platform.openai.com/settings/organization/admin-keys) und legen Sie
   einen an.
2. Speichern Sie ihn in einer Datei auf dem Server und nennen Sie die Datei in der
   Konfiguration des Servers.
3. Geben Sie optional die Projekt-ID (`proj_…`) der Serverschlüssel an, damit nur die Kosten
   und die Grenze dieses Projekts erscheinen.

DMW zeigt die Kosten dieses Monats und die feste monatliche Ausgabengrenze, die unter
**Limits** gesetzt ist.

**Anthropic**

1. Öffnen Sie als Admin der Claude-Console-Organisation **Settings › Admin keys** und legen
   Sie einen an. (Einzelkonten haben keine Admin-API.)
2. Speichern Sie ihn in einer Datei auf dem Server und nennen Sie die Datei in der
   Konfiguration des Servers.
3. Die Ausgabengrenze der Console lässt sich nicht über die API lesen: Tragen Sie sie auch
   ein, um sie neben den Ausgaben zu sehen.

DMW zeigt die Kosten dieses Monats aus Anthropics Kostenbericht.

Die Konfiguration, mit Beispielpfaden:

```toml
[threads.server_keys.provider_spend]
openai_admin_key_file = "/run/secrets/openai-admin-key"
openai_project_id = ""
anthropic_admin_key_file = "/run/secrets/anthropic-admin-key"
anthropic_spend_limit_usd = "100"
```

Starten Sie den Server neu. Die Seite liest dann beide Anbieter, höchstens alle fünf Minuten.
Schlägt das Lesen fehl, sagt sie warum, etwa ein abgelehnter Schlüssel, und zeigt nie null.
