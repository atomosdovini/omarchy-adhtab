#!/bin/bash
# Everything that can be checked without a desktop, in parallel.
cd "$(dirname "$0")/.." || exit 1
out=$(mktemp -d); trap 'rm -rf "$out"' EXIT
shell=${OMARCHY_PATH:-/usr/share/omarchy}/shell
declare -A job
start() { local name=$1; shift; "$@" >"$out/$name" 2>&1 & job[$name]=$!; }

lint() {
  # Omarchy's own modules are untyped for qmllint, so property and type
  # lookups into them cannot be judged. Everything else must be clean.
  local lint; lint=$(command -v qmllint || echo /usr/lib/qt6/bin/qmllint)
  "$lint" -I "$shell" --import disable --unresolved-type disable --missing-property disable \
    --unqualified disable --unused-imports disable --max-warnings 0 BarWidget.qml bridge/*.qml ui/*.qml
}
syntax() { node --check browser/extension/sw.js && node --check browser/extension/options.js && bash -n tests/run.sh; }
names() { ! grep -rnE 'EveryTab|Every Tab|everytab|every-tab' --exclude-dir=.git --exclude=run.sh . ; }

start broker python3 tests/test_broker.py
start install python3 tests/test_install.py
start node node --test tests/*.test.mjs
start qmllint lint
start syntax syntax
start names names
command -v omarchy >/dev/null && start validate omarchy plugin validate .

bad=0
for name in "${!job[@]}"; do
  if wait "${job[$name]}"; then echo "ok    $name"; else echo "FAIL  $name"; sed 's/^/      /' "$out/$name" | tail -40; bad=1; fi
done
exit $bad
