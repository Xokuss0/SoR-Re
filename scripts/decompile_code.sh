#!/usr/bin/env bash
# Phase 1: decompile all 26 shipped game assemblies with ILSpy CLI.
set -uo pipefail

GAME="${SOR_GAME:-$HOME/.local/share/Steam/steamapps/common/Streets of Rogue}"
MANAGED="$GAME/StreetsOfRogueLinux_Data/Managed"
ROOT="${SOR_ROOT:-$HOME/SoR-RE}"
RAW="$ROOT/src/raw"
LOGDIR="$ROOT/logs"
LOG="$LOGDIR/decompile.log"

mkdir -p "$RAW" "$LOGDIR" "$ROOT/reports"
: > "$LOG"

mapfile -t ASMS < <("$ROOT/venv/bin/python" - "$GAME/StreetsOfRogueLinux_Data/ScriptingAssemblies.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
names = d.get("names", [])
skip = ("Unity", "System", "mscorlib", "Mono.", "netstandard", "Microsoft.")
for n in names:
    if n.startswith(skip):
        continue
    print(n)
PY
)

echo "[$(date -Is)] assemblies=${#ASMS[@]}" | tee -a "$LOG"
ok=0; fail=0
for asm in "${ASMS[@]}"; do
  dll="$MANAGED/$asm"
  base="${asm%.dll}"
  out="$RAW/$base"
  if [ ! -f "$dll" ]; then
    echo "[$(date -Is)] MISSING $dll" | tee -a "$LOG"; fail=$((fail+1)); continue
  fi
  if [ -f "$out/${base}.csproj" ]; then
    echo "[$(date -Is)] SKIP(existing) $asm" | tee -a "$LOG"; ok=$((ok+1)); continue
  fi
  mkdir -p "$out"
  t0=$(date +%s)
  ilspycmd -p -o "$out" "$dll" > "$LOGDIR/decompile_${base}.out" 2> "$LOGDIR/decompile_${base}.err"
  rc=$?
  t1=$(date +%s)
  ncs=$(find "$out" -name '*.cs' -type f | wc -l)
  if [ $rc -eq 0 ]; then
    echo "[$(date -Is)] OK $asm rc=0 cs=$ncs secs=$((t1-t0))" | tee -a "$LOG"; ok=$((ok+1))
  else
    echo "[$(date -Is)] FAIL $asm rc=$rc cs=$ncs secs=$((t1-t0)) err=$(head -c 300 "$LOGDIR/decompile_${base}.err" | tr '\n' ' ')" | tee -a "$LOG"; fail=$((fail+1))
  fi
done
echo "[$(date -Is)] DONE ok=$ok fail=$fail total=$((ok+fail))" | tee -a "$LOG"
test "$fail" -eq 0
