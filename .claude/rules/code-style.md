## Code-afspraken

- **Taal:** Nederlands in uitleg en commentaar. Spelbegrippen en vaktermen
  blijven Engels: belt, drill, furnace, chest, reward, policy, seed
- **Commentaar zegt waarom**, niet wat
- **Weinig dependencies.** `game/` gebruikt alleen de standaardbibliotheek
- **Elke bouwactie geeft een duidelijke reden als ze mislukt** ("bezet",
  "geen erts"). Nooit stil falen: een lerend systeem vindt zo'n fout niet
- **Niets uit `archief/` importeren**
- **Elke wijziging in `game/` heeft een test.** Bij een fout: eerst een test
  die de fout toont

### Factorio

- Lua staat in `game/lua/`, niet verspreid door Python-code
- Tests gebruiken een eigen server en wereld, nooit die waarop Koen meekijkt
- De server is alleen vanaf deze pc bereikbaar (`127.0.0.1`)
- Spelbestanden van Wube komen nooit in git
