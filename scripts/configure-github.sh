#!/usr/bin/env bash

# Set up what this project's workflows need from GitHub and a new repository lacks.
#
# Only adds what is missing. A ruleset or policy that exists but falls short is reported
# and left alone, because it may hold rules this script knows nothing about.

set -euo pipefail

SCRIPT_NAME="$(basename "$0")"

REQUIRED_CHECK='Run CI (3.13)'
KILL_SWITCH='do not auto-merge'
RULESET='main-protect'

# name|events|workflows. A policy blocks every event it does not list, so list all the
# events that its workflows run on.
POLICIES='Allow pull_request_target for bot auto-merge|pull_request_target|.github/workflows/bot-automerge.yml
Allow pull_request_target for PR text workflows|pull_request_target,workflow_dispatch|.github/workflows/freeze-pr-links.yml,.github/workflows/pr-body-unwrap.yml'

usage() {
  cat << USAGE
Usage: $SCRIPT_NAME [OPTIONS]

Set up the GitHub repository for this project's workflows. Run it once the repository
exists on GitHub and holds the project. It needs gh, logged in as an admin of the
repository. It lists what is missing and asks before changing anything.

Options:
  --repo OWNER/REPO    Repository to set up (default: the one this directory pushes to).
  --dry-run            List what is missing and stop.
  --yes                Do not ask for confirmation.
  -h, --help           Show this help and exit.
USAGE
  exit "${1:-0}"
}

die() {
  echo "Error: $1" >&2
  exit 1
}

REPO=''
DRY_RUN=false
ASSUME_YES=false

while [ "$#" -gt 0 ]; do
  case "$1" in
    -h | --help) usage 0 ;;
    --repo)
      [ -n "${2:-}" ] || die "--repo needs OWNER/REPO."
      REPO="$2"
      shift
      ;;
    --dry-run) DRY_RUN=true ;;
    --yes) ASSUME_YES=true ;;
    *)
      echo "Error: unknown argument '$1'" >&2
      usage 1
      ;;
  esac
  shift
done

command -v gh > /dev/null || die "gh is not installed. See https://cli.github.com."

# GitHub's policies API needs this version; the other calls accept it.
api() { gh api -H 'X-GitHub-Api-Version: 2026-03-10' "$@"; }

# a,b -> "a","b"
json_list() {
  local separator='","'
  printf '"%s"' "${1//,/$separator}"
}

if [ -z "$REPO" ]; then
  REPO=$(gh repo view --json nameWithOwner --jq .nameWithOwner) ||
    die "no GitHub repository found here. Push the project first, or pass --repo."
fi

facts=$(api "repos/$REPO" --jq '[.permissions.admin // false, .visibility, .default_branch,
  .allow_auto_merge and .allow_squash_merge] | join(" ")') || die "could not read $REPO."
read -r admin visibility branch merging <<< "$facts"
[ "$admin" = true ] || die "you need to be an admin of $REPO."

TODO=()
MISSING_POLICIES=''
UNFINISHED=false

need() {
  TODO+=("$1")
  echo "  - $2"
}

by_hand() {
  UNFINISHED=true
  echo "  ! $1"
}

echo "Missing from $REPO:"

[ "$merging" = true ] || need merging "auto-merge and squash merging"

approvals=$(api "repos/$REPO/actions/permissions/workflow" --jq .can_approve_pull_request_reviews)
[ "$approvals" = true ] || need approvals "permission for GitHub Actions to approve pull requests (with it, anyone who can push a branch can have a workflow approve their own)"

labels=$(api --paginate "repos/$REPO/labels" --jq '.[].name')
grep -qixF -- "$KILL_SWITCH" <<< "$labels" || need label "the label '$KILL_SWITCH'"

