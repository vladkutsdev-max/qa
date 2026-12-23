#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
QA_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

SKILLS=""
AGENT="agents"
TEMPLATE=""
MCP_PRESET=""
TARGET="."
INSTALL_AGENTS_MD=false
USE_SYMLINK=false
FORCE=false
DRY_RUN=false
LIST_ONLY=false

usage() {
  cat <<'EOF'
Usage: install.sh [OPTIONS]

Install reusable QA skills, templates, AGENTS.md, and MCP presets into a target repo.

Options:
  --list                     List available skills, templates, and MCP presets
  --skills <csv|all>         Comma-separated skill names or 'all'
  --agent <name>             Target agent dir: agents (.agents/skills), claude (.claude/skills),
                             cursor (.cursor/skills), copilot (.github/skills), codex (.codex/skills)
                             Default: agents
  --template <name>          Copy starter template into target (e.g., playwright-ts, api-pytest,
                             k6-smoke, github-actions)
  --mcp <preset>             Install MCP preset into <target>/.mcp.json (web-qa, api-qa)
  --agents-md                Copy AGENTS.md into <target>/AGENTS.md
  --symlink                  Symlink skills instead of copying (keeps live sync with ~/qa)
  --force                    Overwrite existing destination files/folders
  --dry-run                  Print planned actions without writing files
  --target <dir>             Destination repository path (default: current directory)
  -h, --help                 Show this help message
EOF
}

log() {
  printf '%s\n' "$*"
}

