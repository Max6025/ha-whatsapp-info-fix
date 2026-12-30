# WhatsApp Info-Fix

Angepasste Fassung des Add-ons **WhatsApp 3.5.1** von
[moryoav](https://github.com/moryoav/ha-addons). `whatsapp.set_status` setzt
hier den Info-Text im Profil über die neue WhatsApp-Abfrage. Alles andere
verhält sich wie im Original.

## Umstieg vom Original

Original und Info-Fix dürfen **nie gleichzeitig laufen**. Beide melden sich bei
derselben Integration an und nutzen denselben Medienordner.

1. Im Original unter **Konfiguration** die Einstellungen notieren.
2. Das Original **stoppen** und dort **Beim Booten starten** und **Watchdog**
   ausschalten. Nicht deinstallieren, sonst ist die alte Kopplung weg.
3. Im Info-Fix unter **Konfiguration** dieselben Einstellungen eintragen. Die
   Namen unter `clients` müssen gleich bleiben, damit vorhandene Automationen
   weiterlaufen. Standard:

   ```yaml
   clients:
     - default
   ```

4. Den Info-Fix starten. **Beim Booten starten** und bei Bedarf **Watchdog**
   einschalten.
5. **Benutzeroberfläche öffnen**, das Konto wählen und unter **Connection** neu
   koppeln: auf dem Handy in WhatsApp **Verknüpfte Geräte > Gerät hinzufügen**
   und den QR-Code scannen. Die Kopplung des Originals wird nicht übernommen.
6. Die Integration „WhatsApp“ übernimmt das neue Add-on normalerweise von
   selbst. Schlagen Aktionen danach fehl, Home Assistant einmal neu starten.

## Info-Text setzen

```yaml
action: whatsapp.set_status
data:
  clientId: default
  status: Bin gerade unterwegs
```

Der Text erscheint im Profil unter **Info**, nicht als Status-Beitrag. Er darf
höchstens 50 Zeichen lang sein und läuft nach der eingestellten Dauer ab.

Die Dauer legt die Option `info_dauer` unter **Konfiguration** fest. Möglich
sind `1h`, `8h`, `24h` (Standard), `48h`, `7d` und `unbegrenzt`. Eine Änderung
gilt für den nächsten Info-Text nach einem Neustart des Add-ons.

Hat WhatsApp den Text angenommen, steht im Protokoll des Add-ons zum Beispiel:

```text
[Info-Fix] WhatsApp meldet SUCCESS. Dauer: 24h, Zeichen: 20
```

Der Text selbst wird nicht protokolliert. Lehnt WhatsApp ihn ab, schlägt die
Aktion fehl, und der Fehlercode steht im Protokoll.

## Nachrichten senden

Telefonnummern wandelt das Add-on beim Senden automatisch in die `@lid` um, die
interne Kennung des Kontakts. Automatisierungen bleiben unverändert und senden
weiter an die Telefonnummer. Das Ergebnis merkt sich das Add-on 24 Stunden.

Schlägt das Senden fehl, steht der Grund im Protokoll, Telefonnummern werden
dabei ausgeblendet:

```text
[Info-Fix] Senden fehlgeschlagen: <Grund> (Code: <Code>)
```

Der Online-Status (`whatsapp.send_presence_update`) funktioniert auch, wenn der
Profilname nach dem Koppeln noch nicht bekannt ist.

## Status mit Bild und eigener ID

```yaml
action: whatsapp.send_message
data:
  clientId: default
  to: status@broadcast
  message:
    active_choice: Custom YAML
    Custom YAML:
      status_id: "5555555555"
      caption: Aktuelle Werte
      infobild:
        titel: Hütte
        emoji: 🏔️
        untertitel: Heute, 20:00 Uhr
        zeilen:
          - name: Draußen
            emoji: ❄️
            wert: -3,4 °C
          - name: Drinnen
            emoji: 🛋️
            wert: 21,8 °C
  options:
    statusJidList:
      - "+12025550123"
```

Den Status sehen nur die Nummern in `statusJidList` (1 bis 200). Das eigene
Konto kommt automatisch dazu.

| Feld in `infobild` | Bedeutung |
|---|---|
| `titel` | Überschrift, höchstens 40 Zeichen |
| `untertitel` | kleine Zeile darunter, höchstens 60 Zeichen |
| `emoji` | Emoji über der Überschrift |
| `text` | freier Text, höchstens 300 Zeichen |
| `farbe` | Farbe des Kopfbereichs, zum Beispiel `"#1e4620"` |
| `hintergrund` | eigenes Bild aus `/config/www` oder `/media` |
| `zeilen` | bis zu 6 Bänder mit `name`, `wert`, `emoji` und `farbe` |

Steht in `wert` eine Temperatur mit `°`, richtet sich die Farbe des Bands nach
der Temperatur, sofern keine `farbe` angegeben ist.

### 3D-Szene mit Temperatur

`szenenbild` ist ein eigenes, zweites Bild: eine 3D-Szene, über der die
Temperatur als große Zahl schwebt, wahlweise mit Hütte oder Auto. Es steht an
derselben Stelle wie `infobild` und geht für Status, Chats und Kanäle.
`infobild` bleibt davon unberührt.

```yaml
status_id: "5555555555"
szenenbild:
  temperatur: "{{ states('sensor.aussentemperatur') }}"
  wetter: "{{ states('weather.zuhause') }}"
  tageszeit: "{{ states('sun.sun') }}"
  motiv: haus
  titel: Hütte
  untertitel: drinnen gemütliche 21,8°
```

| Feld in `szenenbild` | Bedeutung |
|---|---|
| `temperatur` | Pflicht, zum Beispiel `-3,4` oder `-3.4 °C`; wird auf ganze Grad gerundet, sofern `nachkommastellen` nichts anderes sagt, möglich sind −30 bis 45 |
| `nachkommastellen` | `0` (Standard), `1` oder `2`; mit `2` steht zum Beispiel `18,25°` im Bild, immer mit Komma |
| `titel` | große Zeile unter der Szene, höchstens 40 Zeichen |
| `untertitel` | kleine Zeile darunter, höchstens 60 Zeichen |
| `motiv` | `haus` (Standard) oder `auto` |
| `wetter` | siehe nächste Tabelle; ohne Angabe Schnee |
| `tageszeit` | `tag` oder `nacht`, auch der Zustand von `sun.sun`; ohne Angabe Tag, sobald `wetter` gesetzt ist, sonst Nacht |
| `boden` | `auto` (Standard), `schnee` oder `wiese`; `auto` legt Schnee bei `schnee`, `schneeregen` und ab 0° abwärts |

| `wetter` | Zustand in Home Assistant |
|---|---|
| `klar` (auch `sonne`) | `sunny`, `clear-night` (von selbst Nacht) |
| `wolkig` | `partlycloudy` |
| `bedeckt` | `cloudy`, `exceptional` |
| `regen` | `rainy` |
| `starkregen` | `pouring` |
| `gewitter` | `lightning`, `lightning-rainy` |
| `schnee` | `snowy` |
| `schneeregen` | `snowy-rainy` |
| `hagel` | `hail` |
| `nebel` | `fog` |
| `wind` | `windy`, `windy-variant` |

Nur mit `temperatur`, `titel` und `untertitel` entsteht die Hütte in der
Schneenacht. Liefert ein Sensor keinen brauchbaren Wert, zum Beispiel
`unavailable`, meldet die Aktion einen Fehler und sendet nichts.

### Eigene IDs

`status_id` ist frei wählbar (Buchstaben, Ziffern, `_`, `.`, `-`). Ein neuer
Beitrag mit derselben ID ersetzt den alten. Ohne `status_id` gilt die
`message_id` aus der Antwort als ID. `status_id` funktioniert auch mit normalen
Bildern, Videos und Texten.

Löschen, einzeln, als Liste oder mit `alle`:

```yaml
action: whatsapp.send_message
data:
  clientId: default
  to: status@broadcast
  message:
    active_choice: Custom YAML
    Custom YAML:
      status_loeschen: "5555555555"
```

Das Add-on merkt sich die IDs 24 Stunden, so lange wie WhatsApp den Status
zeigt. `status_loeschen` löscht nur Beiträge, die es selbst gesendet hat.

### Alle Status löschen, auch die vom Handy

```yaml
action: whatsapp.send_message
data:
  clientId: default
  to: status@broadcast
  message:
    active_choice: Custom YAML
    Custom YAML:
      alle_status_loeschen: true
```

Das löscht jeden eigenen Status-Beitrag, den das Add-on kennt: eigene, die aus
Home Assistant und die von Hand auf dem Handy erstellten. `options` ist nicht
nötig.

Danach bestätigt das Add-on in Home Assistant mit einer Benachrichtigung, zum
Beispiel „4 Status-Beiträge gelöscht. Die Handys der Empfänger haben es
bestätigt.“ Fehlt die Bestätigung eines Handys, steht das dabei. Das Add-on
schickt den Löschbefehl dann von selbst noch einmal, sobald sich das Handy
wieder meldet.

Die Aktion wiederholt auch frühere Löschungen, die noch nicht überall
angekommen sind. Das betrifft vor allem Beiträge, die durch einen neuen mit
derselben `status_id` ersetzt wurden, während ein Handy nicht erreichbar war.

Für Automatisierungen gibt es das Ereignis `whatsapp_status_geloescht`.
Dieselben Werte stehen in der Antwort der Aktion:

| Feld | Bedeutung |
|---|---|
| `gefunden` | Beiträge, die noch nie gelöscht waren |
| `geloescht` | davon vom WhatsApp-Server angenommen |
| `offen` | davon fehlgeschlagen, Aktion wiederholen |
| `wiederholt` | frühere Löschungen, die noch einmal gesendet wurden |
| `unbestaetigt` | Beiträge, bei denen ein Handy noch nicht bestätigt hat |
| `fehler` | `true`, wenn der ganze Lauf abgebrochen ist |

Dauert das Löschen länger als 8 Sekunden, steht in der Antwort `laeuft: true`,
und das Ergebnis kommt nur als Benachrichtigung und Ereignis.

- Beiträge vom Handy kennt das Add-on erst ab Version 3.5.1-info10. Ältere
  verschwinden nach 24 Stunden von selbst.
- Die Liste reicht 3 Tage zurück, für bereits gelöschte Beiträge 26 Stunden.
  War das Add-on aus, holt es verpasste Beiträge beim nächsten Verbinden nach,
  sofern WhatsApp sie nachliefert.
- Fremde Status, Gruppen-Status und Kanäle bleiben unberührt.

## Kanäle

```yaml
action: whatsapp.send_message
data:
  clientId: default
  to: https://whatsapp.com/channel/DEIN-KANAL
  message:
    active_choice: Custom YAML
    Custom YAML:
      status_id: "7777777777"
      text: Hallo Kanal
```

Das verbundene Konto muss Inhaber oder Admin des Kanals sein. Statt `text` geht
auch `image`, `video`, `audio`, `sticker`, `infobild` oder `szenenbild`.
`options` ist hier nicht nötig. Beiträge mit derselben `status_id` ersetzen einander, gelöscht wird
mit `status_loeschen` wie beim Status. Das Add-on merkt sich die IDs 30 Tage.

Kanäle sind öffentlich. Keine Adressen, Standorte oder Hinweise auf
Abwesenheit posten.

## Zurück zum Original

1. Den Info-Fix **stoppen** und dort **Beim Booten starten** und **Watchdog**
   ausschalten.
2. Das Original starten und beide Schalter dort wieder einschalten.
3. Schlagen Aktionen fehl, Home Assistant einmal neu starten. So übernimmt die
   Integration wieder die Zugangsdaten des Originals.
4. Hat WhatsApp die alte Verknüpfung inzwischen getrennt, das Original neu
   koppeln.
5. Auf dem Handy unter **Verknüpfte Geräte** die nicht mehr benötigte
   Verknüpfung entfernen.

## Aktualisierungen

Diese Fassung bleibt auf dem Stand 3.5.1 und übernimmt neue Versionen des
Originals nicht automatisch. Behebt das Original den Fehler selbst, ist der
Rückweg die bessere Wahl.

## Weitere Einstellungen

Sprachanrufe, Medien, Posteingang und alle übrigen Optionen beschreibt die
[Dokumentation des Originals](https://github.com/moryoav/ha-addons/blob/v3.5.1/whatsapp_addon/DOCS.md).

## Lizenz

Apache License 2.0, siehe
[LICENSE](https://github.com/Max6025/ha-whatsapp-info-fix/blob/main/whatsapp_addon_fix/LICENSE).
