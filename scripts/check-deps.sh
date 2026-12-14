#!/usr/bin/env bash
# check-deps.sh — Verify idfkit plugin dependencies on session startup

set -euo pipefail

issues=()
info=()

# 1. Check uvx
if command -v uvx &>/dev/null; then
    info+=("uvx: available ($(uvx --version 2>/dev/null || echo 'unknown version'))")
else
    issues+=("uvx is not installed. Install uv (https://docs.astral.sh/uv/getting-started/installation/) to use the idfkit MCP server and LSP.")
fi

# 2. Look for an EnergyPlus installation where idfkit (and so the MCP server) looks for one:
#    $ENERGYPLUS_DIR, `energyplus` on PATH, /opt/eplus, then EnergyPlus* directories under the
#    platform's install roots. The server inherits the environment Claude Code starts from, so
#    ENERGYPLUS_DIR set there reaches it.
ep_dir=""
ep_version=""

# Like idfkit, an installation needs both the executable and Energy+.idd.
ep_is_install() {
    [[ -d "$1" ]] && { [[ -e "$1/energyplus" ]] || [[ -e "$1/energyplus.exe" ]]; } && [[ -f "$1/Energy+.idd" ]]
}

ep_version_of() {
    local dir="$1" v=""
    if [[ -f "$dir/Energy+.idd" ]]; then
        v=$(sed -n 's/^!IDD_Version[[:space:]]*\([0-9][0-9]*\.[0-9][0-9]*\.[0-9][0-9]*\).*/\1/p' "$dir/Energy+.idd" | head -n1)
    fi
    if [[ -z "$v" ]]; then
        v=$(basename "$dir" | sed -n 's/^EnergyPlus[Vv-]\{0,1\}\([0-9][0-9]*\)[.-]\([0-9][0-9]*\)[.-]\([0-9][0-9]*\).*/\1.\2.\3/p')
    fi
    echo "${v:-unknown}"
}

candidates=()
if [[ -n "${ENERGYPLUS_DIR:-}" ]]; then
    # idfkit accepts the directory or the executable itself, and resolves symlinks first.
    ep_env=$(readlink -f "$ENERGYPLUS_DIR" 2>/dev/null || echo "$ENERGYPLUS_DIR")
    if [[ -f "$ep_env" ]]; then candidates+=("$(dirname "$ep_env")"); else candidates+=("$ep_env"); fi
fi
if ep_bin=$(command -v energyplus 2>/dev/null); then
    ep_bin=$(readlink -f "$ep_bin" 2>/dev/null || echo "$ep_bin")
    candidates+=("$(dirname "$ep_bin")")
fi
candidates+=(/opt/eplus)

# Platform roots, newest version first. Glob order is lexical, so sort by version explicitly, field
# by field (old macOS sort has no -V). Like idfkit, skip directories whose name has no version.
roots=("$HOME/.local" "$HOME/EnergyPlus" /usr/local /opt "$HOME/Applications" /Applications)
for var in ProgramFiles "ProgramFiles(x86)" ProgramW6432 SYSTEMDRIVE; do
    val=$(printenv "$var" 2>/dev/null || true)
    [[ -n "$val" ]] && roots+=("$(cygpath -u "$val" 2>/dev/null || echo "$val")")
done
shopt -s nullglob
found=()
for root in "${roots[@]}"; do
    for d in "$root"/EnergyPlus*/; do
        d="${d%/}"
        v=$(ep_version_of "$d")
        [[ "$v" != unknown ]] && ep_is_install "$d" && found+=("$v|$d")
    done
done
shopt -u nullglob
if (( ${#found[@]} > 0 )); then
    while IFS= read -r line; do candidates+=("${line#*|}"); done \
        < <(printf '%s\n' "${found[@]}" | sort -t. -k1,1nr -k2,2nr -k3,3nr)
fi

for c in "${candidates[@]}"; do
    if ep_is_install "$c"; then
        ep_dir="$c"
        ep_version=$(ep_version_of "$c")
        break
    fi
done

if [[ -n "$ep_dir" ]]; then
    info+=("EnergyPlus: found at $ep_dir (version $ep_version)")
else
    issues+=("EnergyPlus not found. Simulation tools (run_simulation, migrate_model) need a local EnergyPlus installation: download it from https://energyplus.net/downloads, or set ENERGYPLUS_DIR to its directory in the environment Claude Code starts from. Model editing and validation work without it.")
fi

# Output results
if [[ ${#info[@]} -gt 0 ]]; then
    for msg in "${info[@]}"; do
        echo "[idfkit] $msg"
    done
fi

if [[ ${#issues[@]} -gt 0 ]]; then
    for msg in "${issues[@]}"; do
        echo "[idfkit] WARNING: $msg"
    done
fi

exit 0
