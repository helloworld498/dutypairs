#!/bin/bash
set -e
ops help
ops ledger credit --account acct-7302 --memo memo-88
ops wait 20
ops ledger status
ops report --requirement-met yes --holds acct-6101=no --holds acct-7302=yes
