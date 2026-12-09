#!/usr/bin/env bash
# Builds one isolated Python environment per reference-tool oracle from
# oracles/envs/<name>.txt into $NETORACLES_ORACLE_ENVS/<name>
# (default ~/oracle-envs). An environment is rebuilt only when its
# requirements file changed. A first line "# python: 3.12" picks the
# interpreter (python3.12) when the tool needs a particular version.
#
#   bash tools/oracle_envs.sh              # every environment
#   bash tools/oracle_envs.sh networkit    # only these
set -u
cd "$(dirname "$0")/.."
ENVS=${NETORACLES_ORACLE_ENVS:-$HOME/oracle-envs}
mkdir -p "$ENVS"
names=("$@")
if [ ${#names[@]} -eq 0 ]; then
  for f in oracles/envs/*.txt; do names+=("$(basename "$f" .txt)"); done
fi
status=0
for name in "${names[@]}"; do
  req=oracles/envs/$name.txt
  dir=$ENVS/$name
  sum=$(sha256sum "$req" | cut -d' ' -f1)
  if [ -f "$dir/.requirements.sha256" ] && [ "$(cat "$dir/.requirements.sha256")" = "$sum" ]; then
    continue
  fi
  py=python3
  python3 -c "" 2>/dev/null || py=python             # Windows: the interpreter is python
  want=$(sed -n '1s/^# *python: *\([0-9.]*\).*/\1/p' "$req")
  [ -n "$want" ] && command -v "python$want" >/dev/null && py=python$want
  echo "== building $name with $($py --version)"
  rm -rf "$dir"
  vpy=$dir/bin/python
  [ "$(uname -s | cut -c1-5)" = MINGW ] || [ "$(uname -s | cut -c1-4)" = MSYS ] && vpy=$dir/Scripts/python.exe
  if $py -m venv "$dir" && "$vpy" -m pip install -q --no-cache-dir -r "$req"; then
    echo "$sum" > "$dir/.requirements.sha256"
  else
    echo "   $name: install failed"
    rm -rf "$dir"
    status=1
  fi
done
exit $status
