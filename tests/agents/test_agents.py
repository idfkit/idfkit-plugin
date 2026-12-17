"""Checks for the sub-agents in agents/*.md.

Stdlib-only (unittest). The structural tests always run. Two groups need more and skip without it:

- the server tests import ``idfkit_mcp`` and check every tool, tool argument and ``idfkit://``
  resource an agent names against the server the plugin pins in ``.mcp.json``;
- the schema tests import ``idfkit`` and check every EnergyPlus object type an agent names against
  the newest schema idfkit ships.

CI installs the pinned server (which brings its idfkit) for both and sets
IDFKIT_AGENT_TESTS_REQUIRE_SERVER=1, which turns those skips into failures, so an agent that names a
tool the pinned server lacks, or an object type EnergyPlus removed, fails the build.
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import os
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
AGENTS = sorted((REPO_ROOT / "agents").glob("*.md"))
SKILLS = REPO_ROOT / "skills"
# Skills about writing Python against the idfkit library, which never call the MCP server
# (AGENTS.md, "Design boundary"). Their `name(...)` spans are library calls, not tool calls.
LIBRARY_SKILLS = {"developing-with-idfkit", "migrating-to-idfkit"}
# Every file that tells a model which tools to call: tool and resource names are checked in all of them.
TOOL_TEXTS = (
    AGENTS
    + sorted(p for p in SKILLS.glob("*/SKILL.md") if p.parent.name not in LIBRARY_SKILLS)
    + sorted((REPO_ROOT / "commands").glob("*.md"))
)

# Frontmatter keys Claude Code reads for a sub-agent. hooks, mcpServers and permissionMode are
# ignored for plugin agents, so an agent here must not rely on them.
ALLOWED_KEYS = {
    "name",
    "description",
    "tools",
    "disallowedTools",
    "model",
    "maxTurns",
    "skills",
    "effort",
    "color",
    "memory",
    "background",
    "isolation",
    "omitClaudeMd",
    "autoCompactWindow",
}
MODELS = {"sonnet", "opus", "haiku", "fable", "inherit"}
REQUIRE_SERVER = os.environ.get("IDFKIT_AGENT_TESTS_REQUIRE_SERVER") == "1"

# Server tools a read-only agent may still call although the server does not mark them read-only:
# they change session state (the loaded file, the latest simulation, downloads) but not the model.
# Every other tool the pinned server does not mark read-only must be in its disallowedTools.
READ_ONLY_AGENT_MAY_CALL = {
    "download_weather_file",
    "export_timeseries",
    "file_manager",
    "list_files",
    "load_model",
    "run_simulation",
    "store_files",
}
MCP_PREFIXES = ("mcp__plugin_idfkit_idfkit__", "mcp__idfkit__")
# Claude Code tools that change files or run commands: a read-only agent must deny them all.
WRITING_BUILTINS = {"Bash", "Edit", "NotebookEdit", "Write"}
PLUGIN_NAME = json.loads((REPO_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["name"]

# Summary report names the agents cite; checked against Output:Table:SummaryReports.
REPORT_NAMES = {
    "AllSummary",
    "AnnualBuildingUtilityPerformanceSummary",
    "EnvelopeSummary",
    "HVACSizingSummary",
    "InputVerificationandResultsSummary",
    "SensibleHeatGainSummary",
    "SystemSummary",
}

# snake_case words in backticks that are field names or result keys, not tools.
NOT_TOOLS = {
    "ddy_path",
    "do_plant_sizing_calculation",
    "do_system_sizing_calculation",
    "do_zone_sizing_calculation",
    "qa_flags",
    "system_outdoor_air_method",
    "thermal_resistance",
}

# Capitalised single words in backticks that are not EnergyPlus object types.
NOT_OBJECT_TYPES = REPORT_NAMES | {
    "Facility",
    "ConductionTransferFunction",
    "CombinedHeatAndMoistureFiniteElement",
    "MoisturePenetrationDepthConductionTransferFunction",
    "Standard62.1VentilationRateProcedure",
    "VentilationRateProcedure",
    "ZoneSum",
    "Yes",
    "No",
    "Bash",
    "Edit",
    "Write",
    "NotebookEdit",
}


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def _split(path: Path) -> tuple[dict[str, str], str]:
    """Frontmatter as flat strings (a YAML block list becomes "a, b") and the body."""
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    match = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.DOTALL)
    if not match:
        raise AssertionError(f"{path.name}: no frontmatter")
    meta: dict[str, str] = {}
    key = None
    for line in match.group(1).splitlines():
        item = re.fullmatch(r"\s+-\s+(.*)", line)
        if item and key is not None:
            meta[key] = ", ".join(v for v in (meta[key], _unquote(item.group(1))) if v)
            continue
        key, sep, value = line.partition(":")
        if not sep or line.startswith((" ", "\t")):
            raise AssertionError(f"{path.name}: unreadable frontmatter line {line!r}")
        key = key.strip()
        meta[key] = _unquote(value)
    return meta, match.group(2)


def _list(value: str) -> list[str]:
    return [item.strip() for item in value.strip("[]").split(",") if item.strip()]


def _code_spans(body: str) -> list[str]:
    return re.findall(r"`([^`\n]+)`", body)


def _skill(name: str) -> tuple[dict[str, str], str]:
    """A preloaded skill of this plugin, named bare or as ``<plugin>:<skill>``."""
    plugin, sep, bare = name.rpartition(":")
    if sep and plugin != PLUGIN_NAME:
        raise AssertionError(f"skill {name!r} is not one of this plugin's")
    path = SKILLS / bare / "SKILL.md"
    if not path.is_file():
        raise AssertionError(f"skill {name!r} does not exist")
    return _split(path)


class TestFrontmatter(unittest.TestCase):
    def test_there_are_agents(self) -> None:
        self.assertTrue(AGENTS)

    def test_keys_and_values(self) -> None:
        for path in AGENTS:
            with self.subTest(agent=path.name):
                meta, body = _split(path)
                self.assertLessEqual(set(meta), ALLOWED_KEYS, "unknown or ignored frontmatter key")
                self.assertEqual(meta.get("name"), path.stem)
                self.assertGreater(len(meta.get("description", "")), 80)
                model = meta.get("model", "inherit")
                self.assertTrue(model in MODELS or model.startswith("claude-"), model)
                if "maxTurns" in meta:
                    self.assertGreater(int(meta["maxTurns"]), 0)
                self.assertIn("## What to return", body, "the caller sees only the final message")

    def test_preloaded_skills_can_be_loaded(self) -> None:
        for path in AGENTS:
            meta, _ = _split(path)
            for skill in _list(meta.get("skills", "")):
                with self.subTest(agent=path.name, skill=skill):
                    self.assertTrue(skill.startswith(f"{PLUGIN_NAME}:"), "name it as <plugin>:<skill>")
                    skill_meta, skill_body = _skill(skill)
                    flag = skill_meta.get("disable-model-invocation", "false").lower()
                    self.assertNotEqual(flag, "true", "a model cannot load a user-only skill")
                    # A preloaded skill is injected with no arguments, so a task-style skill
                    # ("Search for weather data near: $ARGUMENTS") would arrive as an empty order.
                    self.assertNotIn("$ARGUMENTS", skill_body, "a preloaded skill must not expect arguments")

    def test_design_day_and_annual_are_never_combined(self) -> None:
        # EnergyPlus refuses -D with -a, so a run with both never starts.
        for path in TOOL_TEXTS:
            for span in _code_spans(path.read_text(encoding="utf-8")):
                with self.subTest(file=str(path.relative_to(REPO_ROOT)), span=span):
                    lowered = span.replace(" ", "").lower()
                    self.assertFalse("design_day=true" in lowered and "annual=true" in lowered, span)

    def test_readme_describes_each_agent(self) -> None:
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        for path in AGENTS:
            with self.subTest(agent=path.name):
                self.assertTrue("\n## Agents\n" in readme, "README has no Agents section")
                section = readme.split("\n## Agents\n", 1)[-1].split("\n## ", 1)[0]
                self.assertTrue(f"`{path.stem}`" in section, f"README's Agents section does not name {path.stem}")


def _read_only(tool: object) -> bool:
    annotations = getattr(tool, "annotations", None)
    if annotations is None:
        return False
    hint = getattr(annotations, "read_only_hint", None)
    if hint is None:
        hint = getattr(annotations, "readOnlyHint", None)
    return bool(hint)


def _pinned_server() -> tuple[set[str], dict[str, set[str]], set[str], set[str]]:
    """Tool names, each tool's arguments, resource URIs, and tools not marked read-only."""
    from fastmcp import Client
    from idfkit_mcp.server import mcp

    async def collect() -> tuple[set[str], dict[str, set[str]], set[str], set[str]]:
        async with Client(transport=mcp) as client:
            tools = await client.list_tools()
            resources = {str(r.uri) for r in await client.list_resources()}
            resources |= {
                str(getattr(t, "uri_template", None) or t.uriTemplate) for t in await client.list_resource_templates()
            }
        # MCP SDK v2 renames inputSchema to input_schema (and uriTemplate to uri_template, above).
        schemas = {t.name: getattr(t, "input_schema", None) or t.inputSchema for t in tools}
        args = {name: set(schema.get("properties", {})) for name, schema in schemas.items()}
        writers = {t.name for t in tools if not _read_only(t)}
        return set(args), args, resources, writers

    return asyncio.run(collect())


