#!/bin/bash
# Manages Factorio servers in Ubuntu. Called by game/server.py.
#   server.sh start  <name> <game port> <rcon port> <password> <config dir> [core]
#   server.sh status|stop|log|password|hold <name>
# Every server has its own directory, so several can run side by side.
set -eu
factorio="$HOME/factorio-1.1"
action="$1"; name="$2"
[[ "$name" =~ ^[a-z0-9-]+$ ]] || { echo "invalid name: $name" >&2; exit 2; }
dir="$HOME/factorio-ai/$name"

running() {
  # An old pid may by now belong to another program or to another Factorio
  # server. Only a process started with our own config file is ours.
  [ -f "$dir/pid" ] || return 1
  local pid; pid="$(cat "$dir/pid")"
  [ "$(ps -o comm= -p "$pid" 2>/dev/null)" = "factorio" ] \
    && tr '\0' '\n' 2>/dev/null < "/proc/$pid/cmdline" | grep -Fxq -- "$dir/config.ini"
}

case "$action" in
  start)
    running && { echo "already running" >&2; exit 3; }
    [ -x "$factorio/bin/x64/factorio" ] || { echo "Factorio not found in $factorio" >&2; exit 4; }
    mkdir -p "$dir/saves"
    printf '[path]\nread-data=%s/data\nwrite-data=%s\n' "$factorio" "$dir" > "$dir/config.ini"
    if [ ! -f "$dir/saves/clean.zip" ]; then
      "$factorio/bin/x64/factorio" --config "$dir/config.ini" --create "$dir/saves/clean.zip" \
        --map-gen-settings "$6/map-gen.json" --map-settings "$6/map-settings.json" > "$dir/create.log" 2>&1 \
        || { tail -5 "$dir/create.log" >&2; exit 5; }
    fi
    # On shutdown Factorio saves into the file it was started from. So use a
    # copy, to make every start begin with a clean world.
    cp "$dir/saves/clean.zip" "$dir/saves/current.zip"
    # Readable by this user only, so a later command can connect.
    (umask 077; echo "$5" > "$dir/password")
    cd "$dir"
    setsid nohup ${7:+taskset -c "$7"} "$factorio/bin/x64/factorio" --config "$dir/config.ini" --start-server "$dir/saves/current.zip" \
      --server-settings "$6/server-settings.json" --bind "127.0.0.1:$3" \
      --rcon-bind "127.0.0.1:$4" --rcon-password "$5" > "$dir/server.log" 2>&1 < /dev/null &
    echo $! > "$dir/pid"
    # Return only once the server runs detached: otherwise WSL kills whatever
    # still belongs to this script.
    for _ in $(seq 50); do running && exit 0; sleep 0.1; done
    echo "server $name does not start" >&2; tail -5 "$dir/server.log" >&2; exit 7
    ;;
  status) running && echo "running" || echo "stopped" ;;
  stop)
    running || { rm -f "$dir/pid"; echo "stopped"; exit 0; }
    pid="$(cat "$dir/pid")"; kill "$pid"
    for _ in $(seq 50); do running || { rm -f "$dir/pid"; echo "stopped"; exit 0; }; sleep 0.2; done
    echo "server $name (pid $pid) does not stop" >&2; exit 6
    ;;
  hold)
    # Waits until this server is gone. exec: no shell stays behind that would
    # read on in this file after somebody changed it.
    running || exit 0
    cd / && exec tail --pid="$(cat "$dir/pid")" -f /dev/null
    ;;
  password) running || { echo "server $name is not running" >&2; exit 8; }; cat "$dir/password" ;;
  log) tail -n 20 "$dir/server.log" ;;
  *) echo "unknown action: $action" >&2; exit 2 ;;
esac
