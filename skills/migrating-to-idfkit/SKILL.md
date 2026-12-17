---
name: migrating-to-idfkit
description: "Port a Python codebase from archetypal, eppy or geomeppy to idfkit's native API without silently changing simulation results: inventory, regression baseline under the old stack, staged port, parity check. Use when someone wants to drop or replace archetypal, eppy or geomeppy (IDF, newidfobject, Sql, add_block), or asks whether results stay the same after switching. Not for upgrading an IDF file to a newer EnergyPlus version (upgrade-version) or new idfkit code (developing-with-idfkit)."
argument-hint: "[repo-path]"
allowed-tools: Bash(python ${CLAUDE_SKILL_DIR}/scripts/inventory.py:*) Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/inventory.py:*)
---

# Migrating a codebase to idfkit

This skill swaps archetypal, eppy and geomeppy for idfkit's **native** API (not its eppy-compatible methods) in an EnergyPlus Python codebase. What people want is "use idfkit **and keep every number my users rely on**", so the work is built around proving the results did not change: freeze outputs under the old stack, port, then compare at an agreed tolerance. The order of work, the review gates and the pitfalls all serve that proof.

## Skills this one leans on

- **superpowers:using-superpowers**: load it first. The phases below map onto `brainstorming` → `writing-plans` → `subagent-driven-development` (or `executing-plans`) → `requesting-code-review` → `finishing-a-development-branch`; follow those for the mechanics. Without superpowers, follow the same phases inline: an approved design doc, a written plan, implement-then-review per task, a final whole-branch review.
- **developing-with-idfkit**: the version-matched idfkit API reference. Invoke it once idfkit is installed in the project (without it as a skill, run `${CLAUDE_SKILL_DIR}/../developing-with-idfkit/scripts/discover.py --project-dir <repo>`), and read its topic files (`document-and-objects`, `geometry-builders-and-zoning`, `schedule-evaluation`, `result-parsing`, `simulation-execution`, `version-migration`, …) before writing code against them. Give every implementer subagent the same instruction.

Bundled with this skill:

- `references/api-mapping.md`: old call → idfkit native equivalent, with the behavioural differences. Read before planning; give it to implementers.
- `references/pitfalls.md`: the traps that cost real migrations days. Read before planning; point reviewers at it.
- `references/baseline-and-parity.md`: capturing a baseline worth trusting and comparing against it. Read before writing the first task.
- `scripts/inventory.py`: deterministic inventory of old-library usage. Run it first.

## Phase 1: Recon (before saying anything substantive)

