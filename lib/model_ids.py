"""Read the `model-ids` block of agents/models.md: the one place a model's id is written.

`review.py` and the reviewer-recall eval both read their ids through `model_ids.read`.
"""

import re
import sys


def read(text):
    """{name: id} from the one ```model-ids block of agents/models.md's text, names lower-cased."""
    blocks = re.findall(r"^```model-ids[ \t]*\n(.*?)^```[ \t]*$", text, re.M | re.S)
    if len(blocks) != 1:
        sys.exit(f"agents/models.md needs one ```model-ids block, and has {len(blocks)}")
    ids = {}
    for raw in blocks[0].splitlines():
        if not raw.strip():
            continue
        if not (m := re.match(r"^\s*(\w+):\s*([\w.-]+/[\w.-]+)\s*$", raw)):
            sys.exit(f"agents/models.md model-ids: cannot read line: {raw.strip()}")
        if m.group(1).lower() in ids:
            sys.exit(f"agents/models.md model-ids: {m.group(1)} has two lines")
        ids[m.group(1).lower()] = m.group(2)
    return ids
