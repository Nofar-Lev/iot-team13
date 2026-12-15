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
  * `talking_to_the_device.md`: how the device and the server talk to each other, and why
    not through MQTT.
  * `reminders.md`: adding, seeing, changing and removing reminders, what the device shows of
    them, and why they are kept in a database.
  * `screenshots`: the pictures those documents use, taken from the app itself by
    `web_app/iot-team-13/tools/take_screenshots.py`. Those of `reminders.md` are in
    `screenshots/reminders`.
