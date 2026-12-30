// start_reason.h
// Why the board started this time: the power was switched on, a new program was put on it, or
// it restarted itself because something went wrong.
//
// A restart looks the same from outside whatever caused it: the screen flickers, and the
// backgrounds are gone until they have been fetched again. The chip remembers the cause, and this
// prints it as the first thing on the Serial Monitor, so that a restart can be told from the text.

#pragma once

// Once, at the start of setup(), after Serial.begin()
void printWhyTheBoardStarted();
