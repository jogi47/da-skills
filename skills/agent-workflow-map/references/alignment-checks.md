# Alignment checks

The script finds the mechanical ones (marked "script"). The rest need reading. Each item names what to compare and
the usual fix.

1. **Branch names (script).** Auto-mode or allow entries free git writes only on branches with a prefix
   (`claude/`), while the written rules never say to use it. Fix: write the prefix into every place that says how to
   name or create a branch.
2. **Allowed but "ask every time" (script, partly).** An allow entry (`git push *`, `gh pr create *`) covers an
   action some rule says needs the person's word every time (a push to a shared branch). Fix: an ask entry for the
   shared forms, or record in the enforcement notes that it is judgment only, on purpose.
3. **Missing paths (script).** A rule or skill names a file that is not there. Confirm by hand: many are relative to
   another repository or skill. Fix: correct the path, or drop the reference.
4. **Missing hook scripts (script).** A hook points at a file that is gone; most hooks fail open, so the guard has
   stopped without anyone noticing. Fix: restore the file or remove the hook.
5. **Machine-local guards (script).** Hooks and settings in the home folder protect this machine only. Not a
   conflict; list them in the guards section so nobody assumes a teammate or CI has them.
6. **Two places state one fact differently.** The same fact (how scheduled jobs run, which branch deploys where,
   which remote takes pull requests) is written in a repo rule file and in a workspace doc, and they disagree. The
   file that wins for that folder is the one an agent will believe. Fix: correct the stale one, or replace it with a
   pointer.
7. **A doc against a later decision.** A memory note or a dated decision says X; a doc still says "ask about X" or
   the old answer. Fix: update the doc; the decision is the newer fact.
8. **Rules that load late.** Rules in a nested repo load only once a file there is read. Check the root file tells
   the agent to read them before the first edit.
9. **An ask the history says is always yes.** A rule makes the agent ask about something the person always approves.
   Fix: move it to "act, then report" if it can be undone.
10. **Commands the rules require that the permissions prompt for**, or forbid that the permissions allow. Compare
    the commands named in rule files with the allow, ask and deny lists.
11. **Rules for a tool that is switched off** (sandbox notes while the sandbox is disabled, a CI step that no
    longer runs). Fix: say it is off, or remove the note.
12. **Wording rules that a hook enforces differently** (a commit hook's banned list against the written list).

Report a finding only after reading both sides. Each conflict card says: where (file and line), what an agent
would do wrong, the fix, and the enforcement level the fix sits at.
