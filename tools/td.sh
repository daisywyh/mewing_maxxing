#!/bin/sh
# Dev helper: send Python to the running TouchDesigner (see tools/devserver.py).
if [ -n "$1" ]; then curl -s --data-binary @"$1" localhost:9980; else curl -s --data-binary @- localhost:9980; fi
