#!/bin/bash
# Beheert Factorio-servers in Ubuntu. Aangeroepen door game/server.py.
#   server.sh start  <naam> <spelpoort> <rconpoort> <wachtwoord> <map met config>
#   server.sh status|stop|log|wachtwoord <naam>
# Elke server heeft een eigen map, zodat er meerdere naast elkaar kunnen.
set -eu
spel="$HOME/factorio-1.1"
actie="$1"; naam="$2"
[[ "$naam" =~ ^[a-z0-9-]+$ ]] || { echo "ongeldige naam: $naam" >&2; exit 2; }
map="$HOME/factorio-ai/$naam"

draait() {
  # Ook de programmanaam controleren: na een herstart kan het nummer van een
  # heel ander programma zijn.
  [ -f "$map/pid" ] && [ "$(ps -o comm= -p "$(cat "$map/pid")" 2>/dev/null)" = "factorio" ]
}

case "$actie" in
  start)
    draait && { echo "draait al" >&2; exit 3; }
    [ -x "$spel/bin/x64/factorio" ] || { echo "Factorio niet gevonden in $spel" >&2; exit 4; }
    mkdir -p "$map/saves"
    printf '[path]\nread-data=%s/data\nwrite-data=%s\n' "$spel" "$map" > "$map/config.ini"
    if [ ! -f "$map/saves/begin.zip" ]; then
      "$spel/bin/x64/factorio" --config "$map/config.ini" --create "$map/saves/begin.zip" \
        --map-gen-settings "$6/map-gen.json" --map-settings "$6/map-settings.json" > "$map/create.log" 2>&1 \
        || { tail -5 "$map/create.log" >&2; exit 5; }
    fi
    # Factorio bewaart bij het stoppen in het bestand waarmee het startte. Een
    # kopie dus, zodat elke start met een schone wereld begint.
    cp "$map/saves/begin.zip" "$map/saves/nu.zip"
    # Alleen leesbaar voor deze gebruiker, zodat een later commando kan aansluiten.
    (umask 077; echo "$5" > "$map/wachtwoord")
    cd "$map"
    setsid nohup "$spel/bin/x64/factorio" --config "$map/config.ini" --start-server "$map/saves/nu.zip" \
      --server-settings "$6/server-settings.json" --bind "127.0.0.1:$3" \
      --rcon-bind "127.0.0.1:$4" --rcon-password "$5" > "$map/server.log" 2>&1 < /dev/null &
    echo $! > "$map/pid"
    # Pas teruggeven als de server losgekoppeld draait: WSL breekt anders
    # alles af wat nog bij dit script hoort.
    for _ in $(seq 50); do draait && exit 0; sleep 0.1; done
    echo "server $naam start niet" >&2; tail -5 "$map/server.log" >&2; exit 7
    ;;
  status) draait && echo "draait" || echo "gestopt" ;;
  stop)
    draait || { echo "gestopt"; exit 0; }
    pid="$(cat "$map/pid")"; kill "$pid"
    for _ in $(seq 50); do draait || { echo "gestopt"; exit 0; }; sleep 0.2; done
    echo "server $naam (pid $pid) stopt niet" >&2; exit 6
    ;;
  wachtwoord) draait || { echo "server $naam draait niet" >&2; exit 8; }; cat "$map/wachtwoord" ;;
  log) tail -n 20 "$map/server.log" ;;
  *) echo "onbekende actie: $actie" >&2; exit 2 ;;
esac
