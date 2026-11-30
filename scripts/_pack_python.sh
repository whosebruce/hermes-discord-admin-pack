# Sourced by the pack's shell scripts.
# pack_python [HERMES_REPO]: print a Python that can read YAML (ruamel.yaml or PyYAML).
# Hermes's own Python comes first: it always has ruamel.yaml, and a bare server often has
# no system Python at all. Older Hermes keeps it in the checkout (.venv or venv); current
# Hermes keeps it in installs/<id>/environments/<id>/venv beside the checkout.
pack_python() {
  local repo="${1:-}" candidate root
  local -a candidates=()
  if [[ -n "$repo" ]]; then
    candidates+=("$repo/.venv/bin/python" "$repo/venv/bin/python")
    for root in "$(dirname "$repo")" "${HERMES_HOME:-}" "$HOME/.hermes"; do
      [[ -n "$root" && -d "$root/installs" ]] || continue
      for candidate in "$root"/installs/*/environments/*/venv/bin/python; do
        candidates+=("$candidate")
      done
    done
  fi
  candidates+=("$(command -v python3 || true)" "$(command -v python || true)")
  for candidate in "${candidates[@]}"; do
    [[ -n "$candidate" && -x "$candidate" ]] || continue
    if "$candidate" -c 'import ruamel.yaml' 2>/dev/null || "$candidate" -c 'import yaml' 2>/dev/null; then
      printf '%s\n' "$candidate"
      return 0
    fi
  done
  echo "error=no_python_with_yaml" >&2
  echo "Need a Python with ruamel.yaml or PyYAML; Hermes's own environment has one." >&2
  return 1
}
