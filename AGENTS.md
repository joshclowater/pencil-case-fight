# Agent instructions

## Starting a session

Before the first task in a new session or worktree, get onto the latest `main`:

1. Run `git status -sb` and `git fetch origin`.
2. If the working tree is clean, run `git rebase origin/main`.
3. If there are uncommitted changes, do not rebase, stash or discard them. Say what is there and how far behind the branch is, then ask.
4. If the branch is already pushed or has an open PR, ask before rebasing, since it would need a force push.
5. If the rebase conflicts, run `git rebase --abort` and report the conflicting files.

Do this once, at the start. Do not rebase in the middle of a task unless asked.
