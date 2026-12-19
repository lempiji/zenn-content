#!/bin/sh
log=$(mktemp) || exit 1
trap 'rm -f "$log"' 0

dmd -c -o- main.d > "$log" 2>&1
status=$?
[ "$status" -eq 1 ] || exit 1
grep -F 'Error: static assert' "$log" |
    grep -Fq 'block size must be a multiple of 4096'
