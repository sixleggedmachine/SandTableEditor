#!/usr/bin/env bash
# Sand table helper (FluidNC). Put the table's address in fluidnc/table_address.txt, which is
# not in git, or set SAND_TABLE. Run from Git Bash:
#
#   tools/table.sh status                 state, position, running file
#   tools/table.sh wait                   block until the table is Idle (prints the end state)
#   tools/table.sh list    [FOLDER]       files on the SD card, or in one folder of it  (Idle)
#   tools/table.sh compare                card against patterns/, folders included: stale, missing, extra (Idle)
#   tools/table.sh backup  [NAME...]      copy the card, folders included (or the named files) to sd_backup_DATE/
#   tools/table.sh upload  FILE...        paced upload + read-back check  (table must be Idle)
#   tools/table.sh dryrun  NAME...        check-mode dry run, no motion   (table must be Idle)
#   tools/table.sh run     NAME           start a job from the card and confirm it is running
#   tools/table.sh delete  NAME...        delete files from the card      (table must be Idle)
#   tools/table.sh move    FOLDER NAME... move files on the card into a folder, names kept (Idle)
#   tools/table.sh stop                   feed hold, then reset: stops a job, keeps position
#
# NAME is the file name on the card (Advent_1218.gcode, or week/Mon/Week_Mon_s3.gcode for a
# file in a folder). The card mirrors patterns/: patterns/week/Mon/x.gcode is uploaded to
# /week/Mon/x.gcode, and the folders are made when missing. Rules this script enforces:
# never touch the SD card while a job runs; one upload at a time with pauses and a
# read-back (back-to-back uploads have crashed the controller).
#
# Keep folders small (README, "Crashes", 30 Dec 2026): after every upload, delete and list
# the controller builds the listing of that whole folder in memory, and it has crashed doing
# so for the root with 100 to 130 files in it. A new series of files goes in its own folder.
# upload refuses to add a new file to a folder that already holds FOLDER_MAX entries.
FOLDER_MAX=${FOLDER_MAX:-60}
export MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*'
HERE="$(cd "$(dirname "$0")" && pwd)"
IP="${SAND_TABLE:-$(head -n 1 "$HERE/../table_address.txt" 2>/dev/null | tr -d '[:space:]')}"
[ -n "$IP" ] || { echo "STOP: put your table's address in fluidnc/table_address.txt, or set SAND_TABLE"; exit 2; }
H=http://$IP
# Path conversion is off (above), so native programs need a C:/ style path, not /c/.
command -v cygpath >/dev/null && HERE="$(cygpath -m "$HERE")"
PY=python

tstatus() { (exec 3<>/dev/tcp/$IP/23 && printf '?\n' >&3 && timeout 2 cat <&3) 2>/dev/null | grep -o '<[^>]*>' | tail -1; }
state()   { curl -s -m 8 "$H/command?plain=%24State"; }
# The folder on the card for a local file: its folder below patterns/, or the root.
cardpath() { local d; d=$(cd "$(dirname "$1")" && pwd); case "$d" in */patterns/*) echo "/${d##*/patterns/}/";; *) echo "/";; esac; }
# Make a folder on the card, and the ones above it, unless it is there already.
made=" "
ensure_dir() {
  local want="${1%/}" sofar="" part
  [ -z "$want" ] && return 0
  case "$made" in *" $want "*) return 0;; esac
  local IFS=/
  for part in ${want#/}; do
    if ! curl -s -m 20 "$H/upload?action=list&path=$sofar/$part/" | grep -q '"files"'; then
      sleep 2; curl -s -m 20 -o /dev/null "$H/upload?action=createdir&path=$sofar/&filename=$part"; echo "made folder $sofar/$part"
    fi
    sofar="$sofar/$part"; sleep 2
  done
  made="$made$want "
}
need_idle() { local s; s=$(state); case "$s" in *Idle*) ;; *) echo "STOP: table is not Idle ('$s')"; exit 2;; esac; }

cmd="$1"; shift
case "$cmd" in
  status)
    echo "$(date +%H:%M:%S) $(tstatus)";;
  wait)
    idle=0
    while true; do
      r=$(tstatus)
      case "$r" in *Idle*) idle=$((idle+1));; *Run*|*Hold*|"") idle=0;; *) echo "$(date +%H:%M) STOPPED $r"; exit 1;; esac
      [ $idle -ge 2 ] && break; sleep 60
    done
    echo "$(date +%H:%M) idle $r";;
  list)
    need_idle; p="/${1#/}"; [ "$p" = "/" ] || p="${p%/}/"; curl -s -m 20 "$H/upload?action=list&path=$p" | $PY -c "