1. Run `python ${CLAUDE_SKILL_DIR}/scripts/inventory.py <repo>`. It lists imports (notebooks included), old-API and constructor calls, the files that concentrate them, and the public functions and attributes whose annotations expose old-library types (`IDF`, `Sql`, `EpBunch`, `Schedule`), tests listed separately. That last list is the breaking surface.
2. Find the **downstream consumers** (other repos, notebooks, services) and read what they actually call; ask the user if they are not obvious, and offer to clone them. Consumers usually touch old-library objects in one or two lines, which turns a "breaking rewrite" into a one-line consumer migration.
3. Split the public interface into two layers and say so plainly:
   - **Inputs and computed results** (pydantic models, pandas frames, numbers) stay identical.
   - **Old-library objects that leak out** (`.idf`, `.sql`, callbacks typed on `IDF`, `obj.add_to_idf(idf)` methods) break on purpose. Flag them as breaking in the changelog (the version number is the maintainers' call) and give each consumer-facing leak a project-owned replacement, such as a `results.hourly_timeseries(names)` method instead of exposing `Sql.timeseries_by_name`; never an eppy-shaped shim.
4. Count the **mirror classes**: project classes that each copy one EnergyPlus object (`Material`, `People`, `RunPeriod`, … with eppy-style fields and an `obj.add(idf)` method), grown because eppy validated nothing. idfkit validates every field, so they become duplicates; task 11 retires them.
5. Note the EnergyPlus versions CI runs and the versions the code handles (per-version tables, version checks, `EnergyPlusVersion` defaults), whether a base IDF is loaded and migrated, and which old-library behaviours the code relies on implicitly (see `pitfalls.md`).

## Phase 2: Brainstorm the contract (superpowers:brainstorming)

Ask *why* the user is migrating: the answer sets how much must stay byte-identical. Then settle, one question at a time:

- **The EnergyPlus releases the application must support**, oldest to newest. Ask; CI often tests fewer releases than users run. Compare the answer with the versions recon found and with `idfkit.ENERGYPLUS_VERSIONS`, and settle every gap: a release CI skips joins the CI matrix, a release idfkit lacks is out of scope. Record the range; tasks 2 and 12 and Phase 5 use it.
- Which consumer-facing leaks get replacements and which simply break.
- Whether zone and object names must stay identical (usually yes: they become labels in stored results).
- The parity tolerance, what happens on a miss (stop, explain, the user signs off; never loosen silently), and who signs off.
- The approach. Recommend **freeze a baseline, then switch everything on one branch in dependency order**: the model object is threaded through everything, so module-by-module bridges are throwaway work. Mention the alternatives in one line each.
- Whether any existing test asserts simulated outputs. Usually none does, so the unit tests alone cannot prove parity.

Write the design doc, review it (yourself or with a fresh subagent), and get the user's approval.

## Phase 3: Plan (superpowers:writing-plans)

Use this task order, adapting names to the codebase. Each task lands with its tests green, except the red window below.

1. **Baseline capture (old stack still installed).** See `baseline-and-parity.md`. Include a check that the baseline models are physically plausible, and implement each new consumer-facing method on the old stack so the regression test already uses the final API.
2. **Dependency + settings.** Pin idfkit to a minor series (e.g. `>=1.3,<1.4`: parity is proven only for the version tested; move a release-candidate pin to the final release before merging). Replace `EnergyPlusVersion` with version tuples and `find_energyplus`, with the default version chosen from the agreed range.
3. **Results reading.** Replace archetypal `Sql` with idfkit `SQLResult` plus project-owned frame builders that reproduce the old frame shape exactly. This can land while the old stack still builds models.
4. **Document and schedule helpers.** Build the base document programmatically (`idfkit.new_document(version)`, then `doc["Zone"].add(name, ...)` through typed collections) rather than loading and migrating a packaged IDF. Add a value-schedule writer that reproduces the old schedule objects exactly. Nothing is rewired yet.
5. **Object writers** (the lowest layer that takes the model object).
6. **Components** that call those writers.
7. **Geometry** (zones, surfaces, windows, shading, matching, rotation).
8. **Build, simulate, run**: the regression test turns green again here.
9. **Legacy paths** (older builders, CLIs, notebooks, scripts).
10. **Remove the old dependencies**, declare the transitive deps they provided, and write the changelog under `Unreleased` with the breaking list and the consumer migration snippet. Do not bump the version or name a release.
11. **Retire mirror classes** (if any), once parity holds. Call `doc["Type"].add(name, **snake_case_fields)` at their call sites (`doc.get_collection(type_name).add(...)` for a type held in a variable), keep only real helpers (reuse-or-replace writer, version-renamed field lookup, domain libraries), and carry every non-schema default over explicitly. Domain models consumers use (components stored in a database, say) are not mirrors. Gate it with byte-identical IDF snapshots (`baseline-and-parity.md`), not the simulation tolerance.
12. **Type the code per EnergyPlus release** (idfkit ≥ 1.3), once parity holds, behind the same byte-identical gate: one `IDFDocumentV…` type per release in the agreed range, as `api-mapping.md` §8 describes, and `idfkit check --targets <releases>` in pre-commit and CI. Expect the type checker to find real bugs (fields one release names differently, fields an object type does not have); fix them as separate, reviewed changes.

Tasks 5-8 share the model object, so tests of not-yet-ported modules fail between them. State it in the plan as a ruling ("tests of ported code and unrelated tests must pass; end-to-end tests may fail until task 8") so nobody chases it.

Put the pitfalls that apply to a task *in that task's text*: implementers see only their own brief.

## Phase 4: Execute (superpowers:subagent-driven-development)

Recommend subagent-driven execution: tasks hand each other exact signatures, and during the red window only per-task review catches a wrong turn.

- Brief every implementer to read `api-mapping.md` and the relevant developing-with-idfkit references, to use the native API only (`doc["Zone"].add(name, ...)`, not `doc.add("Zone", ...)`), and to stop and report rather than loosen a tolerance or guess at a bug to reproduce.
- Give reviewers **named risks** for the task from `pitfalls.md` (duplicate-name semantics, type-limits objects, weekday mapping, zone naming, units, output objects, connection lifetime) and the reference artefacts (captured IDFs, fixtures).
- Use stronger models for geometry and build/simulate tasks and their reviews.
- When the old library turns out to be wrong (wrong surface pairing, nondeterministic ordering), decide explicitly between reproducing it for parity and fixing it, record the decision, and pin the difference in a test. Fixes that change results become separate follow-ups unless the user wants them now.

## Phase 5: Finish

Before offering merge or PR options (superpowers:finishing-a-development-branch):

- Run the final whole-branch review and give it the consumers' actual call sites to walk.
- Re-run `inventory.py`: expect zero old-library imports, and no old-API calls except idfkit's own `removeidfobject` and `copyidfobject` (its other eppy-shaped methods would keep un-ported code running silently). Read any remaining `simulate`, `rotate` or `scale` hit: it may be the project's own method.
- Expect no `doc.add("Type", ...)` left, pyright clean, and `idfkit check --targets <releases>` clean for every release in the agreed range.
- Check pre-commit and CI **against the main branch**, not an earlier commit of the migration branch.
- Search every written IDF, tests and snapshots included, for `np.` (see `pitfalls.md`).
- Run the suite (at least the no-simulation tests) under every EnergyPlus release in the agreed range, and check that CI's matrix covers each one.
- Benchmark old against new on the same machine and model: import time, first build in a fresh process (where a base-file migration hides, tens of seconds), later builds, a full run. Report results equality alongside.
- List every decision made on the user's behalf with its cost if wrong, and the follow-ups that change results (each needs its own baseline and sign-off).