def _uri_pattern(template: str) -> re.Pattern[str]:
    parts = re.split(r"(\{[^}]+\})", template)
    return re.compile("".join("[^ ]+" if p.startswith("{") else re.escape(p) for p in parts) + "$")


@unittest.skipUnless(REQUIRE_SERVER or importlib.util.find_spec("idfkit_mcp"), "idfkit_mcp is not installed")
class TestPinnedServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pin = json.loads((REPO_ROOT / ".mcp.json").read_text(encoding="utf-8"))
        wanted = pin["mcpServers"]["idfkit"]["args"][0].split("@", 1)[1]
        from importlib.metadata import version

        installed = version("idfkit-mcp").lstrip("v")
        if installed != wanted.lstrip("v"):
            message = f"installed idfkit-mcp {installed} is not the pinned {wanted}"
            if REQUIRE_SERVER:
                raise AssertionError(message)
            raise unittest.SkipTest(message)
        cls.tools, cls.args, resources, cls.writers = _pinned_server()
        cls.resources = [_uri_pattern(r) for r in resources]

    def test_tools_and_arguments_exist(self) -> None:
        for path in TOOL_TEXTS:
            _, body = _split(path)
            for span in _code_spans(body):
                call = re.fullmatch(r"([a-z][a-z0-9_]*)\((.*)\)", span)
                if call:
                    name, arguments = call.groups()
                    with self.subTest(file=str(path.relative_to(REPO_ROOT)), call=span):
                        self.assertTrue(name in self.tools, f"{name} is not a tool")
                        for arg in re.findall(r"([a-z_]+)=", arguments):
                            self.assertTrue(arg in self.args[name], f"{name} has no argument {arg}")
                elif path in AGENTS and re.fullmatch(r"[a-z][a-z0-9]*(_[a-z0-9]+)+", span) and span not in NOT_TOOLS:
                    # Bare names are checked in the agents only; skills also name fields and result keys.
                    with self.subTest(file=str(path.relative_to(REPO_ROOT)), tool=span):
                        self.assertTrue(span in self.tools, f"{span} is not a tool")

    def test_disallowed_tools_exist(self) -> None:
        for path in AGENTS:
            meta, _ = _split(path)
            for entry in _list(meta.get("disallowedTools", "")):
                if entry.startswith("mcp__"):
                    with self.subTest(agent=path.name, tool=entry):
                        self.assertTrue(entry.rsplit("__", 1)[1] in self.tools, f"{entry} is not a tool")

    def test_read_only_agents_deny_every_writing_tool(self) -> None:
        for path in AGENTS:
            meta, _ = _split(path)
            if "Read-only" not in meta["description"]:
                continue
            denied = set(_list(meta.get("disallowedTools", "")))
            for builtin in sorted(WRITING_BUILTINS):
                with self.subTest(agent=path.name, tool=builtin):
                    self.assertTrue(builtin in denied, f"{builtin} is not denied")
            for tool in sorted(self.writers - READ_ONLY_AGENT_MAY_CALL):
                for prefix in MCP_PREFIXES:
                    with self.subTest(agent=path.name, tool=prefix + tool):
                        self.assertTrue(prefix + tool in denied, f"{prefix + tool} is not denied")

    def test_resources_exist(self) -> None:
        for path in TOOL_TEXTS:
            _, body = _split(path)
            for uri in re.findall(r"`(idfkit://[^`…]+)`", body):
                with self.subTest(file=str(path.relative_to(REPO_ROOT)), uri=uri):
                    concrete = re.sub(r"\{[^}]+\}", "x", uri)
                    self.assertTrue(any(p.match(concrete) for p in self.resources), uri)


