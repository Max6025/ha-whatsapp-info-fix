# Änderungen

## 3.5.1-info11

- Behoben: Ein Status blieb bis zu 24 Stunden stehen, wenn das Handy eines
  Empfängers beim Ersetzen oder Löschen gerade nicht erreichbar war. Das Add-on
  hatte den Beitrag danach vergessen, auch `alle_status_loeschen` fand ihn nicht.
- Ein gelöschter Beitrag bleibt jetzt in der Liste, bis die Handys der Empfänger
  das Löschen bestätigt haben. Meldet sich ein Handy wieder, schickt das Add-on
  den verpassten Löschbefehl von selbst noch einmal.
- `alle_status_loeschen` wiederholt auch alle noch unbestätigten Löschungen und
  meldet, ob die Handys der Empfänger bestätigt haben.
- Ein gelöschter Beitrag wird einem Handy, das ihn erneut anfordert, nicht mehr
  nachgeliefert.

## 3.5.1-info10

- Neu: `alle_status_loeschen: true` löscht alle eigenen Status-Beiträge auf
  einmal, auch die vom Handy. Das Add-on meldet das Ergebnis als
  Benachrichtigung in Home Assistant, als Ereignis und in der Antwort.
- Das Add-on führt dafür eine Liste der eigenen Status-Beiträge.
  `status_loeschen` und alle Bilder bleiben unverändert.

## 3.5.1-info9

- `szenenbild` zeigt die Temperatur auf Wunsch mit Komma: `nachkommastellen: 2`
  ergibt zum Beispiel `18,25°`, möglich sind 0 bis 2 Stellen. Ohne dieses Feld
  bleiben alle Bilder wie in 3.5.1-info8.

## 3.5.1-info8

- `szenenbild` kennt jetzt elf Wetterlagen bei Tag und bei Nacht, mit Wiese oder
  Schnee. `wetter` und `tageszeit` nehmen auch die Zustände von Home Assistant an.
- Neues Motiv: `motiv: auto` zeigt statt der Hütte ein Auto auf der Straße.
- Ohne die neuen Felder entsteht dasselbe Bild wie in 3.5.1-info7. `infobild` ist
  unverändert.

## 3.5.1-info7

- Neu: `szenenbild` erzeugt eine verschneite 3D-Hütte mit der Temperatur als
  Eiszahl, dazu Titel und Untertitel. Möglich in Status, Chats und Kanälen.
- `infobild` ist unverändert, bestehende Automatisierungen laufen weiter.

## 3.5.1-info6

- Beiträge in WhatsApp-Kanäle: Als Ziel dient der Kanal-Link oder die
  Kanal-ID (`…@newsletter`). Möglich sind Text, Bild, Video, Audio, Sticker und
  `infobild`.
- `status_id` und `status_loeschen` gelten auch für Kanäle, dort 30 Tage lang.

## 3.5.1-info5

- Status-Beiträge über `status@broadcast`: Empfänger stehen in
  `options.statusJidList`, das eigene Konto wird ergänzt.
- `infobild` erzeugt Bilder mit Titel, Text, farbigen Emojis, Messwerten und auf
  Wunsch einem eigenen Hintergrundbild.
- `status_id` gibt einem Beitrag eine eigene ID. Ein neuer Beitrag mit derselben
  ID ersetzt den alten, `status_loeschen` löscht ihn gezielt.

## 3.5.1-info3

- Telefonnummern werden beim Senden automatisch in die `@lid` umgewandelt.
  Automatisierungen bleiben unverändert.
- Der Online-Status lässt sich auch setzen, wenn der Profilname noch nicht
  bekannt ist.
- Sendefehler stehen mit Grund im Protokoll
  (`[Info-Fix] Senden fehlgeschlagen`).

## 3.5.1-info2

- Neue Option `info_dauer`: legt fest, wie lange der Info-Text gilt. Standard
  ist `24h`, danach läuft er ab. Bisher wurde er ohne Ablauf gesetzt.
- Nach jeder erfolgreichen Änderung steht eine Zeile mit Dauer und Zeichenzahl
  im Protokoll des Add-ons.

## 3.5.1-info1

Grundlage: Add-on „WhatsApp“ 3.5.1 von
[moryoav/ha-addons](https://github.com/moryoav/ha-addons/tree/v3.5.1)
(Apache License 2.0).

- `whatsapp.set_status` setzt den Info-Text im Profil über die neue
  WhatsApp-Abfrage `xwa2_update_text_status`.
- Lehnt WhatsApp die Änderung ab, meldet die Aktion einen Fehler.
- Eigener Name und Slug, damit das Add-on neben dem Original installiert sein
  kann. Beide dürfen nicht gleichzeitig laufen.
- Das Image baut auf dem fertigen Image des Originals auf.

Frühere Änderungen stehen im
[Änderungsprotokoll des Originals](https://github.com/moryoav/ha-addons/blob/v3.5.1/whatsapp_addon/CHANGELOG.md).
