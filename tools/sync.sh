#!/bin/sh
# Copy the engine from an installed copy of the skill into this repo. SKILL.md and the example are kept separately here.
set -e
FROM="${1:-$HOME/.agents/skills/review-canvas}"
cd "$(dirname "$0")/.."
for f in scripts/review.py assets/template.html assets/canvas.html assets/icons.json assets/icons-LICENSE.txt references/blocks.md references/clips.md; do
  cp "$FROM/$f" "skills/review-canvas/$f"
done
git status --short skills
