# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.4.0] - 2026-12-24

### Changed

- The plugin delivers `idfkit-mcp` 0.13.0 and `idfkit-lsp` 0.6.0, each pinned exactly. Both run on
  idfkit 1.4.1. In `idfkit://simulation/results`, unmet-hour totals now come from the `Facility`
  row in occupied hours, and the unmet-hours flags judge ASHRAE 90.1's combined limit of 300 hours.
- The `energy-modeler`, `hvac-designer` and `envelope-analyst` agents are rewritten against what the
  pinned idfkit-mcp actually does. Each confirms which model is loaded, simulates before calling a
  model done (a design-day run needs no weather file), names the ASHRAE edition it applies, and
  ends with a defined report for its caller. `hvac-designer` now covers sizing flags, design days,
  thermostats and zone equipment lists, loop topology, outdoor air, condenser loops,
  `HVACTemplate:*`, node naming and 62.1 ventilation. `envelope-analyst` is read-only, reads full
  constructions, takes U-factors and SHGC from `EnvelopeSummary` or a hand calculation with air
  films and framing, separates whole-window from centre-of-glass values, covers slabs, below-grade
  walls and doors, and says what EnergyPlus cannot show (thermal bridges, condensation).
- All three agents preload the `idfkit:idf-conventions` skill. `energy-modeler` and
  `hvac-designer` have 60 turns and `envelope-analyst` 30. `envelope-analyst` cannot run Bash or
  Claude Code's file-editing tools.
- The README describes each agent, how to call one, and that agents come with the Claude Code
  plugin only.

### Added

- The `migrating-to-idfkit` skill, which ports a Python codebase from archetypal, eppy or geomeppy
  to idfkit's native API without silently changing simulation results. It inventories old-library
  usage (`scripts/inventory.py`), maps the public interface and its downstream consumers, captures a
  regression baseline under the old stack before any code changes, and ports module by module in
  dependency order through the superpowers process skills. Its references map old calls to idfkit
  equivalents and list the behaviours that change results unnoticed, such as duplicate-name
  handling, schedule weekday mapping, zone naming, default constructions and output objects. After
  parity, it retires classes that mirror single EnergyPlus objects behind a byte-identical IDF
  snapshot gate, and it warns that numpy scalars passed to `doc.add` can reach the IDF text as
  `np.float64(...)`. It follows idfkit 1.3: objects are created through their typed collection, and
  a final task types the code per EnergyPlus release (per-release document unions, `Any<Class>`
  stubs, `idfkit check --targets`).
- `tests/agents/test_agents.py`, run in CI against the idfkit-mcp that `.mcp.json` pins, checks
  every agent's frontmatter and preloaded skills, and every tool, tool argument, resource and
  EnergyPlus object type it names. A preloaded skill must be named `idfkit:<skill>` and take no
  arguments, and a read-only agent must deny every tool that writes.

### Fixed

- The `envelope-analyst` agent gave roof U-factor targets of 0.027 to 0.063 labelled W/m²·K; those
  are ASHRAE 90.1 values in Btu/h·ft²·°F. It now states the unit rule and has the criteria looked
  up for the stated edition and climate zone. It also named `Construction:InternalSource`, which
  EnergyPlus replaced with `ConstructionProperty:InternalHeatSource` in 9.5, and left out
  Table 5.5-0.
- The `simulate` skill and `/quick-sim` gave ASHRAE 90.1's unmet-hour limit as 300 hours each for
  heating and cooling. It is 300 hours in which any zone is unmet for heating or cooling, combined;
  both now read the `Facility` row and report the bounds of the combined count.
- The `idf-conventions` skill called object names case-sensitive; EnergyPlus and idfkit treat them
  as case-insensitive. It and the `validate` skill no longer say `check_model_integrity` checks
  HVAC references or controls beyond what it does.
- The `simulate` skill and `/quick-sim` told the agent to run `design_day=true, annual=true`
  together. EnergyPlus refuses `-D` with `-a`, so the run never started; they now run `annual=true`
  with the sizing flags on.
- The startup hook looks for EnergyPlus where idfkit does (`ENERGYPLUS_DIR`, `PATH`, `/opt/eplus`
  and the platform install roots, resolving a symlinked `ENERGYPLUS_DIR`) and picks the newest
  version, so it no longer warns on hosts where simulation works. It no longer suggests an
  `energyplus_dir` plugin option, which the plugin never declared.
- The README lists the `building-energy-sci-review-extension` skill, separates `idf-conventions`
  (loaded automatically) from the workflow skills, describes the `SessionStart` dependency check,
  includes the LSP in the full-plugin install and gives the install command that discovery
  actually suggests for each environment, as AGENTS.md now does too.

## [0.3.1] - 2026-11-04

### Fixed

- The building-energy fixture in `tests/fixtures/sci-review/` lists the two defects of `calibration_error` in `src/bem/units.py` that it previously omitted: `zip` pairs simulated and billed months by position and silently truncates a shorter bill series, and the relative error divides by a month billed at zero. A panel that reports them is now credited with detections rather than charged with false positives.
- Every defect entry of that fixture's `manifest.json` carries a boolean `domain` field: true when recognising the defect requires building-energy knowledge, false for a general programming or numerical defect. The seven original seeded defects are `true` and the two `calibration_error` defects are `false`, so a scorer can measure building-energy attribution over the domain defects only. A defect entry without the field is treated as `true`.

## [0.3.0] - 2026-11-04

### Added

- The `building-energy-sci-review-extension` skill, an extension for the `sci-review` plugin. It adds a building physicist perspective to a scientific code review, covering heat-transfer and psychrometric relations, energy balances, IP and SI conversions and simulation time conventions, and runs `validate_model` and `check_model_integrity` on the IDF and epJSON files under review, without running a simulation or modifying a model. A seeded fixture for it is in `tests/fixtures/sci-review/`.

## [0.2.0] - 2026-11-02

First tagged release. Version 0.1.0 was never tagged, and its number covered every change listed here, so existing installations did not receive them as updates.

### Added

- Skills for simulation, validation, new models, loading models, energy audits, weather, version upgrades, IDF conventions and documentation lookup.
- The `developing-with-idfkit` skill, which discovers the reference documentation bundled with the installed idfkit package.
- The `energy-modeler`, `envelope-analyst` and `hvac-designer` agents, the `/quick-sim` command and context hooks for model and weather files.
- Plugin manifests for Claude Code and Codex.
- Workflows that adopt idfkit and EnergyPlus releases as pull requests, and a consumer register check in CI.

### Changed

- The plugin delivers `idfkit-mcp` 0.11.1 and `idfkit-lsp` 0.4.0, each pinned exactly. Both run on idfkit 1.1.1.
- The skills state EnergyPlus 26.2.0 as the latest supported version.

### Removed

- The `--prerelease=allow` flag in `.lsp.json`, because `idfkit-lsp` now depends on a stable idfkit.

[Unreleased]: https://github.com/idfkit/idfkit-plugin/compare/v0.4.0...HEAD
[0.4.0]: https://github.com/idfkit/idfkit-plugin/compare/v0.3.1...v0.4.0
[0.3.1]: https://github.com/idfkit/idfkit-plugin/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/idfkit/idfkit-plugin/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/idfkit/idfkit-plugin/releases/tag/v0.2.0
