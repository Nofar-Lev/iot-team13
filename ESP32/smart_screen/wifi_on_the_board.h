// wifi_on_the_board.h
// The board's Wi-Fi: joining the network, saying on the Serial Monitor what happens to the
// connection and why, and starting it again when the device has been without it for a while
// (wifi_watch.h has the rules, and the reason for them).

#pragma once

// Once, at the start: joins the network of this name with this password, and goes on trying.
// It does not wait for the connection: the caller does, for as long as it likes.
void wifiStart(const char *name, const char *password);

// From loop(), often: starts the connection again when it is time (wifi_watch.h)
void wifiLookAfter();