list_available() {
  log "Skills:"
  for d in "${QA_ROOT}/skills"/*; do
    [[ -d "$d" ]] && log "  - $(basename "$d")"
  done
  log ""
  log "Templates:"
  for d in "${QA_ROOT}/templates"/*; do
    [[ -d "$d" ]] && log "  - $(basename "$d")"
  done
  log ""
  log "MCP Presets:"
  for f in "${QA_ROOT}/mcp/presets"/*.mcp.json; do
    [[ -f "$f" ]] && log "  - $(basename "$f" .mcp.json)"
  done
}

agent_skills_rel_dir() {
  case "$1" in
    agents)  printf '.agents/skills' ;;
    claude)  printf '.claude/skills' ;;
    cursor)  printf '.cursor/skills' ;;
    copilot) printf '.github/skills' ;;
    codex)   printf '.codex/skills' ;;
    *)
      printf 'Error: unsupported --agent "%s" (use agents, claude, cursor, copilot, or codex)\n' "$1" >&2
      exit 2
      ;;
  esac
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --list)
      LIST_ONLY=true
      shift
      ;;
    --skills)
      SKILLS="${2:-}"
      shift 2
      ;;
    --agent)
      AGENT="${2:-}"
      shift 2
      ;;
    --template)
      TEMPLATE="${2:-}"
      shift 2
      ;;
    --mcp)
      MCP_PRESET="${2:-}"
      shift 2
      ;;
    --agents-md)
      INSTALL_AGENTS_MD=true
      shift
      ;;
    --symlink)
      USE_SYMLINK=true
      shift
      ;;
    --copy)
      USE_SYMLINK=false
      shift
      ;;
    --force)
      FORCE=true
      shift
      ;;
    --dry-run)
      DRY_RUN=true
      shift
      ;;
    --target)
      TARGET="${2:-}"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      printf 'Unknown option: %s\n\n' "$1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [[ "$LIST_ONLY" == true ]]; then
  list_available
  exit 0
fi

if [[ -z "$SKILLS" && -z "$TEMPLATE" && -z "$MCP_PRESET" && "$INSTALL_AGENTS_MD" == false ]]; then
  usage
  exit 1
fi

if [[ "$DRY_RUN" == false ]]; then
  mkdir -p "$TARGET"
  TARGET_ABS="$(cd "$TARGET" && pwd)"
else
  TARGET_ABS="$TARGET"
fi

# 1. Install skills
if [[ -n "$SKILLS" ]]; then
  REL_SKILLS_DIR="$(agent_skills_rel_dir "$AGENT")"
  DEST_SKILLS_ROOT="${TARGET_ABS}/${REL_SKILLS_DIR}"

  if [[ "$DRY_RUN" == false ]]; then
    mkdir -p "$DEST_SKILLS_ROOT"
  fi

  SKILL_LIST=()
  if [[ "$SKILLS" == "all" ]]; then
    for d in "${QA_ROOT}/skills"/*; do
      [[ -d "$d" ]] && SKILL_LIST+=("$(basename "$d")")
    done
  else
    IFS=',' read -r -a SKILL_LIST <<< "$SKILLS"
  fi

  for skill in "${SKILL_LIST[@]}"; do
    skill="$(printf '%s' "$skill" | xargs)"
    [[ -z "$skill" ]] && continue
    SRC_SKILL="${QA_ROOT}/skills/${skill}"
    DEST_SKILL="${DEST_SKILLS_ROOT}/${skill}"

    if [[ ! -d "$SRC_SKILL" ]]; then
      printf 'Error: unknown skill "%s"\n' "$skill" >&2
      exit 2
    fi

    if [[ -e "$DEST_SKILL" || -L "$DEST_SKILL" ]]; then
      if [[ "$FORCE" == true ]]; then
        log "[overwrite] ${DEST_SKILL}"
        if [[ "$DRY_RUN" == false ]]; then
          rm -rf "$DEST_SKILL"
        fi
      else
        log "[skip] ${DEST_SKILL} already exists (pass --force to overwrite)"
        continue
      fi
    fi

    if [[ "$USE_SYMLINK" == true ]]; then
      log "[symlink] ${SRC_SKILL} -> ${DEST_SKILL}"
      if [[ "$DRY_RUN" == false ]]; then
        ln -s "$SRC_SKILL" "$DEST_SKILL"
      fi
    else
      log "[copy] ${SRC_SKILL} -> ${DEST_SKILL}"
      if [[ "$DRY_RUN" == false ]]; then
        cp -R "$SRC_SKILL" "$DEST_SKILL"
      fi
    fi
  done
fi

# 2. Install template
if [[ -n "$TEMPLATE" ]]; then
  SRC_TEMPLATE="${QA_ROOT}/templates/${TEMPLATE}"
  if [[ ! -d "$SRC_TEMPLATE" ]]; then
    printf 'Error: unknown template "%s"\n' "$TEMPLATE" >&2
    exit 2
  fi

  if [[ "$TEMPLATE" == "github-actions" ]]; then
    DEST_WF_DIR="${TARGET_ABS}/.github/workflows"
    log "[copy] github-actions workflows -> ${DEST_WF_DIR}"
    if [[ "$DRY_RUN" == false ]]; then
      mkdir -p "$DEST_WF_DIR"
      for wf in "${SRC_TEMPLATE}"/*.yml; do
        [[ -f "$wf" ]] || continue
        dest_wf="${DEST_WF_DIR}/$(basename "$wf")"
        if [[ -e "$dest_wf" && "$FORCE" == false ]]; then
          log "[skip] ${dest_wf} already exists (pass --force to overwrite)"
        else
          cp "$wf" "$dest_wf"
        fi
      done
    fi
  else
    log "[copy] template ${TEMPLATE} -> ${TARGET_ABS}"
    if [[ "$DRY_RUN" == false ]]; then
      while IFS= read -r -d '' src_file; do
        rel_path="${src_file#${SRC_TEMPLATE}/}"
        dest_file="${TARGET_ABS}/${rel_path}"
        mkdir -p "$(dirname "$dest_file")"
        if [[ -e "$dest_file" && "$FORCE" == false ]]; then
          log "[skip] ${dest_file} already exists"
        else
          cp "$src_file" "$dest_file"
        fi
      done < <(find "$SRC_TEMPLATE" -type f -print0)
    fi
  fi
fi

# 3. Install MCP preset
if [[ -n "$MCP_PRESET" ]]; then
  SRC_MCP="${QA_ROOT}/mcp/presets/${MCP_PRESET}.mcp.json"
  if [[ ! -f "$SRC_MCP" ]]; then
    printf 'Error: unknown MCP preset "%s"\n' "$MCP_PRESET" >&2
    exit 2
  fi
  DEST_MCP="${TARGET_ABS}/.mcp.json"
  if [[ -e "$DEST_MCP" && "$FORCE" == false ]]; then
    log "[skip] ${DEST_MCP} already exists (pass --force to overwrite)"
  else
    log "[install] ${SRC_MCP} -> ${DEST_MCP}"
    if [[ "$DRY_RUN" == false ]]; then
      python3 - "$SRC_MCP" "$DEST_MCP" "$QA_ROOT" <<'PY'
import pathlib, sys
src, dest, qa_root = sys.argv[1], sys.argv[2], sys.argv[3]
content = pathlib.Path(src).read_text(encoding="utf-8")
pathlib.Path(dest).write_text(content.replace("__QA_REPO_PATH__", qa_root), encoding="utf-8")
PY
    fi
  fi
fi

# 4. Install AGENTS.md
if [[ "$INSTALL_AGENTS_MD" == true ]]; then
  DEST_AGENTS="${TARGET_ABS}/AGENTS.md"
  if [[ -e "$DEST_AGENTS" && "$FORCE" == false ]]; then
    log "[skip] ${DEST_AGENTS} already exists (pass --force to overwrite)"
  else
    log "[copy] ${QA_ROOT}/AGENTS.md -> ${DEST_AGENTS}"
    if [[ "$DRY_RUN" == false ]]; then
      cp "${QA_ROOT}/AGENTS.md" "$DEST_AGENTS"
    fi
  fi
fi
