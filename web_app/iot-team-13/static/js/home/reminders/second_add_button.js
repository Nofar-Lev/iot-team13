// When the card shows a second Add button, under its lists.
//
// The first one, in the card's header, is always there. After scrolling down a long list,
// nobody should have to scroll back up to add, so a long list gets a second button at its
// end. With a short list the two would sit almost side by side, which looks like a mistake.

// The most lines the card shows with the header's button alone.
export const MOST_LINES_WITH_ONE_BUTTON = 5;

/**
 * howManyToday:     today's items on the card.
 * howManyOtherDays: the reminders of the other days.
 * otherDaysAreUnfolded: whether those are showing; folded shut, they take no lines.
 */
export function needsSecondAddButton(howManyToday, howManyOtherDays, otherDaysAreUnfolded) {
  const linesShowing = howManyToday + (otherDaysAreUnfolded ? howManyOtherDays : 0);
  return linesShowing > MOST_LINES_WITH_ONE_BUTTON;
}
