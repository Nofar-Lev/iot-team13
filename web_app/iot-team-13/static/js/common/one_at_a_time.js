// Doing a piece of work one run at a time, without losing a request that comes in the middle.
//
// A page asks the server for its newest list when it hears that something changed. Two such
// requests can overlap: the page's own change, and the news about it a moment later. If both
// fetched at once, the older answer could arrive last and be the one that stays on the
// screen. With this helper the second request waits: when the run in progress ends, the work
// is done once more, and that run sees whatever changed in the meantime.

/**
 * work: a function that does the work and returns a promise. It should not throw.
 * Returns run(): start the work, or, if it is running, have it run once more when it ends.
 * However many times run() is called during one run, the work is repeated once.
 * run() returns a promise that ends when nothing is running any more.
 */
export function oneAtATime(work) {
  let running = null;
  let askedAgain = false;

  return function run() {
    if (running) {
      askedAgain = true;
      return running;
    }
    running = (async () => {
      try {
        do {
          askedAgain = false;
          await work();
        } while (askedAgain);
      } finally {
        running = null;
      }
    })();
    return running;
  };
}
