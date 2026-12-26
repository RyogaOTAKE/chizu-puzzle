#!/bin/sh
# 全条件を3並列で回す(ラズパイの負荷を抑える)。長い条件から始めて、最後に1つだけ残るのを防ぐ。1つでも落ちたら終了コードが0以外になる
cd "$(dirname "$0")" || exit 1
printf '%s\n' hist hist-ask trip-ask hist-trip trip trip-detour trip-long trip-fly world normal full attack longtext timeup timeup0 loadfail copy | xargs -P3 -I{} sh -c '
  o=$(timeout 55 node e2e.js {} "$1" 2>&1); c=$?; printf "== %s exit=%s\n%s\n" {} $c "$o"; exit $c' sh "$1"
