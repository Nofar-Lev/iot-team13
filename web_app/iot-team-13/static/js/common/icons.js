// The small pictures used on the display and in the pages, drawn as vector shapes.
// All of them were drawn for this project, so there is no licence to keep track of.

const LINE = 'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"';

const CLOUD = "M14 38a8 8 0 0 1-1.2-15.9 11 11 0 0 1 21.4 2.2A7 7 0 0 1 34 38H14z";

// A thin crescent: a circle of 11 around the middle, with a circle of 10 bitten out of its upper
// right. Thin on purpose: a fuller one looks like the sun.
const MOON = "M21.6 13.3A11 11 0 1 0 34 28.7A10 10 0 0 1 21.6 13.3z";
// The sun's eight rays, so that a clear day does not look like a full moon.
const RAYS = "M35.5 24.0L39.0 24.0M32.1 32.1L34.6 34.6M24.0 35.5L24.0 39.0M15.9 32.1L13.4 34.6M12.5 24.0L9.0 24.0M15.9 15.9L13.4 13.4M24.0 12.5L24.0 9.0M32.1 15.9L34.6 13.4";
const SUN_YELLOW = "#ffd27a";
const MOON_YELLOW = "#ffe9a8";
const RAIN_BLUE = "#a8d4ff";
// What is drawn on the cloud itself (three dots, a question mark): the dark of the display's cards.
const ON_THE_CLOUD = "#4a5470";
const CLOUD_OVER_SOMETHING = `<path d="${CLOUD}" fill="#ffffff" transform="translate(0 -6)"/>`;

