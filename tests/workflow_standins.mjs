// Stand-ins for the globals T3 hands a workflow file, for a test that runs one in Node.

// An effect is a thunk that `yield*` hands to `run`, which calls it and sends back its value.
export const effect = (thunk) => ({ *[Symbol.iterator]() { return yield thunk; } });
const run = async (gen) => {
  let next = gen.next();
  while (!next.done) next = gen.next(await next.value());
  return next.value;
};

export class Skipped extends Error {}
export const kept = new Map(); // what the workflow store holds
export const workflows = new Map(); // name → { options, body }

globalThis.Effect = {
  gen: (f) => effect(() => run(f())),
  fn: (f) => (...args) => run(f(...args)),
  promise: (f) => effect(f),
};
globalThis.Option = { isSome: (option) => option !== undefined };
globalThis.Schema = { Struct: () => ({}), NullOr: () => ({}), Array: () => ({}) };
globalThis.T3 = {
  workflow: (name, options, body) => { workflows.set(name, { options, body }); },
  step: (name, options, work) => work,
  skip: (why) => effect(() => { throw new Skipped(why); }),
  title: () => effect(() => {}),
  tags: () => effect(() => {}),
  every: (interval) => interval,
  store: {
    entry: (key) => ({
      get: effect(() => (kept.has(key) ? { value: kept.get(key) } : undefined)),
      set: (value) => effect(() => { kept.set(key, value); }),
    }),
    transaction: (work) => work,
  },
};

// Starts a workflow at a wall-clock time. The clock is what counts: a tick T3 catches up on
// carries the hour it was due. The same `id` again is T3 replaying a run whose steps a crash lost.
let runs = 0;
export const tick = (name, now, id = `run-${++runs}`) => {
  Date.now = () => Date.parse(now);
  return workflows.get(name).body({ scheduledAt: "2026-12-27T20:00:00Z" }, { id });
};
