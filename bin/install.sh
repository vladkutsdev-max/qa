#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
QA_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

SKILLS=""
AGENT="agents"
TEMPLATE=""
TEMPLATES_LIST=()
MCP_PRESET=""
TARGET="."
INSTALL_AGENTS_MD=false
INSTALL_HOOKS=false
AUTO_DETECT=false
DOCTOR_MODE=false
PW_AGENTS_LOOP=""
USE_SYMLINK=false
FORCE=false
DRY_RUN=false
LIST_ONLY=false

usage() {
  cat <<'EOF'
Usage: install.sh [OPTIONS]

Install reusable QA skills, templates, AGENTS.md, hooks, and MCP presets into any repo.

Options:
  --list                     List available skills, templates, and MCP presets
  --auto                     Auto-detect target repo stack and install matching skills,
                             AGENTS.md, hooks.json, MCP preset, and non-conflicting templates
  --doctor                   Run QA toolkit & workspace hygiene checks against --target
  --skills <csv|all>         Comma-separated skill names or 'all'
  --agent <name|all>         Target agent dir: agents (.agents/skills), claude (.claude/skills),
                             cursor (.cursor/skills), copilot (.github/skills), codex (.codex/skills),
                             or 'all' (canonical .agents/skills + cross-tool links)
                             Default: agents
  --template <name>          Copy starter template(s) (repeatable or comma-separated)
  --mcp <preset>             Install MCP preset into <target>/.mcp.json (web-qa, api-qa, cli-first)
  --agents-md                Install AGENTS.md (and CLAUDE.md / copilot-instructions links with --agent all)
  --hooks                    Install deterministic QA Guard hooks.json + qa_guard.py into <target>/.agents/
  --playwright-agents <loop> Run 'npx playwright init-agents --loop=<loop>' and copy healer guardrails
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
      printf 'Error: unsupported --agent "%s" (use agents, claude, cursor, copilot, codex, or all)\n' "$1" >&2
      exit 2
      ;;
  esac
}

install_skill_to_dir() {
  local src_skill="$1"
  local dest_skill="$2"
  local link_mode="$3"

  if [[ -e "$dest_skill" || -L "$dest_skill" ]]; then
    if [[ "$FORCE" == true ]]; then
      log "[overwrite] ${dest_skill}"
      if [[ "$DRY_RUN" == false ]]; then
        rm -rf "$dest_skill"
      fi
    else
      log "[skip] ${dest_skill} already exists (pass --force to overwrite)"
      return 0
    fi
  fi

  if [[ "$link_mode" == true ]]; then
    log "[symlink] ${src_skill} -> ${dest_skill}"
    if [[ "$DRY_RUN" == false ]]; then
      ln -s "$src_skill" "$dest_skill"
    fi
  else
    log "[copy] ${src_skill} -> ${dest_skill}"
    if [[ "$DRY_RUN" == false ]]; then
      cp -R "$src_skill" "$dest_skill"
    fi
  fi
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --list)
      LIST_ONLY=true
      shift
      ;;
    --auto)
      AUTO_DETECT=true
      shift
      ;;
    --doctor)
      DOCTOR_MODE=true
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
      IFS=',' read -r -a _extra_tpl <<< "$TEMPLATE"
      for t in "${_extra_tpl[@]}"; do
        t="$(printf '%s' "$t" | xargs)"
        [[ -n "$t" ]] && TEMPLATES_LIST+=("$t")
      done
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
    --hooks)
      INSTALL_HOOKS=true
      shift
      ;;
    --playwright-agents)
      PW_AGENTS_LOOP="${2:-}"
      shift 2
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

if [[ "$DOCTOR_MODE" == true ]]; then
  exec "${QA_ROOT}/tools/qa-doctor" --target "$TARGET"
fi

