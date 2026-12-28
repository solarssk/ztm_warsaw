### Polski

- **Przed aktualizacją z 1.x.** Zrób kopię zapasową Home Assistant. Migracja usuwa zapisany klucz miejskiego API, a powrót do 1.x wymaga przywrócenia kopii.
- **Po aktualizacji.** Uruchom ponownie Home Assistant i odśwież pulpit. Sprawdź przystanki i automatyzacje korzystające z dawnych atrybutów trasy, brygady, ulicy lub linku do rozkładu WTP.
- **Brak lokalizacji.** Jeśli brakuje lokalizacji przystanku, otwórz jego ustawienia na danej linii i zaznacz **Wyszukaj ponownie ten przystanek w Transitous**. Wybierz to samo miejsce odjazdu bez usuwania przystanku.

### English

- **Before upgrading from 1.x.** Back up Home Assistant. Migration removes the saved city API key, so returning to 1.x requires restoring your backup.
- **After upgrading.** Restart Home Assistant and refresh the dashboard. Check stops and automations that use the former route, brigade, street ID or WTP timetable link attributes.
- **Missing location.** If a stop has no location, open its settings under the line and select **Find this stop again in Transitous**. Choose the same boarding place without deleting the stop.
