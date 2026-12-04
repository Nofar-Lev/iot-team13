// Tests for doing a piece of work one run at a time (common/one_at_a_time.js).
// Run with:  node --test   (from the app's folder, web_app/iot-team-13)

import assert from "node:assert/strict";
import { test } from "node:test";

import { oneAtATime } from "../static/js/common/one_at_a_time.js";

/** Work that the test starts and ends by hand, and that keeps count. */
function workByHand() {
  const state = { started: 0, runningNow: 0, mostAtOnce: 0, finish: [] };
  const work = () => new Promise((resolve) => {
    state.started += 1;
    state.runningNow += 1;
    state.mostAtOnce = Math.max(state.mostAtOnce, state.runningNow);
    state.finish.push(() => {
      state.runningNow -= 1;
      resolve();
    });
  });
  return { state, work };
}

const aMoment = () => new Promise((resolve) => setImmediate(resolve));

test("the work runs when it is asked for", async () => {
  const { state, work } = workByHand();
  const run = oneAtATime(work);
  const done = run();
  assert.equal(state.started, 1);
  state.finish[0]();
  await done;
});

test("asked again while it runs, it runs once more when it ends, and never twice at once", async () => {
  const { state, work } = workByHand();
  const run = oneAtATime(work);
  run();
  run();
  assert.equal(state.started, 1);          // the second waits

  state.finish[0]();
  await aMoment();
  assert.equal(state.started, 2);          // and now it has its turn
  state.finish[1]();
  await aMoment();
  assert.equal(state.started, 2);
  assert.equal(state.mostAtOnce, 1);
});

test("asked many times during one run, it is repeated once, not many times", async () => {
  const { state, work } = workByHand();
  const run = oneAtATime(work);
  run();
  for (let times = 0; times < 5; times += 1) run();

  state.finish[0]();
  await aMoment();
  state.finish[1]();
  await aMoment();
  assert.equal(state.started, 2);
});

test("the promise ends only when nothing is running any more", async () => {
  const { state, work } = workByHand();
  const run = oneAtATime(work);
  let ended = false;
  run().then(() => { ended = true; });
  run();

  state.finish[0]();
  await aMoment();
  assert.equal(ended, false);              // the repeat is still running
  state.finish[1]();
  await aMoment();
  assert.equal(ended, true);
});

test("after everything has ended, the next request starts a new run", async () => {
  const { state, work } = workByHand();
  const run = oneAtATime(work);
  const first = run();
  state.finish[0]();
  await first;

  run();
  assert.equal(state.started, 2);
  state.finish[1]();
});

test("work that fails does not block the runs after it", async () => {
  let calls = 0;
  const run = oneAtATime(async () => {
    calls += 1;
    if (calls === 1) throw new Error("the first run fails");
  });
  await assert.rejects(run());
  await run();
  assert.equal(calls, 2);
});
