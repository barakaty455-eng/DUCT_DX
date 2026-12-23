
#!/usr/bin/env bash
set -Eeuo pipefail

REPO="$HOME/Documents/DUCT_DX"
cd "$REPO"

echo "=========================================="
echo " DUCT_DX - FULL GIT BACKUP AND GITHUB PUSH"
echo "=========================================="

# Verify repository
git rev-parse --is-inside-work-tree >/dev/null
REMOTE="$(git remote get-url origin)"
echo "Remote: $REMOTE"

# Preserve current branch
CURRENT_BRANCH="$(git branch --show-current)"
if [[ -z "$CURRENT_BRANCH" ]]; then
    echo "ERROR: Detached HEAD. Stop and inspect manually."
    exit 1
fi

# Backup directory outside repository
BACKUP="$HOME/DUCT_DX_git_backup_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$BACKUP"

echo
echo "[1/9] Saving current Git state..."
git status --short --branch > "$BACKUP/status.txt"
git branch -avv > "$BACKUP/branches.txt"
git stash list > "$BACKUP/stashes.txt"
git log --all --oneline --decorate -n 300 > "$BACKUP/history.txt"

# Preserve a complete local Git bundle, including refs and stashes
git bundle create "$BACKUP/repository.bundle" --all

echo
echo "[2/9] Checking ignored and untracked files..."
git status --short --ignored > "$BACKUP/status-including-ignored.txt"

echo
echo "[3/9] Saving all current tracked and untracked work..."
if [[ -n "$(git status --porcelain)" ]]; then
    git add -A
    git diff --cached --check
    git commit -m "chore: preserve all local project changes"
else
    echo "Working tree is clean."
fi

echo
echo "[4/9] Converting every stash into a backup branch..."
STASH_COUNT="$(git stash list | wc -l | tr -d ' ')"

for ((i=0; i<STASH_COUNT; i++)); do
    STASH_REF="stash@{$i}"
    STASH_HASH="$(git rev-parse "$STASH_REF")"
    SHORT_HASH="${STASH_HASH:0:10}"
    STASH_BRANCH="backup/stash-${i}-${SHORT_HASH}"

    if git show-ref --verify --quiet "refs/heads/$STASH_BRANCH"; then
        echo "Already saved: $STASH_BRANCH"
        continue
    fi

    echo "Preserving $STASH_REF -> $STASH_BRANCH"

    # Create a branch pointing to the stash commit.
    git branch "$STASH_BRANCH" "$STASH_HASH"
done

echo
echo "[5/9] Saving all local branches and tags..."
git show-ref > "$BACKUP/all-refs.txt"

echo
echo "[6/9] Fetching GitHub without overwriting local work..."
git fetch origin --prune

echo
echo "[7/9] Pushing every local branch..."
while IFS= read -r BRANCH; do
    [[ -z "$BRANCH" ]] && continue
    echo "Pushing branch: $BRANCH"
    git push origin "refs/heads/$BRANCH:refs/heads/$BRANCH"
done < <(git for-each-ref --format='%(refname:short)' refs/heads)

echo
echo "[8/9] Pushing tags..."
git push origin --tags

echo
echo "[9/9] Final verification..."
git fetch origin

echo
echo "Local branches:"
git branch

echo
echo "Remote branches:"
git branch -r

echo
echo "Remaining stashes:"
git stash list

echo
echo "Final working tree:"
git status --short --branch

echo
echo "Git backup bundle:"
echo "$BACKUP/repository.bundle"

echo
echo "=========================================="
echo " PUSH PROCESS COMPLETED"
echo "=========================================="
echo "Check GitHub before deleting or merging anything."