const ICONS = {
  // --- Weather, on a 48x48 drawing. One for every "condition" the server names
  //     (server/widget_values.py): seven kinds of sky, two of them also by night, and two
  //     for when there is no weather to show. ---
  weather_sunny: {
    box: 48,
    shapes: `<circle cx="24" cy="24" r="7.5" fill="${SUN_YELLOW}"/>
             <path d="${RAYS}" fill="none" stroke="${SUN_YELLOW}" stroke-width="2.6" stroke-linecap="round"/>`,
  },
  weather_clear_night: { box: 48, shapes: `<path d="${MOON}" fill="${MOON_YELLOW}"/>` },
  weather_partly_cloudy: {
    box: 48,
    shapes: `<circle cx="32" cy="17" r="8.5" fill="${SUN_YELLOW}"/><path d="${CLOUD}" fill="#ffffff"/>`,
  },
  // The cloud is smaller here than by day, so that the thin moon shows.
  weather_partly_cloudy_night: {
    box: 48,
    shapes: `<path d="${MOON}" fill="${MOON_YELLOW}" transform="translate(11.4 -4.6) scale(0.9)"/>
             <path d="${CLOUD}" fill="#ffffff" transform="translate(0.9 5.7) scale(0.85)"/>`,
  },
  weather_cloudy: { box: 48, shapes: `<path d="${CLOUD}" fill="#ffffff"/>` },
  weather_rainy: {
    box: 48,
    shapes: `${CLOUD_OVER_SOMETHING}
             <path d="M17 37l-2 6M25 37l-2 6M33 37l-2 6" fill="none" stroke="${RAIN_BLUE}" stroke-width="2.5" stroke-linecap="round"/>`,
  },
  weather_stormy: {
    box: 48,
    shapes: `${CLOUD_OVER_SOMETHING}<path d="M27 30L19 40h6l-3 7 9-10h-6l3-7z" fill="${SUN_YELLOW}"/>`,
  },
  weather_snowy: {
    box: 48,
    shapes: `${CLOUD_OVER_SOMETHING}
             <circle cx="16" cy="38" r="1.9" fill="#ffffff"/><circle cx="24" cy="38" r="1.9" fill="#ffffff"/>
             <circle cx="32" cy="38" r="1.9" fill="#ffffff"/><circle cx="20" cy="44" r="1.9" fill="#ffffff"/>
             <circle cx="28" cy="44" r="1.9" fill="#ffffff"/>`,
  },
  weather_foggy: {
    box: 48,
    shapes: `${CLOUD_OVER_SOMETHING}
             <path d="M11 38h26M15 44h18" fill="none" stroke="#ffffff" stroke-opacity="0.75" stroke-width="2.5" stroke-linecap="round"/>`,
  },
  // The first answer is on its way.
  weather_loading: {
    box: 48,
    shapes: `<path d="${CLOUD}" fill="#ffffff"/>
             <circle cx="17.5" cy="29.5" r="2" fill="${ON_THE_CLOUD}"/><circle cx="24" cy="29.5" r="2" fill="${ON_THE_CLOUD}"/>
             <circle cx="30.5" cy="29.5" r="2" fill="${ON_THE_CLOUD}"/>`,
  },
  // Nobody knows the weather.
  weather_unknown: {
    box: 48,
    shapes: `<path d="${CLOUD}" fill="#ffffff"/>
             <path d="M20.3 24a3.9 3.9 0 1 1 6.3 3.1c-1.5 1.1-2.6 1.8-2.6 3.4" fill="none" stroke="${ON_THE_CLOUD}" stroke-width="2.6" stroke-linecap="round"/>
             <circle cx="24" cy="34.4" r="1.6" fill="${ON_THE_CLOUD}"/>`,
  },

  // --- Connection ---
  connected: {
    box: 24,
    shapes: `<path d="M3.51 10.51a12 12 0 0 1 16.98 0M6.34 13.34a8 8 0 0 1 11.32 0M9.17 16.17a4 4 0 0 1 5.66 0" ${LINE}/>
             <circle cx="12" cy="19.5" r="1.4" fill="currentColor"/>`,
  },
  not_connected: {
    box: 24,
    shapes: `<path d="M3.51 10.51a12 12 0 0 1 16.98 0M6.34 13.34a8 8 0 0 1 11.32 0M9.17 16.17a4 4 0 0 1 5.66 0" ${LINE} opacity="0.45"/>
             <circle cx="12" cy="19.5" r="1.4" fill="currentColor" opacity="0.45"/>
             <path d="M4.5 4.5l15 16" ${LINE}/>`,
  },

  // --- Small marks used inside widgets and lists ---
  thermometer: { box: 24, shapes: `<path d="M12 4a2 2 0 0 0-2 2v8.3a4 4 0 1 0 4 0V6a2 2 0 0 0-2-2z" ${LINE}/>` },
  droplet: { box: 24, shapes: `<path d="M12 3.5c3 3.8 5.5 6.6 5.5 10a5.5 5.5 0 0 1-11 0c0-3.4 2.5-6.2 5.5-10z" ${LINE}/>` },
  arrow_right: { box: 24, shapes: `<path d="M5 12h14M13 6l6 6-6 6" ${LINE}/>` },
  going_up: { box: 24, shapes: '<path d="M12 6l8 12H4z" fill="currentColor"/>' },
  going_down: { box: 24, shapes: '<path d="M12 18L4 6h16z" fill="currentColor"/>' },
  reminder_done: {
    box: 24,
    shapes: `<circle cx="12" cy="12" r="10" fill="currentColor"/>
             <path d="M7.5 12.5l3 3 6-6.5" fill="none" stroke="var(--tick-colour, #1d2b3a)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>`,
  },
  reminder_missed: {
    box: 24,
    shapes: `<circle cx="12" cy="12" r="9" ${LINE}/><path d="M12 7.5v5.5" ${LINE}/><circle cx="12" cy="16.5" r="1.2" fill="currentColor"/>`,
  },
  reminder_waiting: { box: 24, shapes: `<circle cx="12" cy="12" r="9" ${LINE}/>` },
  // Nobody knows what became of it: a question mark.
  reminder_unknown: {
    box: 24,
    shapes: `<circle cx="12" cy="12" r="9" ${LINE}/><path d="M9.6 9.6a2.5 2.5 0 1 1 3.6 2.3c-.8.4-1.2 1-1.2 1.9" ${LINE}/><circle cx="12" cy="16.9" r="1.2" fill="currentColor"/>`,
  },
  // It is ringing now: a bell with a wave on each side.
  reminder_ringing: {
    box: 24,
    shapes: `<path d="M8 16.5V11a4 4 0 0 1 8 0v5.5l1.5 1.5h-11zM10.5 20.5h3" ${LINE}/><path d="M4.5 8.5a8 8 0 0 0 0 5M19.5 8.5a8 8 0 0 1 0 5" ${LINE}/>`,
  },
  // It will ring again: a clock.
  reminder_snoozed: {
    box: 24,
    shapes: `<circle cx="12" cy="12" r="9" ${LINE}/><path d="M12 7v5.2l3.2 2" ${LINE}/>`,
  },

  // --- The pictures a reminder can have. One for every icon of data/reminder_catalog.json,
  //     named "reminder_icon_" and the icon's id there. ---
  reminder_icon_bell: { box: 24, shapes: `<path d="M6 16v-5a6 6 0 0 1 12 0v5l1.5 2h-15zM10 20.5a2 2 0 0 0 4 0" ${LINE}/>` },
  reminder_icon_pill: {
    box: 24,
    shapes: `<rect x="3.5" y="8.5" width="17" height="7" rx="3.5" transform="rotate(-40 12 12)" ${LINE}/><path d="M9.8 9.2l4.4 5.6" ${LINE}/>`,
  },
  reminder_icon_phone: {
    box: 24,
    shapes: `<path d="M6 4h3l1.5 4-2 1.5a10 10 0 0 0 6 6l1.5-2 4 1.5v3a2 2 0 0 1-2 2A15 15 0 0 1 4 6a2 2 0 0 1 2-2z" ${LINE}/>`,
  },
  reminder_icon_meal: { box: 24, shapes: `<path d="M7 3v18M4.5 3v5a2.5 2.5 0 0 0 5 0V3M17 3c-2.5 2-2.5 7 0 9.5V21" ${LINE}/>` },
  reminder_icon_water: { box: 24, shapes: `<path d="M12 3.5c3 3.8 5.5 6.6 5.5 10a5.5 5.5 0 0 1-11 0c0-3.4 2.5-6.2 5.5-10z" ${LINE}/>` },
  reminder_icon_bed: {
    box: 24,
    shapes: `<path d="M3 19v-9M3 15h18v4M21 15v-2a3 3 0 0 0-3-3h-7v5" ${LINE}/><circle cx="7" cy="11.5" r="1.6" ${LINE}/>`,
  },
  reminder_icon_calendar: { box: 24, shapes: `<path d="M5 6h14v14H5zM5 10.5h14M9 4v4M15 4v4" ${LINE}/>` },
  reminder_icon_heart: { box: 24, shapes: `<path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.5A4 4 0 0 1 19 10c0 5.6-7 10-7 10z" ${LINE}/>` },

  // --- Buttons in the pages ---
  back: { box: 24, shapes: `<path d="M15 5l-7 7 7 7" ${LINE}/>` },
  forward: { box: 24, shapes: `<path d="M9 5l7 7-7 7" ${LINE}/>` },
  down: { box: 24, shapes: `<path d="M5 9l7 7 7-7" ${LINE}/>` },
  plus: { box: 24, shapes: `<path d="M12 5v14M5 12h14" ${LINE}/>` },
  close: { box: 24, shapes: `<path d="M6 6l12 12M18 6L6 18" ${LINE}/>` },
  pencil: { box: 24, shapes: `<path d="M4 20l1-4L16.5 4.5a2.1 2.1 0 0 1 3 3L8 19l-4 1z" ${LINE}/>` },
  trash: { box: 24, shapes: `<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13" ${LINE}/>` },
  microphone: {
    box: 24,
    shapes: `<rect x="9" y="3" width="6" height="11" rx="3" ${LINE}/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21" ${LINE}/>`,
  },
  full_screen: { box: 24, shapes: `<path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5" ${LINE}/>` },
  home: { box: 24, shapes: `<path d="M4 11l8-7 8 7M6 10v9h12v-9" ${LINE}/>` },
  // A framed picture: a sun and a line of hills. Its lines are thinner than the other icons',
  // and the hills do not touch the frame, so that the three shapes stay apart at small sizes.
  backgrounds: {
    box: 24,
    shapes: `<g fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
               <rect x="2.2" y="3.8" width="19.6" height="16.4" rx="3.4"/>
               <circle cx="7.9" cy="8.9" r="1.6"/>
               <path d="M5.6 16.6l3.5-3.3 2.7 2.3 4-4.4 2.9 3.3"/>
             </g>`,
  },
};

/** A new picture element. Its size and colour come from the page's styles. */
export function icon(name, className = "") {
  const drawing = ICONS[name];
  if (!drawing) throw new Error(`There is no icon named "${name}"`);
  const holder = document.createElement("span");
  holder.className = `icon ${className}`.trim();
  holder.setAttribute("aria-hidden", "true");
  // Safe: the shapes come from the table above, never from anything a user typed.
  holder.innerHTML = `<svg viewBox="0 0 ${drawing.box} ${drawing.box}" xmlns="http://www.w3.org/2000/svg">${drawing.shapes}</svg>`;
  return holder;
}

export function hasIcon(name) {
  return name in ICONS;
}