@unittest.skipUnless(REQUIRE_SERVER or importlib.util.find_spec("idfkit"), "idfkit is not installed")
class TestObjectTypes(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from idfkit import get_schema
        from idfkit.versions import ENERGYPLUS_VERSIONS

        schema = get_schema(ENERGYPLUS_VERSIONS[-1])
        cls.types = set(schema.object_types)
        reports = schema.get_object_schema("Output:Table:SummaryReports")["patternProperties"][".*"]
        cls.reports = set(reports["properties"]["reports"]["items"]["properties"]["report_name"]["enum"])

    def test_report_names_exist(self) -> None:
        missing = REPORT_NAMES - self.reports
        self.assertFalse(missing, f"not summary reports: {sorted(missing)}")

    def test_object_types_exist_in_the_newest_schema(self) -> None:
        for path in AGENTS:
            _, body = _split(path)
            for span in _code_spans(body):
                if not re.fullmatch(r"[A-Z][A-Za-z0-9]*(:[A-Za-z0-9*]+)*", span) or span in NOT_OBJECT_TYPES:
                    continue
                if span.endswith(":*"):
                    prefix = span[:-1]
                    with self.subTest(agent=path.name, family=span):
                        self.assertTrue(any(t.startswith(prefix) for t in self.types), span)
                    continue
                with self.subTest(agent=path.name, object_type=span):
                    self.assertTrue(span in self.types, f"{span} is not an object type")


if __name__ == "__main__":
    unittest.main()
