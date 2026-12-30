// The device page: plays the part of the real device.
//
// It draws the saved layout, listens on the live channel, and redraws by itself when a new
// layout is saved or the reminders change. If the server becomes unreachable it keeps showing
// what it has, the clock keeps running, and the connection icon changes. When the server is
// back it catches up.
//
// After the layout's screens comes one more page, the Voice page (voice_page.js). It opens by
// itself when a conversation with the assistant starts, and afterwards the device goes to the
// page that shows what changed (where_to_go.js).

import { followConversation, sendPressedButton } from "../common/assistant_requests.js";
import { isOver } from "../common/assistant_words.js";
import { el } from "../common/dom.js";
import { createLayoutFollower } from "../common/layout_follower.js";
import { openLiveChannel } from "../common/live_channel.js";
import { createRemindersFeed } from "../common/reminders_feed.js";
import { fetchCatalog, fetchDemoData } from "../common/server_api.js";
import { createWidgetValuesFeed } from "../common/widget_values_feed.js";
import { createDisplayView, preloadBackgrounds } from "../display/display_view.js";
import { keepDisplayFitted } from "../display/scale_to_fit.js";
import { createConnectionIcon } from "./connection_icon.js";
import { createReportingWhatWasMissed } from "./reports_what_was_missed.js";
import { createSayingWhatItHas } from "./says_what_it_has.js";
import { setUpFullScreenButton } from "./full_screen.js";
import { createScreenDots } from "./screen_dots.js";
import { watchForScreenSwitching } from "./screen_switching.js";
import { createVoicePage } from "./voice_page.js";
import { LIST_STAYS_MS, READING_MS, howLongItStays, opensTheVoicePage, whereItShows } from "./where_to_go.js";

// Page pixels kept free around the display: the case's edge, plus a little air.
const ROOM_AROUND_DISPLAY = 22;

// The temporary page, for a layout that has no reminders widget. It is never saved.
const REMINDERS_ALONE = [{ type: "reminders", size: "4x2", col: 1, row: 1, settings: {} }];
const HOW_TO_KEEP_IT = "Add the reminders widget in Edit display to keep it here.";

