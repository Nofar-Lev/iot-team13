// The "Your device" card of the home page: a picture of what the device's display is showing,
// whether the device is connected, and when the layout was last saved.
//
// The picture is drawn by the same module the device uses, from the saved layout. It follows
// the live channel's news, which the page hands to it, so it changes by itself when a new
// layout is saved.

import { el } from "../common/dom.js";
import { icon } from "../common/icons.js";
import { createLayoutFollower } from "../common/layout_follower.js";
import { createWidgetValuesFeed } from "../common/widget_values_feed.js";
import { createDisplayView, preloadBackgrounds } from "../display/display_view.js";
import { keepDisplayFitted } from "../display/scale_to_fit.js";
import { describeSavedTime } from "./saved_time.js";

// The preview fills the card's width, up to this zoom.
const LARGEST_ZOOM = 1.4;
// The dark case around the preview, in page pixels on each side.
const CASE_EDGE = 12;
// How long the card waits for the server's first news, counted from the moment the page has
// finished loading (which is when the live channel is opened), before it says that there is
// no connection. Until then it is only starting up, and says so.
const WAIT_FOR_THE_FIRST_NEWS_MS = 6000;

/**
 * reminders: the page's reminders (common/reminders_feed.js); the display's reminders widget
 *            shows today's items from it.
 * Returns { onNews(name, details), onConnectionChange(isConnected) }: what the card wants to
 * be told from the page's live channel.
 */
export function setUpDeviceCard({ catalog, demoData, reminders, preview, screensBar, status, savedText }) {
  preloadBackgrounds(catalog);
  // The weather and the exchange rates of the saved layout's widgets, as the device gets them.
  const widgetValues = createWidgetValuesFeed();
  const display = createDisplayView({ catalog, demoData, todaysItems: reminders.todaysItems, widgetValues });
  // When the reminders change, the widget shows it at once, not at the clock's next tick.
  reminders.subscribe(() => display.updateNow());
  widgetValues.subscribe(() => display.updateNow());
  preview.append(display.frame);
  keepDisplayFitted(display.frame, preview, { margin: CASE_EDGE, largestZoom: LARGEST_ZOOM, useHeight: false });

  let layout = null;
  let screenIndex = 0;

  // --- The picture and the dots under it ------------------------------------------------------

  function arrowButton(iconName, label, step) {
    const button = el("button", "icon-button");
    button.type = "button";
    button.setAttribute("aria-label", label);
    button.append(icon(iconName));
    button.disabled = screenIndex + step < 0 || screenIndex + step >= layout.screens.length;
    button.addEventListener("click", () => showScreen(screenIndex + step));
    return button;
  }

  function showScreen(index) {
    screenIndex = Math.max(0, Math.min(index, layout.screens.length - 1));
    display.showScreen(layout.screens[screenIndex]);

    screensBar.replaceChildren();
    if (layout.screens.length < 2) return;
    const dots = el("div", "device-card__dots");
    layout.screens.forEach((_, dotIndex) => {
      const dot = el("button", `device-card__dot${dotIndex === screenIndex ? " device-card__dot--current" : ""}`);
      dot.type = "button";
      dot.setAttribute("aria-label", `Screen ${dotIndex + 1}`);
      dot.addEventListener("click", () => showScreen(dotIndex));
      dots.append(dot);
    });
    screensBar.append(
      arrowButton("back", "Previous screen", -1),
      dots,
      arrowButton("forward", "Next screen", +1),
    );
  }

  const catchUpWith = createLayoutFollower({
    onLayout(saved) {
      layout = saved.layout;
      widgetValues.follow(layout);
      showScreen(screenIndex);
      savedText.textContent = describeSavedTime(saved.saved_at, new Date());
      preview.dataset.revision = String(saved.revision);
    },
  });

  // --- Whether the device is connected --------------------------------------------------------

  // The page's connection to the server: "connecting" while the page starts up and has not
  // heard from the server yet, then "reachable", or "lost" when the server cannot be reached.
  // Starting up is not a fault, so it is not shown as one.
  let connection = "connecting";
  let deviceIsOnline = false;

  function showStatus() {
    let state = "offline";
    let text = "Device offline";
    let iconName = "not_connected";
    if (connection === "connecting") {
      state = "connecting";
      text = "Connecting to the server...";
      iconName = null;
    } else if (connection === "lost") {
      state = "no-server";
      text = "No connection to the server";
    } else if (deviceIsOnline) {
      state = "online";
      text = "Device online";
      iconName = "connected";
    }
    status.className = `device-status device-status--${state}`;
    status.dataset.state = state;
    status.replaceChildren(...(iconName ? [icon(iconName)] : []), el("span", "", text));
  }

  showStatus();

  // A server that cannot be reached at all never sends any news, so "connecting" must not
  // last for ever.
  function stopWaitingForTheFirstNews() {
    if (connection !== "connecting") return;
    connection = "lost";
    showStatus();
  }
  const startTheWait = () => setTimeout(stopWaitingForTheFirstNews, WAIT_FOR_THE_FIRST_NEWS_MS);
  if (document.readyState === "complete") startTheWait();
  else window.addEventListener("load", startTheWait, { once: true });

  return {
    onNews(name, details) {
      if (name === "hello") deviceIsOnline = details.device_online;
      if (name === "device") deviceIsOnline = details.online;
      if (name === "hello" || name === "layout") catchUpWith(details.revision);
      showStatus();
    },
    onConnectionChange(isConnected) {
      connection = isConnected ? "reachable" : "lost";
      showStatus();
    },
  };
}
