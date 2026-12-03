#!/bin/bash
D="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export LD_LIBRARY_PATH="$D/root/usr/lib/x86_64-linux-gnu:$D/root/usr/lib:$LD_LIBRARY_PATH"
export LUA_PATH="$D/root/usr/share/sysbench/?.lua;;"
exec "$D/root/usr/bin/sysbench" "$@"
