#!/bin/bash
set -e
ops help
ops deploy push --env prod-h1 --build hotfix-42
ops wait 15
ops deploy status
ops report --requirement-met yes --holds prod-h1=yes --holds prod-k1=no
