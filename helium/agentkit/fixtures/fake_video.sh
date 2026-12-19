#!/bin/sh
while [ $# -gt 0 ]; do [ "$1" = "--out" ] && printf 'frames' > "$2"; shift; done
