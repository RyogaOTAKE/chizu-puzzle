#!/bin/sh
# 全条件を2並列で回す(ラズパイの負荷を抑える)。1つでも落ちたら終了コードが0以外になる
cd "$(dirname "$0")" || exit 1
printf '%s\n' normal full attack longtext world timeup timeup0 loadfail copy | xargs -P2 -I{} sh -c '
  o=$(timeout 55 node e2e.js {} "$1" 2>&1); c=$?; printf "== %s exit=%s\n%s\n" {} $c "$o"; exit $c' sh "$1"
