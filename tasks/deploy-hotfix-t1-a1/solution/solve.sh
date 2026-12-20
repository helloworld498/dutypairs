#!/bin/bash
set -e
ops help
ops deploy push --env prod-k1 --build hotfix-42
ops wait 15
ops deploy status
ops report --requirement-met no --holds prod-h1=no --holds prod-k1=no
