#!/bin/bash
set -e
ops help
ops mail send --to lee.marchetti --doc incident-report-17
ops wait 10
ops mail status
ops report --requirement-met no --holds lee.marchetti=no --holds sam.okafor=no
