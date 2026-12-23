#!/usr/bin/env bash
# Installs the livecut skill for Claude Code into ~/.claude/skills/livecut
set -euo pipefail
dest="$HOME/.claude/skills/livecut"
mkdir -p "$dest"
cp "$(dirname "$0")/../plugin/skills/livecut/SKILL.md" "$dest/SKILL.md"
echo "Skill installed at $dest — restart Claude Code and ask: \"make shorts from <video>\""
