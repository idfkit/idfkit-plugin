<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/idfkit/idfkit-brand/identity-2026.5/marks/mark-on-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/idfkit/idfkit-brand/identity-2026.5/marks/mark-on-light.svg">
    <img alt="idfkit" width="72" src="https://raw.githubusercontent.com/idfkit/idfkit-brand/identity-2026.5/marks/tile.png">
  </picture>
</p>

# idfkit-plugin

A Claude Code and Codex plugin that bundles the idfkit MCP and language servers with skills for EnergyPlus modelling.

[idfkit](https://idfkit.com) · [Developers](https://developers.idfkit.com) · [EnergyPlus docs](https://docs.idfkit.com) · [Envelop](https://app.idfkit.com) · [MCP](https://mcp.idfkit.com) · [Shoebox](https://shoebox.idfkit.com) · [GitHub](https://github.com/idfkit)

[![Release](https://img.shields.io/github/v/release/idfkit/idfkit-plugin)](https://github.com/idfkit/idfkit-plugin/releases) [![Build status](https://img.shields.io/github/actions/workflow/status/idfkit/idfkit-plugin/tests.yml?branch=main)](https://github.com/idfkit/idfkit-plugin/actions/workflows/tests.yml?query=branch%3Amain) [![License](https://img.shields.io/github/license/idfkit/idfkit-plugin)](https://github.com/idfkit/idfkit-plugin/blob/main/LICENSE)

The agentic plugin for [idfkit](https://idfkit.com) — EnergyPlus building energy
modeling for AI coding assistants. It bundles everything an agent needs to create,
validate, simulate, and reason about building energy models, and installs across
Claude Code, Cursor, Copilot, Gemini, Codex, and any MCP-capable client.

## What's in the box

| Layer | What it does |
|---|---|
| **MCP server** (`uvx idfkit-mcp@<version>`, pinned in `.mcp.json`) | Tools and `idfkit://…` resources to load, query, edit, validate, and simulate IDF / epJSON models. |
| **`developing-with-idfkit` skill** | Discovers the idfkit installed in your project and loads **version-matched** reference docs for writing Python against the library. |
| **`migrating-to-idfkit` skill** | Ports a Python codebase from archetypal, eppy or geomeppy to idfkit's native API without silently changing results: inventory, consumer contract, a regression baseline captured under the old stack, then a staged port. Builds on `developing-with-idfkit` and the superpowers process skills. |
| **Workflow skills** | Task playbooks that orchestrate the MCP tools: `simulate`, `validate`, `new-model`, `load-model`, `energy-audit`, `weather`, `upgrade-version`, `docs`. |
| **`idf-conventions` skill** | EnergyPlus and idfkit naming and modelling conventions, which Claude loads by itself when it works on IDF, epJSON or Python files. Not a command you run. |
| **`building-energy-sci-review-extension` skill** | Extension for the separate `sci-review` plugin, whose `scientific-review` skill finds and loads it: adds a building physicist perspective, a building-energy reference document and idfkit model checks to a review panel. Not for direct use. |
| **Agents** | Focused sub-agents: `energy-modeler`, `envelope-analyst`, `hvac-designer`. |
| **Commands & hooks** | `/quick-sim` slash command; a `SessionStart` hook (`scripts/check-deps.sh`) that reports at startup whether `uvx` and an EnergyPlus installation are present, with a warning for each one missing; a `PreToolUse` context hook (`scripts/inject-idf-context.sh`) that nudges agents toward the structured MCP tools when they touch `.idf` / `.epJSON` / `.epw` / `.ddy` files. |
| **LSP** | Python LSP for idfkit-based code (`idfkit-lsp`) via `.lsp.json`. |

> **Note on the LSP.** `idfkit-lsp` is a language server for *Python code that
> imports idfkit* — it does **not** provide an IDF/epJSON language server. Because
> it registers `.py` → `python`, the host attaches it to **every** Python file in
> the project, where it coexists with (and may compete with) your primary Python
> LSP such as Pylance, pyright, or ruff-lsp. If your editor supports scoping a
> server by workspace or activation pattern, narrow it to idfkit projects.

## Two contexts, two surfaces

The plugin deliberately separates two kinds of work:

- **Writing Python code _with_ idfkit** (`import idfkit`) → the **`developing-with-idfkit`
  skill**. It resolves the idfkit installed in your project and loads the reference
  set that matches that exact version, so guidance never drifts from the API your
  code runs against. This works **without the MCP server** — it's pure library
  authoring.
- **Interacting with an IDF model _through_ the assistant** → the **MCP server** plus
  the **workflow skills**. Here the agent calls tools (`load_model`, `run_simulation`,
  …) rather than writing idfkit code.

The reference documentation lives **inside the idfkit pip package** (>=0.13, at
`idfkit/.agents/skills/developing-with-idfkit/`), not in this repo. The skill just
discovers and routes to it — install once, and every project automatically gets the
docs matched to its pinned idfkit version.

## Agents

Three sub-agents ship with the Claude Code plugin. Claude hands work to one when the task matches
its description; to choose one yourself, ask for it by name ("use the hvac-designer agent to size
the chilled water loop").

| Agent | Use it for | Changes the model? |
|---|---|---|
| `energy-modeler` | Whole-model work: building a model from a description; changing loads, schedules, geometry or simulation settings; running simulations and resolving their QA flags. | Yes |
| `hvac-designer` | Adding, replacing, sizing or troubleshooting HVAC: zone equipment, air, plant and condenser loops, controls, outdoor air, unmet hours. | Yes |
| `envelope-analyst` | Reviewing constructions, glazing and window-to-wall ratio against ASHRAE 90.1, returning a compliance table and recommended changes. | No: it cannot call the editing tools |

- The agents work on the model loaded in the idfkit MCP server, which they share with the main
  conversation. Run one modifying agent at a time, and save with `save_model` when you want to
  keep the result: agents leave their edits unsaved unless asked.
- Each agent ends with a report: what changed, the validation and simulation results, the
  assumptions it made, and what it could not assess.
- Simulation steps need EnergyPlus (see Requirements). Without it the agents still edit and
  validate, and say that the model has not been simulated.
- Agents are a Claude Code feature: they install with the full plugin only. The `npx skills`,
  `gh skill`, Gemini and Codex installs carry the skills (and the Codex manifest the MCP server),
  but no agents.

## Installation

### Claude Code — full plugin (recommended)

Installs the MCP server, the LSP, skills, agents, commands, and hooks together:

```
/plugin marketplace add idfkit/idfkit-plugin
/plugin install idfkit@idfkit
```

### Cross-agent skills — `npx skills`

[`skills`](https://github.com/vercel-labs/skills) is a cross-agent installer
(Claude Code, Cursor, Copilot, Gemini CLI, Codex, …). Install the package-authoring
skill at the user level so it works across every project:

```bash
npx skills add idfkit/idfkit-plugin -s developing-with-idfkit -g
```

`-s` picks a specific skill; `-g` installs globally (drop it to install into the
current project's `.<agent>/skills/`). Omit `-s` to add the workflow skills too —
those pair with the MCP server below.

### GitHub Copilot

```bash
gh skill install idfkit/idfkit-plugin developing-with-idfkit --scope user
```

### Cursor

```bash
gh skill install idfkit/idfkit-plugin developing-with-idfkit --agent cursor --scope user
```

### Gemini CLI

```bash
gemini skills install https://github.com/idfkit/idfkit-plugin.git
```

### OpenAI Codex

From inside a Codex session, run `$skill-installer` and point it at
`idfkit/idfkit-plugin`. The repo also ships a `.codex-plugin/` manifest.

### MCP server — any MCP-capable client

For Claude Desktop, ChatGPT, or other MCP clients, add the server directly, pinned
to the version the plugin's own [`.mcp.json`](.mcp.json) names:

```json
{
  "mcpServers": {
    "idfkit": { "command": "uvx", "args": ["idfkit-mcp@<version>"] }
  }
}
```

Pin a version. Without one, `uvx` runs whatever is newest on the day, so a release
reaches your client the moment it publishes, reviewed by nobody in between. The
plugin itself always pins, and you type no version when you install it.

## Requirements

- **Python 3.10+** with **idfkit >= 0.13** installed in your project — required for
  the `developing-with-idfkit` skill to find version-matched references. Older
  idfkit falls back to [docs.idfkit.com](https://docs.idfkit.com).
- **[uv](https://docs.astral.sh/uv/)** (`uvx`) to run the `idfkit-mcp` server.
- **EnergyPlus** installed on the host to run simulations (idfkit discovers it via
  `$ENERGYPLUS_DIR`, `$PATH`, or standard install locations).

## How discovery works

The `developing-with-idfkit` skill runs
[`scripts/discover.py`](skills/developing-with-idfkit/scripts/discover.py), which:

1. Detects the active interpreter, in priority order: `$VIRTUAL_ENV` → `./.venv` →
   `../.venv` → `<git-root>/.venv` → `$CONDA_PREFIX` → `pipenv` → `poetry` → `pdm` →
   `uv` → system `python3` / `python`.
2. Runs `import idfkit; print(idfkit.__path__[0])` to locate the installed package.
3. Loads `<idfkit_path>/.agents/skills/developing-with-idfkit/SKILL.md` and routes
   into its `references/`.
4. Falls back with actionable instructions when idfkit is missing or predates
   bundled skills (upgrade, or use docs.idfkit.com). When idfkit is missing, the
   instruction names the install command for the environment detected in step 1:
   `<venv python> -m pip install idfkit` for a virtual environment, `conda install
   -c conda-forge idfkit`, `pipenv install idfkit`, `poetry add idfkit`,
   `pdm add idfkit` or `uv add idfkit`; for a system interpreter it names
   `<python> -m pip install idfkit` and advises creating a virtual environment first.

## License

MIT — see [LICENSE](LICENSE).
