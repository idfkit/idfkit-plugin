---
name: quick-sim
description: One-shot workflow — load a model, validate, simulate, and report results
disable-model-invocation: true
argument-hint: "<model-path>"
---

# Quick Simulation

Run a complete simulation workflow for: $ARGUMENTS

1. Load the model with `load_model`
2. Read the `idfkit://model/summary` resource for a brief overview
3. Validate with `validate_model` and `check_model_integrity` — report any issues but continue if non-critical
4. Check for weather data — if no weather file is configured, `search_weather_stations` based on the model's Site:Location, then `download_weather_file` and pass its EPW path as `weather_file` (a search alone leaves the run with no weather)
5. Run `run_simulation` with `annual=true` and the weather file. If equipment is autosized, first make sure `SimulationControl` turns on zone, system and plant sizing, so EnergyPlus sizes before the annual period. Do not also pass `design_day=true`: EnergyPlus refuses `-D` with `-a`
6. Read the `idfkit://simulation/results` resource and present:
   - Total energy consumption and intensity (kWh/m2)
   - Energy breakdown by end-use
   - Peak loads
   - Unmet hours: the occupied heating and cooling values from the `Facility` row of SystemSummary
     "Time Setpoint Not Met", and the combined count they bound (between the larger and the sum),
     against ASHRAE 90.1's limit of 300 hours with heating or cooling unmet, combined
   - Any QA flags, simulation errors, or warnings
7. Use `view_simulation_report` to open the interactive report viewer for deeper exploration
8. Ask user if they want to fix any issues and re-run, or if they want to explore specific results in more detail
