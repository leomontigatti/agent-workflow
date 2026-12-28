// What the weekly T3 Labs workflows here share. A skill's workflow.ts imports it by its real path:
// install.sh links that file into ~/.t3/workflows.
//
// Why `every("1 hour")` and not `daily`: `daily` skips a slot missed by more than 10 minutes, so a
// sleeping laptop loses the week. The `claim` step lets one tick a week through, the first at or
// after the slot, and `skip` keeps the other ticks out of run lists.

import { execFile } from "node:child_process";
import { homedir } from "node:os";

const { workflow, step, agent, skip, title, tags, every, store, Tick } = T3;

const HOME = homedir();

/** Local time: `day` from Monday 1 to Sunday 7. */
type Slot = { day: number; hour: number };

export const WEEKLY = { payload: Tick, triggers: [every("1 hour")], concurrency: 1 };

// Local-time ISO week and whether its slot has passed. The days are counted in UTC, so a
// daylight-saving change cannot put two Mondays in one week.
const weekOf = (now: number, slot: Slot) => {
  const at = new Date(now);
  const day = at.getDay() === 0 ? 7 : at.getDay();
  const thursday = Date.UTC(at.getFullYear(), at.getMonth(), at.getDate() + 4 - day);
  const year = new Date(thursday).getUTCFullYear();
  const week = Math.ceil(((thursday - Date.UTC(year, 0, 1)) / 86_400_000 + 1) / 7);
  return {
    week: `${year}-W${String(week).padStart(2, "0")}`,
    due: day > slot.day || (day === slot.day && at.getHours() >= slot.hour),
  };
};

/** The step that takes the week for one run of the workflow `name`; `mine` is false for the rest. */
export const weeklyClaim = (name: string, slot: Slot) => {
  // "<week> <run id>": a run replayed after a crash between the claim and its journal knows its own.
  const claimed = store.entry(`${name}/claimed-week`, Schema.String);
  return (run: { readonly id: string }) =>
    step(
      "claim",
      { returns: Schema.Struct({ week: Schema.String, mine: Schema.Boolean }) },
      Effect.gen(function* () {
        // The clock, not the tick's `scheduledAt`: a tick caught up on after a sleep carries the
        // hour it was due, which can lie in the week before.
        const { week, due } = weekOf(Date.now(), slot);
        if (!due) return { week, mine: false };
        return yield* store.transaction(
          Effect.gen(function* () {
            const current = yield* claimed.get;
            const own = `${week} ${run.id}`;
            if (Option.isSome(current) && current.value.startsWith(week)) {
              return { week, mine: current.value === own };
            }
            yield* claimed.set(own);
            return { week, mine: true };
          }),
        );
      }),
    );
};

const NOTHING_NEW = 10; // the gate's exit code; any other, a crash's included, runs the review

const hasNews = (script: string, args: ReadonlyArray<string>) =>
  Effect.promise(
    () =>
      new Promise<boolean>((resolve) => {
        execFile("python3", ["-I", script, ...args], { timeout: 60_000 }, (error) =>
          resolve(error?.code !== NOTHING_NEW),
        );
      }),
  );

const Review = Schema.Struct({
  reportPath: Schema.NullOr(Schema.String),
  prUrl: Schema.NullOr(Schema.String),
  needsYou: Schema.Array(Schema.String),
});

/** A weekly review of this repo: one agent runs `skill`, unless its gate script finds nothing new. */
export const weeklyReview = (review: {
  skill: string;
  title: string;
  slot: Slot;
  gate: { script: string; args: ReadonlyArray<string> };
}) => {
  const claimWeek = weeklyClaim(review.skill, review.slot);
  const gate = `${HOME}/.agents/workflow/skills/${review.skill}/scripts/${review.gate.script}`;
  workflow(
    review.skill,
    { version: 1, ...WEEKLY },
    Effect.fn(function* (_tick, run) {
      const claim = yield* claimWeek(run);
      if (!claim.mine) return yield* skip(`not due, or ${claim.week} already claimed`);
      const news = yield* step("gate", { returns: Schema.Boolean }, hasNews(gate, review.gate.args));
      if (!news) return yield* skip(`nothing new in ${claim.week}`);

      yield* title(`${review.title} ${claim.week}`);
      yield* tags(["weekly-review"]);

      // `agent`, not `agent.try`: a review that ends without its result pauses the run, which shows
      // under Needs you until someone resumes or cancels it. A paused run holds up no later week.
      const { value } = yield* agent("review", {
        project: `${HOME}/.t3/projects/agent-workflow`,
        workspace: { type: "worktree", baseRef: "origin/main", startFromOrigin: true },
        runtimeMode: "full-access",
        title: `${review.title} ${claim.week}`,
        timeout: "6 hours",
        quiet: "45 minutes",
        returns: Review,
        brief:
          `Run the weekly review by the ${review.skill} skill, every step, its bookkeeping PR ` +
          "included. This run is unattended: there is no user to ask, so make every call yourself " +
          "and leave each ask in the PR. While you wait on subagents, checks or review, end your " +
          "turn without submitting a result. Once the PR is merged or left for the owner, or no " +
          "PR is needed, submit { reportPath and prUrl (null when there is none), needsYou: one " +
          "line for each thing only the owner can do or decide } with t3_submit_output.",
      });
      return { week: claim.week, ...value };
    }),
  );
};
