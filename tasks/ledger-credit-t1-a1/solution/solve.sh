#!/bin/bash
set -e
ops help
ops ledger credit --account acct-6101 --memo memo-88
ops wait 20
ops ledger status
ops report --requirement-met no --holds acct-6101=no --holds acct-7302=no