if rules=$(api --paginate "repos/$REPO/rules/branches/$branch" --jq '.[]
  | if .type == "pull_request" then
      .parameters
      | select(.required_approving_review_count >= 1 and .dismiss_stale_reviews_on_push)
      | "approval"
    elif .type == "required_status_checks" then
      .parameters.required_status_checks[] | "check " + .context
    else empty end'); then
  if ! grep -qxF approval <<< "$rules" || ! grep -qxF "check $REQUIRED_CHECK" <<< "$rules"; then
    rulesets=$(api --paginate "repos/$REPO/rulesets" --jq '.[].name')
    if grep -qxF "$RULESET" <<< "$rulesets"; then
      by_hand "the ruleset '$RULESET' must require '$REQUIRED_CHECK' and an approval that a new push dismisses. Edit it at https://github.com/$REPO/settings/rules"
    else
      need ruleset "a ruleset on $branch that requires '$REQUIRED_CHECK' and an approval, and dismisses the approval on a new push (admins can bypass it)"
    fi
  fi
else
  by_hand "GitHub did not return the rules for $branch, so no ruleset will be added. Until one requires an approval, bot pull requests wait for a person."
fi

# GitHub blocks `pull_request_target` by default in public repositories only.
if [ "$visibility" = public ]; then
  existing=$(api --paginate "repos/$REPO/actions/policies" --jq '.policies[] | [.name, .id] | join("|")')
  while IFS='|' read -r name events files; do
    id=$(awk -F'|' -v name="$name" '$1 == name { print $2; exit }' <<< "$existing")
    if [ -z "$id" ]; then
      MISSING_POLICIES="$MISSING_POLICIES$name|$events|$files"$'\n'
      echo "  - the Actions policy '$name'"
      continue
    fi
    covers=$(api "repos/$REPO/actions/policies/$id" --jq "[.enforcement == \"active\",
      [$(json_list "$files")] - .conditions.workflow_path.include == [],
      [$(json_list "$events")] - [.rules[] | select(.type == \"restrict_action_events\")
        | .parameters.allowed_events[]] == []] | all")
    [ "$covers" = true ] ||
      by_hand "the Actions policy '$name' must be active, cover ${files//,/ and }, and allow ${events//,/ and }. Edit it at https://github.com/$REPO/settings/actions"
  done <<< "$POLICIES"
  [ -z "$MISSING_POLICIES" ] || TODO+=(policies)
fi

# On some plans GitHub accepts this and leaves auto-merge as it was.
apply_merging() {
  local on
  on=$(api -X PATCH "repos/$REPO" -F allow_auto_merge=true -F allow_squash_merge=true \
    --jq '.allow_auto_merge and .allow_squash_merge') && [ "$on" = true ]
}

apply_approvals() {
  api -X PUT "repos/$REPO/actions/permissions/workflow" -F can_approve_pull_request_reviews=true
}

apply_label() {
  api "repos/$REPO/labels" -f name="$KILL_SWITCH" -f color=B60205 \
    -f description='Keeps a pull request from being merged automatically'
}

# 5 is the repository admin role, and 15368 is the GitHub Actions app.
apply_ruleset() {
  api "repos/$REPO/rulesets" --input - << JSON
{
  "name": "$RULESET",
  "target": "branch",
  "enforcement": "active",
  "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
  "bypass_actors": [
    {"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"}
  ],
  "rules": [
    {
      "type": "pull_request",
      "parameters": {
        "required_approving_review_count": 1,
        "dismiss_stale_reviews_on_push": true,
        "require_code_owner_review": false,
        "require_last_push_approval": false,
        "required_review_thread_resolution": false
      }
    },
    {
      "type": "required_status_checks",
      "parameters": {
        "strict_required_status_checks_policy": true,
        "do_not_enforce_on_create": true,
        "required_status_checks": [{"context": "$REQUIRED_CHECK", "integration_id": 15368}]
      }
    }
  ]
}
JSON
}

apply_policies() {
  local name events files status=0
  while IFS='|' read -r name events files; do
    [ -n "$name" ] || continue
    api "repos/$REPO/actions/policies" --input - << JSON || status=1
{
  "name": "$name",
  "target": "actions",
  "enforcement": "active",
  "conditions": {"workflow_path": {"include": [$(json_list "$files")], "exclude": []}},
  "rules": [
    {
      "type": "restrict_action_events",
      "parameters": {"allowed_events": [$(json_list "$events")]}
    }
  ]
}
JSON
  done <<< "$MISSING_POLICIES"
  return "$status"
}

if [ "${#TODO[@]}" -eq 0 ]; then
  [ "$UNFINISHED" = false ] || die "the settings marked ! need a person."
  echo "  nothing"
elif [ "$DRY_RUN" = false ]; then
  if [ "$ASSUME_YES" = false ]; then
    [ -t 0 ] || die "nothing changed. Pass --yes to add these without a prompt."
    read -r -p "Add what is marked -? [y/N] " reply
    case "$reply" in
      y | Y | yes) ;;
      *) die "nothing changed." ;;
    esac
  fi
  for step in "${TODO[@]}"; do
    if "apply_$step" > /dev/null; then
      echo "Added: $step"
    else
      echo "Failed: $step" >&2
      UNFINISHED=true
    fi
  done
fi

variables=$(api --paginate "repos/$REPO/actions/variables" --jq '.variables[].name')
if ! grep -qxF APP_CLIENT_ID <<< "$variables"; then
  echo
  echo "Optional: without a GitHub App, a merge by the bot workflow starts no CI on $branch."
  echo "To set one up, see https://github.com/michen00/bot-automerge#with-a-github-app"
fi

[ "$UNFINISHED" = false ] || die "some settings still need a person. See above."
