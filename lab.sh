#!/bin/sh
set -eu
cd "$(dirname "$0")"
printf 'Host net ns: '
readlink /proc/self/ns/net
unshare --user --map-root-user --net sh -eu -c '
    printf "Lab net ns: "
    readlink /proc/self/ns/net
    printf "Lab network interfaces:\n"
    cat /proc/net/dev
    python --version
    uname -srm
    python -m unittest -v
'
