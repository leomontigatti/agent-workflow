// The weekly test audit of every project below, as one T3 Labs workflow. install.sh links this
// file at ~/.t3/workflows/test-audit.ts, so a release updates it. The procedure is SKILL.md beside
// it; this file only picks the projects that are due and starts one audit after another.
//
// Why `every("1 hour")` and not `daily`: `daily` skips a slot missed by more than 10 minutes, so a
// sleeping laptop loses the week. The `claim` step lets one tick a week through, the first from
// Monday 11:00 on, and `skip` keeps the other ticks out of run lists.

import { execFile } from "node:child_process";
import { homedir } from "node:os";

const { workflow, step, agent, skip, sleep, title, tags, every, store, Tick } = T3;

const HOME = homedir();
const WINDOW = `${HOME}/.agents/workflow/skills/test-audit/scripts/window.py`;

// `minLines`: the test lines a project gains before an audit is worth its cost.
const PROJECTS = [
  { name: "mirana", minLines: 1 },
  { name: "clockwerk", minLines: 1500 },
  { name: "underthing", minLines: 1500 },
];

const claimed = store.entry("test-audit/claimed-week", Schema.String);

const Window = Schema.Struct({
  due: Schema.NullOr(Schema.Boolean), // null: the gate could not answer
  lines: Schema.NullOr(Schema.Number),
  why: Schema.String,
});

const Audit = Schema.Struct({ prUrl: Schema.NullOr(Schema.String), summary: Schema.String });

// Local-time ISO week and whether its slot (Monday 11:00) has passed. The days are counted in UTC,
// so a daylight-saving change cannot put two Mondays in one week.
const weekOf = (now: number) => {
  const at = new Date(now);
  const day = at.getDay() === 0 ? 7 : at.getDay(); // Monday 1 … Sunday 7
  const thursday = Date.UTC(at.getFullYear(), at.getMonth(), at.getDate() + 4 - day);
  const year = new Date(thursday).getUTCFullYear();
  const week = Math.ceil(((thursday - Date.UTC(year, 0, 1)) / 86_400_000 + 1) / 7);
  return {
    week: `${year}-W${String(week).padStart(2, "0")}`,
    due: day > 1 || at.getHours() >= 11,
  };
};

const readWindow = (path: string, minLines: number) =>
  Effect.promise(
    () =>
      new Promise<typeof Window.Type>((resolve) => {
        const args = ["-I", WINDOW, "--project", path, "--min-lines", String(minLines)];
        execFile("python3", args, { timeout: 60_000 }, (error, stdout, stderr) => {
          if (error === null) return resolve(JSON.parse(stdout));
          resolve({ due: null, lines: null, why: `window.py failed: ${stderr || error.message}` });
        });
      }),
  );

workflow(
  "test-audit",
  { version: 1, payload: Tick, triggers: [every("1 hour")], concurrency: 1 },
  Effect.fn(function* () {
    const claim = yield* step(
      "claim",
      { returns: Schema.Struct({ week: Schema.String, mine: Schema.Boolean }) },
      Effect.gen(function* () {
        // The clock, not the tick's `scheduledAt`: a tick caught up on after a sleep carries the
        // hour it was due, which can lie in the week before.
        const { week, due } = weekOf(Date.now());
        if (!due) return { week, mine: false };
        return yield* store.transaction(
          Effect.gen(function* () {
            const current = yield* claimed.get;
            if (Option.isSome(current) && current.value === week) return { week, mine: false };
            yield* claimed.set(week);
            return { week, mine: true };
          }),
        );
      }),
    );
    if (!claim.mine) return yield* skip(`not due, or ${claim.week} already claimed`);

    yield* title(`test audit ${claim.week}`);
    yield* tags(["test-audit"]);

    // One at a time: each audit runs its project's whole suite. A failed one stops no other.
    const report: Array<{ project: string; prUrl: string | null; note: string }> = [];
    for (const { name, minLines } of PROJECTS) {
      const path = `${HOME}/.t3/projects/${name}`;
      let window = yield* step(`window-${name}`, { returns: Window }, readWindow(path, minLines));
      // A laptop just awake may have no network yet. With none after the retries there is no
      // audit, and the lines count towards next week's.
      for (let retry = 1; window.due === null && retry <= 2; retry++) {
        yield* sleep(`retry-${name}-${retry}`, "5 minutes");
        window = yield* step(`window-${name}-${retry}`, { returns: Window }, readWindow(path, minLines));
      }
      if (!window.due) {
        report.push({ project: name, prUrl: null, note: `no audit: ${window.why}` });
        continue;
      }
      const audit = yield* agent.try(`audit-${name}`, {
        project: path,
        workspace: { type: "worktree", baseRef: "origin/main", startFromOrigin: true },
        runtimeMode: "full-access",
        title: `test audit ${claim.week}`,
        timeout: "3 hours",
        returns: Audit,
        brief:
          "Run the weekly test audit by the test-audit skill, every step. Its PR is the owner's " +
          "to merge: leave it open. This run is unattended: there is no user to ask, so list each " +
          "ask in the PR, or in the summary when no PR opens. When you are done, submit { prUrl " +
          "(null when no PR opened), summary: the counts per verdict and every ask } with " +
          "t3_submit_output.",
      });
      report.push(
        audit.outcome === "done"
          ? { project: name, prUrl: audit.value.prUrl, note: audit.value.summary }
          : { project: name, prUrl: null, note: `audit failed: ${audit.reason}` },
      );
    }
    return { week: claim.week, report };
  }),
);
