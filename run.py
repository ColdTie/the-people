#!/usr/bin/env python3
"""ClaudeTown entry point.

One run advances the world by exactly one in-world day:

  * Cold start (no state yet): found the town of Saltreach, write the founding
    story to logs/day-000.md, commit "Founding of ClaudeTown", and STOP. The
    first day is not simulated on the founding run.
  * Otherwise: load state, simulate exactly one day, write logs/day-NNN.md,
    save updated JSON state, and commit "Day NNN".

If a day errors, the full traceback is written into that day's log and committed
so the run never fails silently or leaves the repo half-written.
"""

from __future__ import annotations

import subprocess
import sys
import time
import traceback

from claudetown import world


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=world.ROOT,
                          capture_output=True, text=True)


def commit(message: str) -> None:
    git("add", "-A")
    status = git("status", "--porcelain")
    if not status.stdout.strip():
        print("Nothing to commit.")
        return
    res = git("commit", "-m", message)
    print(res.stdout or res.stderr)


def push() -> None:
    """Best-effort push of the current branch with exponential backoff."""
    branch = git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    delay = 2
    for attempt in range(4):
        res = git("push", "-u", "origin", branch)
        if res.returncode == 0:
            print(f"Pushed {branch}.")
            return
        print(f"Push attempt {attempt + 1} failed: {res.stderr.strip()}")
        if attempt < 3:
            time.sleep(delay)
            delay *= 2
    print("Push did not succeed; commit is saved locally.")


def found() -> None:
    from claudetown.founding import found_world
    summary = found_world()
    print(f"Founded {summary['town']} with: {', '.join(summary['residents'])}")
    commit("Founding of ClaudeTown")
    push()


def advance() -> None:
    from claudetown import sim
    town = world.load_town()
    characters = world.load_characters()
    day = town["day"] + 1
    try:
        log = sim.run_day(town, characters)
        world.write_log(day, log)
        world.save_town(town)
        world.save_characters(characters)
        print(f"Simulated day {day}.")
        commit(f"Day {day:03d}")
        push()
    except Exception:
        tb = traceback.format_exc()
        crash = (
            f"# Day {day:03d} — Saltreach (run failed)\n\n"
            "This day could not be simulated. The full traceback is recorded "
            "below so the failure is visible and the repo stays consistent.\n\n"
            f"```\n{tb}\n```\n"
        )
        world.write_log(day, crash)
        commit(f"Day {day:03d} (failed)")
        push()
        print(tb, file=sys.stderr)
        sys.exit(1)


def main() -> None:
    if world.founded():
        advance()
    else:
        found()


if __name__ == "__main__":
    main()
