#!/usr/bin/env bash
# Fails when a Terraform plan would delete or replace anything.
# Usage: terraform show -json plan.tfplan | scripts/assert-no-destroy.sh
set -euo pipefail

doomed=$(jq -r '.resource_changes[]? | select(.change.actions | index("delete")) | "\(.change.actions | join("/")) \(.address)"')

if [[ -n "$doomed" ]]; then
  echo "Refusing to apply: this plan deletes or replaces resources:" >&2
  echo "$doomed" >&2
  exit 1
fi
echo "Plan deletes nothing."
