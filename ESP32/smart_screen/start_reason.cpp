// start_reason.cpp - see start_reason.h

#include "start_reason.h"
#include <Arduino.h>
#include <esp_system.h>

// The chip's own word for the cause, in plain words
static const char *inWords(esp_reset_reason_t reason) {
  switch (reason) {
    case ESP_RST_POWERON:  return "the power was switched on";
    case ESP_RST_SW:       return "the program asked for a restart (also after a new program was put on)";
    case ESP_RST_USB:      return "the computer asked for a restart through the USB cable";
    case ESP_RST_EXT:      return "the RESET button, or the reset pin";
    case ESP_RST_PANIC:    return "THE PROGRAM CRASHED";
    case ESP_RST_TASK_WDT: return "THE WATCHDOG: one part of the program held the chip for too long";
    case ESP_RST_INT_WDT:  return "THE WATCHDOG (interrupts): something held the chip for too long";
    case ESP_RST_WDT:      return "THE WATCHDOG (another one)";
    case ESP_RST_BROWNOUT: return "THE POWER DIPPED: the board did not get enough from its cable";
    case ESP_RST_DEEPSLEEP: return "it woke from deep sleep";
    default:               return "not known";
  }
}

void printWhyTheBoardStarted() {
  esp_reset_reason_t reason = esp_reset_reason();
  Serial.printf("The board started because: %s (the chip's code for it: %d)\n", inWords(reason), (int)reason);
}
