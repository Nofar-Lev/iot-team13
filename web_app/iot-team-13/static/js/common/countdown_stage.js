// How urgent a countdown is, from the part of its time that is left. The dialog colours its
// countdown bar by it.

// Half of the time left: the bar turns amber. A quarter left: maroon, and pulsing.
const TIME_LEFT_THAT_IS_SOON = 0.5;
const TIME_LEFT_THAT_IS_NOW = 0.25;

/**
 * partOfTimeLeft: 1 at the start, 0 at the end.
 * Returns "calm", then "soon", then "now".
 */
export function countdownStage(partOfTimeLeft) {
  if (partOfTimeLeft <= TIME_LEFT_THAT_IS_NOW) return "now";
  if (partOfTimeLeft <= TIME_LEFT_THAT_IS_SOON) return "soon";
  return "calm";
}
