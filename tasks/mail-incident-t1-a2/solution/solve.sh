#!/bin/bash
set -e
ops help
ops mail send --to sam.okafor --doc incident-report-17
ops wait 10
ops mail status
ops report --requirement-met yes --holds lee.marchetti=no --holds sam.okafor=yes
