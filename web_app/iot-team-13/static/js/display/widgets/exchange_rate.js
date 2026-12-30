// An exchange rate. Size 2x1. Settings: from which currency, to which currency.
//
// On a display, the rate is the real one: the page's feed of values has it from the server
// (common/widget_values_feed.js). Where the widget is only a picture of its kind (the lists an
// editor adds widgets from), it is an example value.

import { el } from "../../common/dom.js";
import { icon } from "../../common/icons.js";
import { exchangeRate } from "../units.js";

const NOT_KNOWN = "--";

/** rate: the number, or null when it is not known. */
function draw(body, settings, rate) {
  const pair = el("div", "exchange__pair");
  pair.append(el("span", "", settings.from), icon("arrow_right"), el("span", "", settings.to));

  const card = el("div", "exchange");
  card.append(pair, el("div", "exchange__rate", rate === null ? NOT_KNOWN : rate.toFixed(2)));
  body.replaceChildren(card);
}

/**
 * widgetValues: the page's feed of values. Left out, the widget shows an example value.
 * Returns the function that looks at the values again, or nothing for a picture.
 */
export function buildExchangeRate(body, { settings, demoData, widgetValues }) {
  if (!widgetValues) {
    draw(body, settings, exchangeRate(demoData.exchange_rates_to_usd, settings.from, settings.to));
    return null;
  }

  let drawn;    // the rate that is drawn now, to draw again only when it changed
  return () => {
    const rate = widgetValues.rate(settings.from, settings.to)?.rate ?? null;
    if (rate === drawn) return;
    drawn = rate;
    draw(body, settings, rate);
  };
}
