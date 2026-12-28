#!/bin/bash
# Запуск из корня общего комплекта. Создаётся только временный кластер.
set -eu
pgbin=$(pg_config --bindir)
temp=$(mktemp -d)
"$pgbin/initdb" -D "$temp/cluster" --encoding=UTF8 --locale=C --auth-local=trust --auth-host=reject > "$temp/init.log"
"$pgbin/pg_ctl" -D "$temp/cluster" -l "$temp/server.log" -o "-c listen_addresses='' -c unix_socket_directories=$temp" -w start
trap '"$pgbin/pg_ctl" -D "$temp/cluster" -m fast -w stop; rm -rf -- "$temp"' EXIT
export LIZA_POSTGRES_DSN="host=$temp dbname=postgres"
./liza-cli run Betty/history_check.liza --postgres
./liza-cli run Betty/template/relations.liza --postgres
python3 -m tools.pg_check "$temp"
python3 -m tools.race_check --test-cluster "$temp" --pairs "${LIZA_RACE_PAIRS:-30}"
