// The home page: the picture of the display, whether the device is connected, the Edit button,
// the reminders, and the box for typing a reminder (its microphone is not built yet).

import { fetchCatalog, fetchDemoData, fetchReminderCatalog } from "../common/server_api.js";
import { createDialog } from "../common/dialog.js";
import { openLiveChannel } from "../common/live_channel.js";
import { createRemindersFeed } from "../common/reminders_feed.js";
import { showToast } from "../common/toast.js";
import { icon } from "../common/icons.js";
import { setUpAssistantCard } from "./assistant/assistant_card.js";
import { setUpDeviceCard } from "./device_card.js";
import { setUpRemindersCard } from "./reminders/reminders_card.js";

async function startHomePage() {
  const [catalog, demoData, reminderCatalog] = await Promise.all([
    fetchCatalog(), fetchDemoData(), fetchReminderCatalog(),
  ]);

  // The page's reminders: the card shows all of them, and the picture of the display shows
  // today's items in its reminders widget.
  const reminders = createRemindersFeed();

  const deviceCard = setUpDeviceCard({
    catalog,
    demoData,
    reminders,
    preview: document.getElementById("display-preview"),
    screensBar: document.getElementById("display-screens"),
    status: document.getElementById("device-status"),
    savedText: document.getElementById("display-saved"),
  });
  document.getElementById("edit-button").prepend(icon("pencil"));

  // The page's dialog: the form of a reminder is shown in it.
  const dialog = createDialog({
    holder: document.body,
    elementsBehind: [document.querySelector(".home-header"), document.querySelector(".home")],
  });

  // The card fills itself in when the server answers; the page does not wait for it.
  setUpRemindersCard({
    catalog: reminderCatalog,
    dialog,
    feed: reminders,
    elements: {
      card: document.getElementById("reminders-card"),
      summary: document.getElementById("reminders-summary"),
      deviceLine: document.getElementById("reminders-device-line"),
      todaysList: document.getElementById("reminders-today"),
      fold: document.getElementById("other-days-fold"),
      otherDaysList: document.getElementById("reminders-other-days"),
      addButton: document.getElementById("add-reminder-button"),
      addButtonBelow: document.getElementById("add-reminder-button-below"),
    },
  });

  const assistantCard = setUpAssistantCard({
    elements: {
      input: document.getElementById("assistant-input"),
      problem: document.getElementById("assistant-problem"),
      sendButton: document.getElementById("assistant-send-button"),
      microphoneButton: document.getElementById("microphone-button"),
      conversation: document.getElementById("assistant-conversation"),
    },
  });

  // One live channel for the page. Its news goes to whoever it concerns: a saved layout and
  // the device's connection to the device card, a change of the reminders to the page's
  // reminders, the assistant's conversation to its box. So what is done on another page, or on a phone, shows here at once.
  openLiveChannel({
    role: "home",
    onNews(name, details) {
      deviceCard.onNews(name, details);
      reminders.onNews(name, details);
      assistantCard.onNews(name, details);
    },
    onConnectionChange: deviceCard.onConnectionChange,
  });

  document.body.dataset.ready = "true";
}

startHomePage().catch((problem) => {
  console.error(problem);
  showToast("The page could not start. Is the server running?", "problem");
});
