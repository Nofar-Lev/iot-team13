# Documentation

The wiring diagram and the instructions for operating the project.

* `connection diagram`: the wiring diagram of the device, with its Fritzing file (FZZ format).
  Nothing there yet.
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
  * `screenshots`: the pictures those documents use, taken from the app itself by
    `web_app/iot-team-13/tools/take_screenshots.py`. Those of `reminders.md` are in
    `screenshots/reminders` and `screenshots/reminders_and_the_device`.
