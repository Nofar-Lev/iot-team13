/*
 * ============================================================
 *  Test 1 - Board test: Guition JC3248W535C (ESP32-S3 N16R8)
 *  Project: Configurable Ambient Reminder & Info Display - Group 13
 * ============================================================
 *
 *  WORK ENVIRONMENT SETUP (Arduino IDE 2)
 *  ---------------------------------------
 *  1. Boards Manager: installed "esp32 by Espressif Systems" version 3.3.3
 *     (3.x is required by the GFX Library for Arduino; we do not update it
 *     during the project so all team members use the same version).
 *  2. Tools > Board: "ESP32S3 Dev Module"
 *  3. Tools settings changed from the defaults:
 *       - USB CDC On Boot : Enabled
 *           (Serial Monitor works over the board's built-in USB-C)
 *       - Flash Size      : 16MB (128Mb)
 *           (the board has 16MB of flash)
 *       - Partition Scheme: 16M Flash (3MB APP/9.9MB FATFS)
 *           (bigger space for the program, needed for LVGL)
 *       - PSRAM           : OPI PSRAM
 *           (turns on the 8MB external RAM, needed for the
 *            full-screen buffer and voice recording)
 *  4. Port: the COM port that appears when the board is plugged in
 *     (USB-C data cable; no extra USB driver is needed on Windows 10/11).
 *  5. Libraries installed (Library Manager):
 *       - GFX Library for Arduino (Moon On Our Nation) - display driver
 *  6. If upload does not start: hold BOOT, press RESET, release BOOT.
 *
 *  WHAT THIS TEST CHECKS
 *  ---------------------
 *  - The board connects and code uploads.
 *  - Chip, flash and PSRAM sizes are as expected.
 *  - 1 MB can really be allocated in PSRAM.
 *  - The board keeps running (prints every second).
 *
 *  PASS if: Flash = 16 MB, PSRAM about 8 MB, "PSRAM allocation: PASS",
 *  and the counter keeps printing.
 */

void setup() {
  Serial.begin(115200);
  delay(2000);  // time to open the Serial Monitor

  Serial.println();
  Serial.println("===== Board test - JC3248W535C =====");
  Serial.printf("Chip model : %s, %d cores, %d MHz\n",
                ESP.getChipModel(), ESP.getChipCores(), ESP.getCpuFreqMHz());
  Serial.printf("Flash size : %d MB\n", ESP.getFlashChipSize() / (1024 * 1024));
  Serial.printf("PSRAM size : %d bytes (%.1f MB)\n",
                ESP.getPsramSize(), ESP.getPsramSize() / (1024.0 * 1024.0));
  Serial.printf("Free heap  : %d bytes\n", ESP.getFreeHeap());
  Serial.printf("Free PSRAM : %d bytes\n", ESP.getFreePsram());

  // Try to really use the PSRAM: allocate 1 MB, write and check it
  const size_t size = 1024 * 1024;
  uint8_t *block = (uint8_t *)ps_malloc(size);
  bool ok = (block != NULL);
  if (ok) {
    for (size_t i = 0; i < size; i++) block[i] = i % 251;
    for (size_t i = 0; i < size; i++) {
      if (block[i] != i % 251) { ok = false; break; }
    }
    free(block);
  }
  Serial.println(ok ? "PSRAM allocation: PASS"
                    : "PSRAM allocation: FAIL - check Tools > PSRAM = OPI PSRAM");
  Serial.println("=====================================");
}

void loop() {
  static int counter = 0;
  if (counter > 10) {
    return;
  }
  Serial.printf("Board alive: %d s\n", counter++);
  delay(1000);
}