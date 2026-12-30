# ⚠️ ANM Avertizări – Romanian weather warnings for Home Assistant

[![Open your Home Assistant instance and open this repository inside HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=RazvanR1&repository=ANM-Avertizari&category=integration)
![Version](https://img.shields.io/badge/version-0.1.2-blue)
[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/)
[![Tests](https://github.com/RazvanR1/ANM-Avertizari/actions/workflows/tests.yml/badge.svg)](https://github.com/RazvanR1/ANM-Avertizari/actions/workflows/tests.yml)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-support-FFDD00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/razvanr1)
[![Revolut](https://img.shields.io/badge/Revolut-support-191C1F?logo=revolut&logoColor=white)](https://revolut.me/mirceah6ec)

**The official weather warnings of the Romanian National Meteorological Administration (ANM),
for your county and your house – including the short-term _nowcasting_ warnings.** No account,
no API key: the data comes straight from meteoromania.ro.

> 🇷🇴 [Descriere în română mai jos](#-pe-scurt-în-română)

## What it does

| | |
|---|---|
| 🟡🟠🔴 **The code that matters for you** | *Active code* and *Next code* sensors (`verde` / `galben` / `portocaliu` / `rosu`) with the text, start and end of the warning. |
| ⚡ **Nowcasting** | The warnings ANM issues for the next hours (storms, hail, wind, fog…), refreshed every 2 minutes. These are **not** in the MeteoAlarm feed. Optionally only those that name your locality. |
| 🏔️ **Mountain zones done right** | When ANM colours only the mountain or depression part of a county, the integration checks whether *your house* is inside that zone. A “wind at the mountain” warning no longer alarms someone in the plain. |
| 🧩 **Information vs. code** | ANM often sends a no-code *information* and a coded warning in one message. They are told apart, so you get the real interval and level for your county. |
| 🌬️ **One sensor per phenomenon** | Wind, rain, snow, black ice, heat wave, frost, fog, thunderstorm – `on` while a code for it is active. |
| 🔔 **New-warning events** | An event entity and the `anm_avertizare_noua` bus event fire once for every new warning that applies to you – perfect for notifications. |
| 🖱️ **UI setup** | Pick the county, optionally a locality; your home location is filled in. Add it again for other places. |

## Installation

1. HACS → ⋮ → *Custom repositories* → `https://github.com/RazvanR1/ANM-Avertizari`, category *Integration*.
2. Download **ANM Avertizări** and restart Home Assistant.
3. *Settings → Devices & services → Add integration → ANM Avertizări*.

## Entities

| Entity | State | Useful attributes |
|---|---|---|
| `sensor.anm_<place>_active_code` | highest code active now | `titlu`, `text`, `inceput`, `sfarsit`, `fenomene`, `avertizari` |
| `sensor.anm_<place>_next_code` | highest code that has not started yet | same |
| `sensor.anm_<place>_nowcasting` | highest active nowcasting code | same + `localitati` |
| `binary_sensor.anm_<place>_<phenomenon>` | on / off | `cod`, `sfarsit`, `nowcasting` |
| `event.anm_<place>_new_warning` | event types `general`, `nowcasting` | the warning |

## Automation example

```yaml
alias: Nowcasting – put the car under the roof
triggers:
  - trigger: event
    event_type: anm_avertizare_noua
    event_data:
      sursa: nowcasting
conditions:
  - condition: template
    value_template: "{{ trigger.event.data.cod in ['portocaliu', 'rosu'] }}"
actions:
  - action: notify.notify
    data:
      title: "ANM: cod {{ trigger.event.data.cod }}"
      message: "{{ trigger.event.data.text }} (până la {{ as_datetime(trigger.event.data.sfarsit).strftime('%H:%M') }})"
```

## How it works

Every 2 minutes the integration reads ANM's nowcasting XML (`avertizari-nowcasting-xml.php`) and, every
10 minutes, the general warnings XML (`avertizari-xml.php`). The general file marks the coloured counties
and zones and sends their shapes; the integration checks your location against them. Nothing leaves your
Home Assistant except these two downloads.

**Not affiliated with ANM.** The official source is always [meteoromania.ro](https://www.meteoromania.ro/avertizari/).

---

## 🇷🇴 Pe scurt, în română

**Avertizările meteo oficiale ANM pentru județul și casa ta, inclusiv avertizările _nowcasting_.**
Fără cont, fără cheie API: datele vin direct de pe meteoromania.ro.

- **Cod activ** și **Cod următor**: verde / galben / portocaliu / roșu, cu textul, ora de început și de sfârșit.
- **Nowcasting**: avertizările pentru orele următoare, verificate la 2 minute. Nu apar în MeteoAlarm. Opțional, doar cele care îți numesc localitatea.
- **Zonele de munte**: când ANM colorează doar zona de munte sau de depresiune a județului, integrarea verifică dacă locația casei tale e în zona respectivă.
- **Informare vs. cod**: un mesaj ANM care conține și o informare și o atenționare e separat corect, deci primești intervalul și codul real pentru județul tău.
- **Un senzor pe fenomen**: vânt, ploi, ninsoare, polei, caniculă, ger, ceață, furtună.
- **Eveniment la avertizare nouă**: `anm_avertizare_noua` și o entitate event, pentru notificări.
- **Configurare din interfață**: alegi județul și, opțional, localitatea.

Instalare: HACS → *Custom repositories* → `https://github.com/RazvanR1/ANM-Avertizari` (Integration), apoi
*Setări → Dispozitive și servicii → Adaugă integrare → ANM Avertizări*.

**Nu e afiliată ANM.** Sursa oficială rămâne [meteoromania.ro](https://www.meteoromania.ro/avertizari/).

## License

MIT
