---
name: done
description: Ship the finished work in this session - commit, push, open a PR, squash merge it, delete the branch, and archive the session.
argument-hint: "[sessions to tell]"
disable-model-invocation: true
---

Do these in order. If a step fails, stop and say why. Never merge past failing checks. Resolve merge conflicts yourself, as described in step 3.

1. **Commit and push.** Commit this session's changes, on a new branch if on `main`, then push the branch. Leave out files that are not part of the work and mention them.
2. **Open a PR** against `main` with `gh pr create`, or use the one already open for this branch.
3. **Squash merge.** If the PR conflicts with `main`, run `git merge origin/main` on the branch (no rebase, so no force push), resolve it so that both changes keep working, rerun the tests that cover the conflicting files, then commit and push. Mention what you resolved at the end. Only stop and ask if the conflict is a functional concern that is not easily resolved: the two changes want different behaviour, or you can not tell whether both still work.
   Then wait for checks with `gh pr checks --watch`, then run `gh pr merge --squash`. Confirm the PR says `MERGED` before going on.
4. **Delete the branch.** `main` is usually checked out in another worktree, so do not use `--delete-branch`. Instead:
   - `git fetch origin && git switch --detach origin/main`
   - `git branch -D <branch>`
   - `git push origin --delete <branch>` (fine if it is already gone)
5. **Tell other sessions (optional).** Message the sessions named in `$ARGUMENTS`, or any whose work overlaps this change. Give the PR link and what changed. Skip this if there are none.
6. **Archive this session.** Give the user the PR link first, because this ends the session. Skip it and say so if anything is uncommitted or still running.
