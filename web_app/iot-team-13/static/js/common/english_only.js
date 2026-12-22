// Keeping a box to what the device can show.
//
// The device draws every text with a font that has English letters, digits and the signs of a
// keyboard, and nothing else: a Hebrew letter or an emoji comes out there as an empty square.
// So a box whose text goes to the device erases anything else as soon as it is in the box, and
// says why under it. Erasing, and not blocking keys, treats typing, pasting, dictation and a
// keyboard's suggestions alike.
//
// The rule is the server's (server/display_characters.py), which checks every text again:
// a test gives both the same texts and compares what they make of them.

export const ENGLISH_ONLY = "English letters, numbers and signs only.";

// Phones put these into English text by themselves. Each becomes the sign of the keyboard that
// it stands for, and is not counted as something that was erased.
const PLAIN_SIGNS = {
  "\u2018": "'", "\u2019": "'",     // curly single quotes, and the curly apostrophe
  "\u201c": '"', "\u201d": '"',     // curly double quotes
  "\u2013": "-", "\u2014": "-",     // the long dashes
  "\u2026": "...",                  // three dots as one character
  "\u00a0": " ",                    // a space that does not break
};
const SIGNS_OF_A_PHONE = /[\u2018\u2019\u201c\u201d\u2013\u2014\u2026\u00a0]/g;
const CANNOT_BE_SHOWN = /[^ -~]/g;   // everything but the characters from the space to "~"

/** text: as it was typed. Returns { text, wasErased }: what the device can show of it, and
 *  whether anything had to go. */
export function onlyWhatCanBeShown(text) {
  const withPlainSigns = text.replace(SIGNS_OF_A_PHONE, (sign) => PLAIN_SIGNS[sign]);
  const shown = withPlainSigns.replace(CANNOT_BE_SHOWN, "");
  return { text: shown, wasErased: shown.length !== withPlainSigns.length };
}

/**
 * Keep a text box to what the device can show, from now on.
 *
 * say(sentence): called with ENGLISH_ONLY when something was erased, and with null when the
 *                box changed and nothing had to go. The caller shows it under the box.
 *
 * Register this before the box's other "input" listeners: they then read the cleaned text.
 */
export function keepToEnglish(input, say) {
  let asItWasLeft = input.value;
  let lastSaid = null;

  function clean(event) {
    // A phone's keyboard holds the word that is being typed, to offer suggestions. Changing
    // the box in the middle of that doubles letters, so the word is looked at when it is done.
    if (event.isComposing) return;
    if (input.value === asItWasLeft) {
      // Nothing new: some browsers send one more "input" after the end of a word. What was
      // said still stands.
      say(lastSaid);
      return;
    }
    const typed = input.value;
    const { text, wasErased } = onlyWhatCanBeShown(typed);
    if (text !== typed) {
      // The cursor stays after the same letters as before.
      const cursor = onlyWhatCanBeShown(typed.slice(0, input.selectionStart ?? typed.length)).text.length;
      input.value = text;
      input.setSelectionRange(cursor, cursor);
    }
    asItWasLeft = text;
    lastSaid = wasErased ? ENGLISH_ONLY : null;
    say(lastSaid);
  }

  input.addEventListener("input", clean);
  input.addEventListener("compositionend", clean);
}