import json,sys
d=json.load(sys.stdin)
for f in sorted(d.get('files',[]),key=lambda f:f['name']): print('%9s  %s'%('folder' if f.get('size')=='-1' else f.get('size',''),f['name']))
print('total',d.get('total'),'used',d.get('used'),'status',d.get('status'))";;
  compare)
    need_idle; $PY "$HERE/card.py" compare "$HERE/../patterns" "$H";;
  backup)
    need_idle; dir="$HERE/../sd_backup_$(date +%Y-%m-%d)"; mkdir -p "$dir"
    if [ $# -gt 0 ]; then names="$*"; else names=$($PY "$HERE/card.py" names "$H"); sleep 2; fi
    n=0; bad=0
    for b in $names; do
      need_idle; n=$((n+1)); mkdir -p "$(dirname "$dir/$b")"
      code=$(curl -s -m 300 -o "$dir/$b" -w '%{http_code}' "$H/SD/$b")
      [ "$code" = 200 ] && echo "$n OK   $b $(stat -c %s "$dir/$b")" || { echo "$n FAIL $b (HTTP $code)"; bad=$((bad+1)); rm -f "$dir/$b"; }
      sleep 2
    done
    echo "DONE $((n-bad)) of $n saved in $dir"; [ $bad -eq 0 ];;
  upload)
    tmp="$HERE/.readback.tmp"; n=0; ok=0; cur=""; seen=""
    for f in "$@"; do
      n=$((n+1)); d=$(cardpath "$f"); b="${d#/}$(basename "$f")"; s=$(stat -c %s "$f")
      need_idle
      if [ "$d" != "$cur" ]; then ensure_dir "$d"; seen=$(curl -s -m 20 "$H/upload?action=list&path=$d"); cur="$d"; sleep 2; fi
      if [ "$(printf '%s' "$seen" | grep -c '"name"')" -ge "$FOLDER_MAX" ] && ! printf '%s' "$seen" | grep -q "\"name\":\"$(basename "$f")\""; then
        echo "STOP: $d on the card already holds $FOLDER_MAX files or more. A folder that big has crashed the controller;"
        echo "      put $(basename "$f") in another folder (README, \"Crashes\", 30 Dec 2026)."; rm -f "$tmp"; exit 2
      fi
      seen=$(curl -s -m 300 -w '\n%{http_code}' -F "path=$d" -F "/${b}S=${s}" -F "myfile[]=@${f};filename=/${b}" "$H/upload")
      code="${seen##*$'\n'}"
      sleep 3
      curl -s -m 300 -o "$tmp" "$H/SD/$b"
      if cmp -s "$f" "$tmp"; then ok=$((ok+1)); echo "$n OK   $b $s ($code)"; else echo "$n FAIL $b $s ($code) read-back $(stat -c %s "$tmp")"; rm -f "$tmp"; exit 3; fi
      sleep 3
    done
    rm -f "$tmp"; echo "DONE $ok of $n verified";;
  dryrun)
    need_idle
    $PY "$HERE/tn.py" '$C@2' >/dev/null
    $PY "$HERE/dry.py" "$@"; rc=$?
    $PY "$HERE/tn.py" '$C@4' >/dev/null; sleep 1
    echo "after: $(tstatus)"; exit $rc;;
  run)
    need_idle
    curl -s -m 10 -o /dev/null -w 'start request: HTTP %{http_code}\n' "$H/command?commandText=%5BESP220%5D%2F$1"
    sleep 10; r=$(tstatus); echo "$(date +%H:%M:%S) $r"
    case "$r" in *Run*) ;; *) echo "NOT RUNNING"; exit 1;; esac;;
  delete)
    for b in "$@"; do
      need_idle
      d="/$(dirname "$b")/"; [ "$d" = "/./" ] && d="/"
      left=$(curl -s -m 20 "$H/upload?path=$d&action=delete&filename=$(basename "$b")")
      case "$left" in *"\"$(basename "$b")\""*) echo "STILL THERE: $b";; *'"status"'*) echo "gone: $b";; *) echo "NO ANSWER: $b";; esac
      sleep 3
    done;;
  move)
    [ $# -ge 2 ] || { echo "usage: tools/table.sh move FOLDER NAME..."; exit 2; }
    dest="/${1#/}"; dest="${dest%/}"; shift
    need_idle; ensure_dir "$dest/"
    for b in "$@"; do
      need_idle
      r=$($PY "$HERE/tn.py" "\$SD/Rename=/${b#/}>$dest/$(basename "$b")@2" | tr -d '\r' | grep -i "files changed\|error\|cannot\|fail" | tail -1)
      echo "$b: ${r:-no answer}"
      sleep 2
    done
    there=$(curl -s -m 20 "$H/upload?action=list&path=$dest/"); bad=0
    for b in "$@"; do case "$there" in *"\"$(basename "$b")\""*) ;; *) echo "NOT IN $dest: $b"; bad=1;; esac; done
    echo "$dest/ now holds $(printf '%s' "$there" | grep -c '"name"') files"; exit $bad;;
  stop)
    $PY - <<PYEOF
import socket,time
s=socket.create_connection(("$IP",23),timeout=5)
s.sendall(b"!"); time.sleep(3); s.sendall(b"\x18"); time.sleep(2); s.close()
PYEOF
    sleep 2; echo "$(date +%H:%M:%S) $(tstatus)";;
  *)
    sed -n '2,15p' "$0";;
esac