async function startDevicePage() {
  const stage = document.getElementById("device-stage");
  const deviceBody = document.getElementById("device-body");

  const [catalog, demoData] = await Promise.all([fetchCatalog(), fetchDemoData()]);
  preloadBackgrounds(catalog);

  // Today's reminders, for the reminders widget. The widget follows them as they change.
  const reminders = createRemindersFeed();
  // The weather and the exchange rates of the layout's widgets.
  const widgetValues = createWidgetValuesFeed();
  const display = createDisplayView({ catalog, demoData, todaysItems: reminders.todaysItems, widgetValues });
  widgetValues.subscribe(() => display.updateNow());
  // When it has taken a list in, the device tells the server so (says_what_it_has.js).
  const sayWhatItHas = createSayingWhatItHas();
  // And it reports what became of a reminder whose time has passed: on this stand-in,
  // always "missed", since it has no Done to press (reports_what_was_missed.js).
  const reportWhatWasMissed = createReportingWhatWasMissed();
  reminders.subscribe((answer) => {
    display.updateNow();
    lightUpWhatChanged();
    document.body.dataset.remindersRevision = String(answer.revision);
    sayWhatItHas(answer);
    reportWhatWasMissed(answer);
  });
  const connectionIcon = createConnectionIcon();
  const screenDots = createScreenDots();
  const voicePage = createVoicePage({
    async onAnswer(name, revision) {
      const { problem } = await assistant.send(() => sendPressedButton(name, revision));
      if (problem) voicePage.showProblem(problem);
    },
    onDone: leaveTheVoicePage,
  });
  const temporaryNote = el("p", "temporary-note", HOW_TO_KEEP_IT);
  display.overlay.append(voicePage.element, temporaryNote, connectionIcon.element, screenDots.element);
  deviceBody.append(display.frame);
  keepDisplayFitted(display.frame, stage, { margin: ROOM_AROUND_DISPLAY });

  // What the device is showing.
  let layout = null;
  let revision = null;
  let screenIndex = 0;         // the layout's screen that is on, or that the device goes back to
  let onVoicePage = false;
  let onTemporaryPage = false;
  let openedByItself = false;  // the Voice page, and not with a swipe: then the device goes back
  let changedReminderId = null;
  let voiceTimer = null;       // until the Voice page is left
  let listTimer = null;        // until the light goes out, and the temporary page closes

  function drawCurrentScreen() {
    if (!layout) return;
    const { screens } = layout;
    screenIndex = Math.min(screenIndex, screens.length - 1);
    const screen = screens[screenIndex];
    display.showScreen(onTemporaryPage ? { background: screen.background, widgets: REMINDERS_ALONE } : screen);
    lightUpWhatChanged();
    voicePage.element.hidden = !onVoicePage;
    temporaryNote.hidden = !onTemporaryPage;

    let dot = screenIndex;
    if (onTemporaryPage) dot = -1;   // it is none of the pages
    if (onVoicePage) dot = screens.length;
    screenDots.show(screens.length + 1, dot);
    document.body.dataset.revision = String(revision);
    document.body.dataset.screen = onVoicePage ? "voice" : onTemporaryPage ? "temporary" : String(screenIndex);
  }

  function switchScreen(step) {
    if (!layout) return;
    const target = (onVoicePage ? layout.screens.length : screenIndex) + step;
    if (target < 0 || target > layout.screens.length) return;
    const isLeavingAResult = onVoicePage && isOver(assistant.latest() ?? {});
    if (isLeavingAResult) voicePage.show(null);   // it was read
    const wasTemporary = onTemporaryPage;
    stopWaiting();
    openedByItself = false;
    onVoicePage = !wasTemporary && target === layout.screens.length;
    // A swipe on the temporary page only closes it: it has no neighbours.
    if (!onVoicePage && !wasTemporary) screenIndex = target;
    drawCurrentScreen();   // at once, with no sliding, as on the real device
  }

  // ---- The Voice page ---------------------------------------------------------------------------

  const assistant = followConversation({
    onChange(conversation, justOpened) {
      const over = isOver(conversation);
      if (justOpened && onVoicePage && (over || conversation.stage === "idle")
          && isOver({ stage: voicePage.element.dataset.stage })) return;   // a result is being read

      if (opensTheVoicePage(conversation, justOpened)) {
        if (!onVoicePage) openedByItself = true;
        stopWaiting();
        onVoicePage = true;
      }
      if (!onVoicePage || conversation.stage === "idle" || (over && justOpened)) {
        // Nothing to show. If the page opened by itself for something that is gone, leave it.
        voicePage.show(null);
        if (onVoicePage) leaveTheVoicePage();
        return;
      }
      drawCurrentScreen();
      const stays = over ? howLongItStays(conversation) : null;
      // "Done" wherever there is something to read. After a glance the page leaves by itself.
      voicePage.show(conversation, { hasDone: over && (stays === null || stays === READING_MS) });
      clearTimeout(voiceTimer);
      if (over && stays !== null) voiceTimer = setTimeout(() => showWhatChanged(conversation), stays);
    },
    onSeconds: voicePage.showSeconds,
  });

  function showWhatChanged(conversation) {
    const place = whereItShows(conversation, layout?.screens ?? [], reminders.todaysItems());
    if (!layout || place === null) {
      if (!conversation.changed?.is_today) {
        leaveTheVoicePage();
        return;
      }
      // It is for today, and the widget has no row for it: the result stays a while longer.
      voicePage.show(conversation, { hasDone: true });
      voiceTimer = setTimeout(leaveTheVoicePage, READING_MS);
      return;
    }
    const goesBackToTheVoicePage = !openedByItself;
    stopWaiting();
    onVoicePage = false;
    voicePage.show(null);
    changedReminderId = conversation.changed.reminder_id;
    if (place.screen === null) onTemporaryPage = true;
    else screenIndex = place.screen;
    drawCurrentScreen();
    listTimer = setTimeout(() => {
      const wasTemporary = onTemporaryPage;
      stopWaiting();
      if (wasTemporary) {
        onVoicePage = goesBackToTheVoicePage;
        drawCurrentScreen();
      } else lightUpWhatChanged();
    }, LIST_STAYS_MS);
  }

  /** Back to the page the device was on. Someone who came to the Voice page with a swipe stays. */
  function leaveTheVoicePage() {
    stopWaiting();
    voicePage.show(null);
    onVoicePage = onVoicePage && !openedByItself;
    openedByItself = false;
    drawCurrentScreen();
  }

  /** Whatever the timers were waiting to do is not wanted any more. */
  function stopWaiting() {
    clearTimeout(voiceTimer);
    clearTimeout(listTimer);
    onTemporaryPage = false;
    changedReminderId = null;
  }

  function lightUpWhatChanged() {
    for (const row of display.frame.querySelectorAll(".reminders__row")) {
      row.classList.toggle("reminders__row--changed", changedReminderId !== null && row.dataset.reminderId === changedReminderId);
    }
  }

  const catchUpWith = createLayoutFollower({
    onLayout(saved) {
      layout = saved.layout;
      revision = saved.revision;
      widgetValues.follow(layout);
      drawCurrentScreen();
    },
  });

  openLiveChannel({
    role: "device",
    onNews(name, details) {
      // "hello" arrives on every (re)connection, "layout" on every Save.
      if (name === "hello" || name === "layout") catchUpWith(details.revision);
      reminders.onNews(name, details);
      assistant.onNews(name, details);
    },
    onConnectionChange: connectionIcon.show,
  });

  watchForScreenSwitching(stage, display.frame, {
    onPrevious: () => switchScreen(-1),
    onNext: () => switchScreen(+1),
  });
  setUpFullScreenButton(document.getElementById("full-screen-button"));
}

startDevicePage().catch((problem) => {
  console.error(problem);
  document.getElementById("device-body").replaceWith(
    el("p", "device-message", "The device page could not start. Is the server running?"),
  );
});
