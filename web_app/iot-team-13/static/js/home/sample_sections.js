// The SAMPLE part of the home page: the box for typing or saying a reminder.
//
// Nothing here works yet. The section shows what the finished app will have. It is marked
// "Sample" on the page, and pressing one of its buttons says so too.

import { icon } from "../common/icons.js";
import { showToast } from "../common/toast.js";

function sayItIsASample() {
  showToast("This part is a sample. It is not built yet.");
}

export function setUpSampleSections() {
  const microphoneButton = document.getElementById("microphone-button");
  microphoneButton.append(icon("microphone"));
  microphoneButton.addEventListener("click", sayItIsASample);

  document.getElementById("assistant-send-button").addEventListener("click", sayItIsASample);
  document.getElementById("assistant-input").addEventListener("keydown", (event) => {
    if (event.key === "Enter") sayItIsASample();
  });
}
