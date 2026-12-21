#!/usr/bin/env python3
"""Make a GitHub repo's labels equal to the shared set plus the project's extras.

Usage: python3 -I ~/.agents/workflow/labels/sync.py [--repo owner/name] [--dry-run | --names]

The shared set is labels.json beside this script. The project's extras are its
`.github/labels.json`, in the same shape: read from the checkout the current directory is in,
or, with `--repo` (or `GH_REPO`), from that repo's default branch. The sync creates what the repo
lacks, updates a colour, description or name case that differs, and deletes every other label except the ones
Dependabot puts on its PRs. Deleting a label strips it from every issue that carries it, so
`--dry-run` prints the plan and changes nothing. `--names` prints every managed label name, one
per line, and changes nothing: a project's label check reads it.
"""

import argparse
import json
import os
import re
import subprocess
import sys

SHARED = os.path.join(os.path.dirname(os.path.realpath(__file__)), "labels.json")
EXTRAS = ".github/labels.json"
NAME = re.compile(r"^[A-Za-z0-9][\w:-]*$")
COLOUR = re.compile(r"^[0-9a-fA-F]{6}$")


def parse(text, path, problems):
    """The labels a label file lists, flattened from its groups; each fault goes to problems."""
    try:
        groups = json.loads(text).get("groups")
    except (ValueError, AttributeError) as e:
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
        if (not isinstance(description, str) or not description.strip() or len(description) > 100
                or not description.isprintable()):
            problems.append(f"{path}: {name}: description must be 1 to 100 printable characters")
        labels.append({"name": name, "color": str(label.get("color", "")).lower(),
                       "description": description})
    return labels


def extras_text(repo):
    """The project's extras file as text, or None when it has none."""
    if repo is not None:
        found = subprocess.run(["gh", "api", f"repos/{repo}/contents/{EXTRAS}",
                                "-H", "Accept: application/vnd.github.raw"],
                               capture_output=True, text=True)
        if found.returncode == 0:
            return found.stdout
        if "HTTP 404" in found.stderr:
            return None
        raise subprocess.CalledProcessError(found.returncode, found.args, stderr=found.stderr)
    root = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True,
                          text=True).stdout.rstrip("\n") or os.getcwd()
    path = os.path.join(root, EXTRAS)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return f.read()


def desired(repo):
    """The shared labels plus the project's extras, or exit 1 naming every fault."""
    problems = []
    with open(SHARED, encoding="utf-8") as f:
        labels = parse(f.read(), SHARED, problems)
    text = extras_text(repo)
    if text is not None:
        shared = {label["name"].lower() for label in labels}
        for label in parse(text, EXTRAS, problems):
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
    """Whether Dependabot made the label: it describes each so, and recreates it on its next PR."""
    return label["name"] in ("dependencies", "security") or (
        label.get("description") or "").startswith("Pull requests that update ")


def plan(want, live):
    """(verb, live name, label) steps, deletes last so a failed create deletes nothing; a label
    whose name differs only in case is renamed."""
    have = {label["name"].lower(): label for label in live}
    names = {label["name"].lower() for label in want}
    steps = []
    for label in want:
        current = have.get(label["name"].lower())
        if current is None:
            steps.append(("create", label["name"], label))
        elif (current["name"], current["color"].lower(), current.get("description") or "") != (
                label["name"], label["color"], label["description"]):
            steps.append(("update", current["name"], label))
    return steps + [("delete", label["name"], label) for label in live
                    if label["name"].lower() not in names and not dependabot(label)]


def apply(steps, gh, dry_run):
    for verb, current, label in steps:
        rename = f" (renamed from {current})" if current != label["name"] else ""
        print(f"{'would ' if dry_run else ''}{verb} {label['name']}{rename}", flush=True)
        if dry_run:
            continue
        if verb == "delete":
            gh("label", "delete", "--yes", "--", current)  # a live name may start with -
            continue
        command = ["label", "create", label["name"]] if verb == "create" else [
            "label", "edit", current, "--name", label["name"]]
        gh(*command, "--color", label["color"], "--description", label["description"])


def main(argv):
    parser = argparse.ArgumentParser(description="Sync a repo's labels to the shared set plus its extras.")
    parser.add_argument("--repo", help="owner/name; by default gh's repo for the current directory")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="print the plan, change nothing")
    mode.add_argument("--names", action="store_true", help="print every managed label name")
    args = parser.parse_args(argv)
    if args.repo is None:
        args.repo = os.environ.get("GH_REPO") or None  # gh obeys it; the extras must come from it too
    if args.repo is not None and not re.match(r"^[\w.-]+/[\w.-]+$", args.repo):
        parser.error(f"--repo must be owner/name, got {args.repo!r}")
    want = desired(args.repo)
    if args.names:
        print("\n".join(label["name"] for label in want))
        return 0

    where = [] if args.repo is None else ["--repo", args.repo]

    def gh(group, verb, *rest):
        return subprocess.run(["gh", group, verb, *where, *rest], check=True, capture_output=True,
                              text=True).stdout

    try:
        live = json.loads(gh("label", "list", "--limit", "1000", "--json", "name,color,description"))
    except subprocess.CalledProcessError as e:
        if "no labels found" not in e.stderr:
            raise
        live = []  # gh fails, rather than print [], on a repo with no labels
    steps = plan(want, live)
    apply(steps, gh, args.dry_run)
    if not steps:
        print("The repo's labels already match.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except subprocess.CalledProcessError as e:
        sys.exit(f"{' '.join(e.cmd)} failed:\n{e.stderr}")
    except FileNotFoundError as e:
        sys.exit(f"{e.filename}: not found")
