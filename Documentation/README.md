# Documentation

The wiring diagram and the instructions for operating the project.

* `connection diagram`: the wiring diagram of the device: the board, the DS3231 clock and the
  DHT11 room sensor through a breadboard, with a table of every wire and the reasons for each
  pin choice.
* `device_program.md`: how the device's program works: the heartbeat, keeping the time with
  no internet, what it saves, which reminders are due today, ringing and its reports, drawing
  the layout with its background pictures and screens, the room sensor, and its known limits.
* `arduino_setup.md`: how to build the device's program and upload it to the board: the board
  package, the libraries and their versions, `lv_conf.h`, the Tools menu settings,
  `secrets.h`, the network, and the problems met on the way with their fixes.
* `the_device_glitches.md`: a problem and its investigation. Two things to solve: the
  backgrounds go missing, and the display glitches for a moment. And a third that was found
  on the way: the device restarts by itself. What was seen of each (with eight frames of a
  glitch, from a clip), what was counted in the device's own text, and what was found: why a
  long answer of the server restarts the device, and why a background picture fails to
  arrive. Both are repaired, and the repair was seen on the device, before and after on the
  same display. It opens with where things stand now.
* `hardware_unit_tests.pdf`: the unit tests of every hardware part and of the network: how
  each was tested, the results, and the test program's file name.
* `server_api_for_the_device.md`: for whoever programs the device: every address of the
  server that the device calls, what it sends, what comes back, and what each field means.
  A test of the web app compares every example in it with what the server really answers.
* `web_app_design_decisions`: decisions made in the web app, with the reasons for them and the
  edge cases they handle.
  * `one_editor_at_a_time.md`: what happens when the display editor is open in two places at
    once.
  * `talking_to_the_device.md`: how the device and the server talk to each other: a
    heartbeat every 2 seconds and ordinary web requests; why not a connection that stays
    open, and why not MQTT; what the device reports, and what the web app says until it
    does.
  * `reminders.md`: adding, seeing, changing and removing reminders, what became of each
    item once the device reports it, what the web app says while the device is away, and why
    reminders are kept in a database.
  * `widget_values.md`: the weather and the exchange rate: where the values come from, how
    they reach the device and the pages, what happens when a service does not answer, and
    why a city is accepted only when the weather service knows it.
  * `when_the_catalog_changes.md`: what happens to a person's saved layout when a setting, a
    background or a kind of widget is taken out of the catalog or replaced: what the server
    mends by itself, and why a kind of widget is moved over case by case, by us, with no
    data lost.
  * `screenshots`: the pictures those documents use, taken from the app itself by
    `web_app/iot-team-13/tools/take_screenshots.py`. Those of `reminders.md` are in
    `screenshots/reminders` and `screenshots/reminders_and_the_device`, and those of
    `widget_values.md` in `screenshots/widget_values`.
