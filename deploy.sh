#!/bin/sh
# Deploy the committed code to the Hugging Face Space.
#
# Pushes a single snapshot of HEAD (no history) because the Space rejects
# binary files, and early commits contain .pyc files. docs/ is left out
# for the same reason: it holds the README's demo GIF.
set -e
tree=$(git ls-tree HEAD | grep -v "	docs$" | git mktree)
commit=$(git commit-tree "$tree" -m "Deploy $(git rev-parse --short HEAD)")
git push --force space "$commit:refs/heads/main"
