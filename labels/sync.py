#!/usr/bin/env python3
"""Make a GitHub repo's labels equal to the shared set plus the project's extras.

Usage: python3 -I ~/.agents/workflow/labels/sync.py [--repo owner/name] [--dry-run | --names]

Run from the project's root. The shared set is labels.json beside this script; the project's
extras are its `.github/labels.json`, in the same shape, when it has one. The sync creates what
the repo lacks, updates a colour or description that differs, and deletes every other label
except the ones Dependabot puts on its PRs. Deleting a label strips it from every issue that
carries it, so `--dry-run` prints the plan first and changes nothing. `--names` prints every
managed label name, one per line, and calls no `gh`: a project's label check reads it.
"""

import argparse
import json
import os
import re
import subprocess
import sys

SHARED = os.path.join(os.path.dirname(os.path.realpath(__file__)), "labels.json")
EXTRAS = os.path.join(".github", "labels.json")
NAME = re.compile(r"^[A-Za-z0-9][\w:-]*$")
COLOUR = re.compile(r"^[0-9a-fA-F]{6}$")


def read(path, problems):
    """The labels a file lists, flattened from its groups; each fault goes to problems."""
    try:
        with open(path, encoding="utf-8") as f:
            groups = json.load(f).get("groups")
    except (OSError, ValueError, AttributeError) as e:
        problems.append(f"{path}: not a label file: {e}")
        return []
    if not isinstance(groups, dict) or not all(isinstance(g, list) for g in groups.values()):
        problems.append(f"{path}: must hold a `groups` object of label arrays")
        return []
    labels = []
    for label in (entry for group in groups.values() for entry in group):
        name = label.get("name") if isinstance(label, dict) else None
        if not isinstance(name, str) or not NAME.match(name):
            problems.append(f"{path}: name must be letters, digits, `_`, `-` and `:`, got {name!r}")
            continue
        if not COLOUR.match(str(label.get("color", ""))):
            problems.append(f"{path}: {name}: colour must be six hex digits without #")
        description = label.get("description")
        if not isinstance(description, str) or not description.strip() or len(description) > 100:
            problems.append(f"{path}: {name}: description must be 1 to 100 characters")
        labels.append({"name": name, "color": str(label.get("color", "")).lower(),
                       "description": description})
    return labels


def desired():
    """The shared labels plus the project's extras, or exit 1 naming every fault."""
    problems = []
    labels = read(SHARED, problems)
    if os.path.exists(EXTRAS):
        shared = {label["name"].lower() for label in labels}
        for label in read(EXTRAS, problems):
            if label["name"].lower() in shared:
                problems.append(f"{EXTRAS}: {label['name']} is a shared label; list only extras")
            labels.append(label)
    seen = set()
    for label in labels:
        if label["name"].lower() in seen:
            problems.append(f"{label['name']}: listed more than once")
        seen.add(label["name"].lower())
    if problems:
        sys.exit("\n".join(problems))
    return labels


def dependabot(label):
    """Whether Dependabot made the label: it names them so, and recreates them on its next PR."""
    return label["name"] == "dependencies" or (label.get("description") or "").startswith(
        "Pull requests that update ")


def plan(want, live):
    """(verb, live name, label) steps; a label whose name differs only in case is renamed."""
    have = {label["name"].lower(): label for label in live}
    names = {label["name"].lower() for label in want}
    steps = [("delete", label["name"], label) for label in live
             if label["name"].lower() not in names and not dependabot(label)]
    for label in want:
        current = have.get(label["name"].lower())
        if current is None:
            steps.append(("create", label["name"], label))
        elif (current["name"], current["color"].lower(), current.get("description") or "") != (
                label["name"], label["color"], label["description"]):
            steps.append(("update", current["name"], label))
    return steps


def main(argv):
    parser = argparse.ArgumentParser(description="Sync a repo's labels to the shared set plus its extras.")
    parser.add_argument("--repo", help="owner/name; by default gh's repo for the current directory")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="print the plan, change nothing")
    mode.add_argument("--names", action="store_true", help="print every managed label name")
    args = parser.parse_args(argv)
    want = desired()
    if args.names:
        print("\n".join(label["name"] for label in want))
        return 0

    where = ["--repo", args.repo] if args.repo else []

    def gh(*command):
        return subprocess.run(["gh", *command, *where], check=True, capture_output=True,
                              text=True).stdout

    live = json.loads(gh("label", "list", "--limit", "1000", "--json", "name,color,description"))
    steps = plan(want, live)
    for verb, current, label in steps:
        rename = f" (renamed from {current})" if current != label["name"] else ""
        print(f"{'would ' if args.dry_run else ''}{verb} {label['name']}{rename}")
        if args.dry_run:
            continue
        if verb == "delete":
            gh("label", "delete", current, "--yes")
        elif verb == "create":
            gh("label", "create", label["name"], "--color", label["color"],
               "--description", label["description"])
        else:
            gh("label", "edit", current, "--name", label["name"], "--color", label["color"],
               "--description", label["description"])
    if not steps:
        print("The repo's labels already match.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except subprocess.CalledProcessError as e:
        sys.exit(f"gh {' '.join(e.cmd[1:])} failed:\n{e.stderr}")
