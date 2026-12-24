// voice_mic.h
// The INMP441 microphone: records a sentence and sends it to the server, in the background.
//
// The sound comes in all the time, 16000 numbers a second, and must be taken out before it is
// overwritten. So a task of its own does that, and the screen goes on drawing meanwhile.
//
// The server has Gemini write down the words, and goes on as if they had been typed. That takes some
// seconds. Meanwhile the page hears how far it is from its own questions, as always.

#pragma once
#include <stdint.h>
#include "voice_page.h"   // MicState

void voiceMicBegin();       // once, in setup()

// What the button on the page does
MicState    voiceMicState();
bool        voiceMicStart();
void        voiceMicFinish();    // enough was said: keep it
void        voiceMicCancel();    // throw it away. Once it is being sent, it is too late for that
void        voiceMicMaySend();   // the server knows about this recording, so it may be sent now
const char *voiceMicProblem();   // why the last recording came to nothing, or nullptr
