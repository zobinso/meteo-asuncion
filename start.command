#!/bin/bash
cd "$(dirname "$0")"
python3 collect.py history
python3 collect.py storm
caffeinate -i python3 collect.py live