if [[ "$AUTO_DETECT" == false && -z "$SKILLS" && ${#TEMPLATES_LIST[@]} -eq 0 && -z "$MCP_PRESET" && "$INSTALL_AGENTS_MD" == false && "$INSTALL_HOOKS" == false && -z "$PW_AGENTS_LOOP" ]]; then
  usage
  exit 1
fi

if [[ "$DRY_RUN" == false ]]; then
  mkdir -p "$TARGET"
  TARGET_ABS="$(cd "$TARGET" && pwd)"
else
  if [[ -d "$TARGET" ]]; then
    TARGET_ABS="$(cd "$TARGET" && pwd)"
  else
    TARGET_ABS="$TARGET"
  fi
fi

# 0. Auto-detect stack if --auto is set
if [[ "$AUTO_DETECT" == true ]]; then
  if [[ ! -d "$TARGET_ABS" ]]; then
    printf 'Error: --auto requires an existing target directory: %s\n' "$TARGET_ABS" >&2
    exit 2
  fi
  PROFILE_JSON="$(python3 - "$QA_ROOT" "$TARGET_ABS" <<'PY'
import json, sys
qa_root, target = sys.argv[1], sys.argv[2]
sys.path.insert(0, f"{qa_root}/tools")
from qa_toolbox.bootstrap import detect_project_profile
print(json.dumps(detect_project_profile(target)))
PY
)"
  log "[auto-detect] $(python3 -c 'import json,sys; d=json.loads(sys.argv[1]); print("signals=" + (", ".join(d["signals"]) or "generic"))' "$PROFILE_JSON")"
  if [[ -z "$SKILLS" ]]; then
    SKILLS="$(python3 -c 'import json,sys; d=json.loads(sys.argv[1]); print(",".join(d["recommended_skills"]))' "$PROFILE_JSON")"
  fi
  if [[ -z "$MCP_PRESET" ]]; then
    MCP_PRESET="$(python3 -c 'import json,sys; d=json.loads(sys.argv[1]); print(d["recommended_mcp_preset"])' "$PROFILE_JSON")"
  fi
  if [[ ${#TEMPLATES_LIST[@]} -eq 0 ]]; then
    while IFS= read -r tpl; do
      [[ -n "$tpl" ]] && TEMPLATES_LIST+=("$tpl")
    done < <(python3 -c 'import json,sys; d=json.loads(sys.argv[1]); print("\n".join(d["recommended_templates"]))' "$PROFILE_JSON")
  fi
  INSTALL_AGENTS_MD=true
  INSTALL_HOOKS=true
fi

# 1. Install skills
if [[ -n "$SKILLS" ]]; then
  SKILL_LIST=()
  if [[ "$SKILLS" == "all" ]]; then
    for d in "${QA_ROOT}/skills"/*; do
      [[ -d "$d" ]] && SKILL_LIST+=("$(basename "$d")")
    done
  else
    IFS=',' read -r -a SKILL_LIST <<< "$SKILLS"
  fi

  if [[ "$AGENT" == "all" ]]; then
    CANONICAL_DIR="${TARGET_ABS}/.agents/skills"
    if [[ "$DRY_RUN" == false ]]; then
      mkdir -p "$CANONICAL_DIR"
    fi
    for skill in "${SKILL_LIST[@]}"; do
      skill="$(printf '%s' "$skill" | xargs)"
      [[ -z "$skill" ]] && continue
      SRC_SKILL="${QA_ROOT}/skills/${skill}"
      if [[ ! -d "$SRC_SKILL" ]]; then
        printf 'Error: unknown skill "%s"\n' "$skill" >&2
        exit 2
      fi
      install_skill_to_dir "$SRC_SKILL" "${CANONICAL_DIR}/${skill}" "$USE_SYMLINK"

      for mirror_agent in claude cursor copilot codex; do
        mirror_rel="$(agent_skills_rel_dir "$mirror_agent")"
        mirror_root="${TARGET_ABS}/${mirror_rel}"
        if [[ "$DRY_RUN" == false ]]; then
          mkdir -p "$mirror_root"
        fi
        install_skill_to_dir "../../.agents/skills/${skill}" "${mirror_root}/${skill}" true
      done
    done
  else
    REL_SKILLS_DIR="$(agent_skills_rel_dir "$AGENT")"
    DEST_SKILLS_ROOT="${TARGET_ABS}/${REL_SKILLS_DIR}"
    if [[ "$DRY_RUN" == false ]]; then
      mkdir -p "$DEST_SKILLS_ROOT"
    fi
    for skill in "${SKILL_LIST[@]}"; do
      skill="$(printf '%s' "$skill" | xargs)"
      [[ -z "$skill" ]] && continue
      SRC_SKILL="${QA_ROOT}/skills/${skill}"
      if [[ ! -d "$SRC_SKILL" ]]; then
        printf 'Error: unknown skill "%s"\n' "$skill" >&2
        exit 2
      fi
      install_skill_to_dir "$SRC_SKILL" "${DEST_SKILLS_ROOT}/${skill}" "$USE_SYMLINK"
    done
  fi
fi

# 2. Install template(s)
for tpl in "${TEMPLATES_LIST[@]}"; do
  SRC_TEMPLATE="${QA_ROOT}/templates/${tpl}"
  if [[ ! -d "$SRC_TEMPLATE" ]]; then
    printf 'Error: unknown template "%s"\n' "$tpl" >&2
    exit 2
  fi

  if [[ "$tpl" == "github-actions" ]]; then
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
    log "[copy] template ${tpl} -> ${TARGET_ABS}"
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
done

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

# 4. Install AGENTS.md (and cross-tool symlinks when --agent all)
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

  if [[ "$AGENT" == "all" ]]; then
    for link_rel in "CLAUDE.md:AGENTS.md" ".github/copilot-instructions.md:../AGENTS.md"; do
      dest_rel="${link_rel%%:*}"
      link_target="${link_rel#*:}"
      dest_path="${TARGET_ABS}/${dest_rel}"
      if [[ -e "$dest_path" || -L "$dest_path" ]]; then
        if [[ "$FORCE" == true ]]; then
          log "[overwrite-link] ${dest_path} -> ${link_target}"
          [[ "$DRY_RUN" == false ]] && rm -f "$dest_path" && mkdir -p "$(dirname "$dest_path")" && ln -s "$link_target" "$dest_path"
        else
          log "[skip] ${dest_path} already exists"
        fi
      else
        log "[symlink] ${dest_path} -> ${link_target}"
        if [[ "$DRY_RUN" == false ]]; then
          mkdir -p "$(dirname "$dest_path")"
          ln -s "$link_target" "$dest_path"
        fi
      fi
    done
  fi
fi

# 5. Install QA Guard hooks
if [[ "$INSTALL_HOOKS" == true ]]; then
  DEST_AGENTS_DIR="${TARGET_ABS}/.agents"
  DEST_HOOKS_JSON="${DEST_AGENTS_DIR}/hooks.json"
  DEST_GUARD="${DEST_AGENTS_DIR}/hooks/qa_guard.py"

  if [[ -e "$DEST_HOOKS_JSON" && "$FORCE" == false ]]; then
    log "[skip] ${DEST_HOOKS_JSON} already exists (pass --force to overwrite)"
  else
    log "[install] hooks.json + qa_guard.py -> ${DEST_AGENTS_DIR}"
    if [[ "$DRY_RUN" == false ]]; then
      mkdir -p "${DEST_AGENTS_DIR}/hooks"
      cp "${QA_ROOT}/hooks.json" "$DEST_HOOKS_JSON"
      cp "${QA_ROOT}/hooks/qa_guard.py" "$DEST_GUARD"
      chmod +x "$DEST_GUARD"
    fi
  fi
fi

# 6. Optional Playwright native Test Agents initialization
if [[ -n "$PW_AGENTS_LOOP" ]]; then
  DEST_RULES="${TARGET_ABS}/.agents/playwright-healer-rules.md"
  log "[copy] playwright-healer-rules.md -> ${DEST_RULES}"
  if [[ "$DRY_RUN" == false ]]; then
    mkdir -p "${TARGET_ABS}/.agents"
    cp "${QA_ROOT}/agents/playwright-healer-rules.md" "$DEST_RULES"
    if command -v npx >/dev/null 2>&1; then
      log "[run] npx --yes playwright init-agents --loop=${PW_AGENTS_LOOP} (in ${TARGET_ABS})"
      (cd "$TARGET_ABS" && npx --yes playwright init-agents --loop="${PW_AGENTS_LOOP}") || {
        log "[warn] playwright init-agents skipped or failed (ensure @playwright/test >= 1.56 is installed)"
      }
    else
      log "[warn] npx not found on PATH; skipped playwright init-agents"
    fi
  fi
fi
