# Contract Load Manager (Home Assistant custom integration)

Custom integration for Home Assistant (installable from the **Marketplace** / HACS) that keeps your
instantaneous electricity consumption **below your electricity contract limit** and automatically
sheds, then restores, your controllable loads:

- **Tesla EV charging**: reduce the charging amps in real time (`number.*_charging_amps`, Tesla Fleet /
  tesla_custom) and optionally stop/start charging (`switch.*_charging`);
- **Zendure home battery**: lower its AC input limit (`number.*_input_limit`, Zendure-HA), e.g. to `0 W`
  to stop grid charging while the house is at the limit.

Typical use case: you cannot shed your heating, so when the Linky apparent power (`SINSTS`/`PAPP`, in VA)
approaches the subscribed power (e.g. 9 kVA), the integration lowers the Tesla amps and the Zendure AC
input; as soon as consumption drops back under the limit (with hysteresis), the Zendure limit is restored
to its previous value and the **Tesla charge is raised to the maximum amps that still fit under the
limit** (capped by `max_amps`).

> 🇫🇷 En résumé : surveille la puissance instantanée (Linky TIC en VA ou capteur W), et si elle atteint la
> limite du contrat, réduit la charge de la Tesla (ampères) et de la batterie Zendure (input AC). Dès que la
> conso redescend, la Zendure revient à sa valeur d'avant et la Tesla **remonte au maximum possible**.

## How it works

Every `poll_interval` seconds the integration reads the configured power sensor and:

1. if power ≥ `contract_limit × (1 − safety_margin/100)` for `over_limit_delay` seconds → **shed**:
   - Zendure `input_limit` → `zendure_min_power` (default `0`);
   - Tesla amps → reduced by `amps_step` per cycle down to `min_amps` (**step** mode), or set directly to
     the amps that fit in the remaining headroom (**proportional** mode, needs the charger power sensor);
     if the target goes below `min_amps` and `tesla_stop_below_min` is on, charging is stopped via the switch;
2. if power ≤ `contract_limit × (1 − (safety_margin + restore_hysteresis)/100)` for `restore_delay` seconds →
   **restore**: the Zendure input limit goes back to the value it had before shedding, and the Tesla amps
   are set to the **maximum affordable**: `floor((effective_limit − house power) / (voltage × phases))`,
   clamped between `min_amps` and `max_amps` (the charger draw is read from the charger power sensor when
   configured, otherwise estimated from the current amps).

Writes to the same load are rate-limited by `write_cooldown` to avoid hammering the Tesla Fleet API or the
Zendure integration.

## Installation

1. In Home Assistant, open **Settings → Devices & services → Marketplace (HACS) → ⋮ → Custom repositories**,
   add `https://github.com/superfactsheet/ha-contract-load-manager` with category **Integration**
   (on HA < 2026.11, use the classic HACS flow with the same URL);
2. Click **Download**, then restart Home Assistant;
3. Go to **Settings → Devices & services → Add integration → "Contract Load Manager"** and fill the form.

## Configuration

| Field | Example |
| --- | --- |
| Power sensor | `sensor.linky_puissance_apparente` (SINSTS/PAPP, **VA**) or a Shelly sensor in **W** |
| Contract limit | `9000` for a 9 kVA contract with a VA sensor (same unit as the sensor!) |
| Safety margin / hysteresis | `5 %` / `10 %` |
| Tesla amps entity | `number.<car>_charging_amps` (Tesla Fleet or tesla_custom) |
| Tesla switch entity | `switch.<car>_charging` |
| Zendure power entity | `number.solarflow_2400_ac_plus_input_limit` (W, Zendure-HA) |
| Charger power sensor | wall connector / charger power sensor, required for **proportional** mode |

## Entities created

- `sensor.<name>_available_power` — headroom left before the effective limit (same unit as the power sensor);
- `sensor.<name>_status` — `ok` / `over_limit` / `shedding` / `disabled`, **with shedding details as
  attributes**: current power, effective limit, restore threshold, Tesla current/target amps and whether
  Tesla is being shed (plus amps before shed / charging stopped), Zendure current limit and whether it is
  being shed (plus limit before shed), and the `last_shed_at` / `last_restore_at` timestamps;
- `sensor.<name>_target_amps` — amps currently targeted for the EV;
- `binary_sensor.<name>_over_limit` — on when the effective limit is exceeded;
- `binary_sensor.<name>_tesla_shedding` — on while the Tesla charge is reduced/stopped by the manager;
- `binary_sensor.<name>_zendure_shedding` — on while the Zendure AC input is reduced by the manager;
- `switch.<name>_enabled` — master switch (loads are left untouched when off).

## Services

- `contract_load_manager.evaluate` — force an immediate evaluation.

## Notes & precautions

- Use **VA (apparent power)** from the Linky TIC when available: this is what the breaker trips on.
- Tesla commands go through the Fleet API and need the car awake; failures are logged, not fatal.
- With Zendure, prefer a mode where the Zendure app/manager does not fight the `input_limit` (e.g. avoid
  Smart Charging overriding it), and note `input_limit = 0` stops AC (grid) charging.
- Values from before a shed are kept in memory for information, but on restore the Tesla is raised to the
  maximum affordable amps (not necessarily its previous value); after a Home Assistant restart mid-shed,
  current values are used as the new baseline.
- The integration never touches loads when its own switch is off.
