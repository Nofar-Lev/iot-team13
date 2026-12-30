// Tries answer_reading.cpp on a computer, with a stand-in for the connection that hands over an
// answer in pieces, each at its own moment, and a clock that moves only when the reader sleeps.
//
// The clock is the point: time passes here ONLY by sleeping. A reader that waited without
// sleeping would see the clock stand still and go round for ever; the stand-in counts its
// fruitless tries and stops the test after far too many.
//
//   g++ -std=c++17 -I ../smart_screen answer_reading_test.cpp ../smart_screen/answer_reading.cpp -o t && ./t
#include "answer_reading.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

// ---- the clock of the tests ----
static uint32_t now_ms = 0;
static uint32_t slept_ms = 0;
static int sleeps = 0;
static uint32_t nowMs() { return now_ms; }
static void sleepMs(uint32_t ms) { now_ms += ms; slept_ms += ms; sleeps++; }
static const AnswerClock CLOCK = {nowMs, sleepMs};

// ---- the connection of the tests ----
struct Piece { uint32_t afterMs; std::string bytes; };    // how long after the test's start it arrives
class PiecesOnAClock : public AnswerSource {
 public:
  std::vector<Piece> pieces;
  bool closes = false;                 // whether the other side closes the connection at all,
  uint32_t closesAfterMs = 0;          // and how long after the test's start
  uint32_t startedAt = now_ms;         // (elapsed time, so that the clock may go round to zero)
  int fruitlessTries = 0, tries = 0;
  size_t mostAskedAtOnce = 0;
  size_t handedOver = 0;
  size_t oneTryGivesAtMost = SIZE_MAX; // a connection may hand over less than was asked for

  int takeWhatArrived(uint8_t *into, size_t most) override {
    tries++;
    if (most > mostAskedAtOnce) mostAskedAtOnce = most;
    if (tries > 2000000) { printf("    THE READER SPINS: two million tries with the clock standing still\n"); exit(2); }
    std::string arrived;
    for (const Piece &p : pieces) if (p.afterMs <= now_ms - startedAt) arrived += p.bytes;
    if (arrived.size() <= handedOver) { fruitlessTries++; return 0; }
    size_t n = arrived.size() - handedOver;
    if (n > most) n = most;
    if (n > oneTryGivesAtMost) n = oneTryGivesAtMost;
    memcpy(into, arrived.data() + handedOver, n);
    handedOver += n;
    return (int)n;
  }
  bool isOpen() override { return !closes || now_ms - startedAt < closesAfterMs; }
};

// ---- a small way to say what is expected ----
static int failed = 0, checked = 0;
static void expect(bool ok, const char *what) {
  checked++;
  if (!ok) { failed++; printf("    FAILED: %s\n", what); }
}
static void test(const char *name, uint32_t clockShows = 1000) {
  printf("%s\n", name);
  now_ms = clockShows; slept_ms = 0; sleeps = 0;
}
static const AnswerLimits LIMITS = {4000, 15000};   // as the heartbeat has them

static std::string textOf(size_t bytes, char letter) { return std::string(bytes, letter); }

int main() {
  std::string text;

  test("An answer that is all there is read at once, with no sleep");
  { PiecesOnAClock c; c.pieces = {{0, textOf(332, 'a')}};
    AnswerRead how = readAnswerAsText(c, 332, LIMITS, CLOCK, text);
    expect(how == ANSWER_WHOLE, "whole"); expect(text == textOf(332, 'a'), "the same bytes");
    expect(sleeps == 0, "it did not sleep"); }

  test("THE FAULT OF 30 DECEMBER: two pieces, the second one 6 seconds late, longer than the watchdog's 5");
  { PiecesOnAClock c; c.pieces = {{0, textOf(1400, 'a')}, {6000, textOf(407, 'b')}};
    AnswerLimits patient = {8000, 15000};
    AnswerRead how = readAnswerAsText(c, 1807, patient, CLOCK, text);
    expect(how == ANSWER_WHOLE, "whole, in the end");
    expect(text == textOf(1400, 'a') + textOf(407, 'b'), "both pieces, in order");
    expect(slept_ms >= 6000 && slept_ms < 6100, "it slept through the six seconds");
    expect(c.fruitlessTries == sleeps, "every try that brought nothing was followed by a sleep: it never spins");
    expect(sleeps > 1000, "in many short sleeps, so that everything else runs meanwhile"); }

  test("The second piece never comes, and the connection stays open: it gives up at its limit");
  { PiecesOnAClock c; c.pieces = {{0, textOf(1400, 'a')}};
    AnswerRead how = readAnswerAsText(c, 1807, LIMITS, CLOCK, text);
    expect(how == ANSWER_TOO_SLOW, "too slow");
    expect(text.size() == 1400, "what did arrive is kept");
    expect(slept_ms >= 4000 && slept_ms < 4100, "after the quiet limit of 4 seconds, not later");
    expect(c.fruitlessTries == sleeps + 1, "it never spun: a sleep after every try that brought nothing, but the last"); }

  test("Nothing comes at all");
  { PiecesOnAClock c;
    AnswerRead how = readAnswerAsText(c, 500, LIMITS, CLOCK, text);
    expect(how == ANSWER_TOO_SLOW, "too slow"); expect(text.empty(), "nothing arrived");
    expect(slept_ms >= 4000 && slept_ms < 4100, "after 4 seconds"); }

  test("A trickle: a byte every 100 ms never trips the quiet limit, and the whole limit ends it");
  { PiecesOnAClock c; for (int i = 0; i < 1000; i++) c.pieces.push_back({i * 100u, "x"});
    AnswerRead how = readAnswerAsText(c, 1000, LIMITS, CLOCK, text);
    expect(how == ANSWER_TOO_SLOW, "too slow");
    expect(slept_ms >= 15000 && slept_ms < 15200, "after the whole limit of 15 seconds");
    expect(text.size() >= 149 && text.size() <= 152, "with the 150 or so bytes that came"); }

  test("The connection ends in the middle: it says so at once, and does not wait for the limit");
  { PiecesOnAClock c; c.pieces = {{0, textOf(700, 'a')}}; c.closes = true; c.closesAfterMs = 300;
    AnswerRead how = readAnswerAsText(c, 1807, LIMITS, CLOCK, text);
    expect(how == ANSWER_CUT_OFF, "cut off"); expect(text.size() == 700, "what did arrive is kept");
    expect(slept_ms >= 300 && slept_ms < 400, "as soon as the connection ended"); }

  test("The server closes right after the last byte, as it does: that is a whole answer");
  { PiecesOnAClock c; c.pieces = {{0, textOf(332, 'a')}}; c.closes = true; c.closesAfterMs = 0;
    AnswerRead how = readAnswerAsText(c, 332, LIMITS, CLOCK, text);
    expect(how == ANSWER_WHOLE, "whole"); expect(text.size() == 332, "all of it"); }

  test("Closed already, with the last piece arriving in the same moment: the bytes are not lost");
  { PiecesOnAClock c; c.pieces = {{0, textOf(1000, 'a')}, {50, textOf(807, 'b')}}; c.closes = true; c.closesAfterMs = 50;
    AnswerRead how = readAnswerAsText(c, 1807, LIMITS, CLOCK, text);
    expect(how == ANSWER_WHOLE, "whole"); expect(text.size() == 1807, "all of it"); }

  test("A connection that hands over a little at a time, with everything there: no sleep is needed");
  { PiecesOnAClock c; c.pieces = {{0, textOf(1807, 'a')}}; c.oneTryGivesAtMost = 100;
    AnswerRead how = readAnswerAsText(c, 1807, LIMITS, CLOCK, text);
    expect(how == ANSWER_WHOLE, "whole"); expect(text.size() == 1807, "all of it"); expect(sleeps == 0, "no sleep"); }

  test("It never asks for more than is still missing, and takes no more than the answer's length");
  { PiecesOnAClock c; c.pieces = {{0, textOf(5000, 'a')}};
    AnswerRead how = readAnswerAsText(c, 1807, LIMITS, CLOCK, text);
    expect(how == ANSWER_WHOLE, "whole"); expect(text.size() == 1807, "only the answer");
    expect(c.mostAskedAtOnce <= 1807, "never more than is missing"); }

  test("An answer of no bytes is whole at once, and the connection is not even asked");
  { PiecesOnAClock c;
    AnswerRead how = readAnswerAsText(c, 0, LIMITS, CLOCK, text);
    expect(how == ANSWER_WHOLE, "whole"); expect(text.empty(), "empty"); expect(c.tries == 0, "not asked"); }

  test("The clock goes round to zero in the middle of a wait (after 49 days): the limits still hold", 0xFFFFFFFFu - 1500);
  { PiecesOnAClock c; c.pieces = {{0, textOf(100, 'a')}};
    AnswerRead how = readAnswerAsText(c, 500, LIMITS, CLOCK, text);
    expect(how == ANSWER_TOO_SLOW, "too slow");
    expect(slept_ms >= 4000 && slept_ms < 4100, "after 4 seconds, across the turn of the clock");
    expect(now_ms < 10000, "and the clock did go round"); }

  test("Into plain bytes, as a picture is read");
  { PiecesOnAClock c; c.pieces = {{0, textOf(4000, 'p')}, {200, textOf(4563, 'q')}};
    std::vector<uint8_t> picture(8563); size_t got = 0;
    AnswerLimits forAPicture = {4000, 10000};
    AnswerRead how = readAnswer(c, picture.data(), picture.size(), forAPicture, CLOCK, got);
    expect(how == ANSWER_WHOLE, "whole"); expect(got == 8563, "every byte");
    expect(picture[0] == 'p' && picture[3999] == 'p' && picture[4000] == 'q' && picture[8562] == 'q', "in order"); }

  test("Each outcome has words for the Serial Monitor");
  { expect(std::string(answerReadInWords(ANSWER_WHOLE)) == "whole", "whole");
    expect(std::string(answerReadInWords(ANSWER_TOO_SLOW)).find("slow") != std::string::npos, "slow");
    expect(std::string(answerReadInWords(ANSWER_CUT_OFF)).find("cut off") != std::string::npos, "cut off"); }

  printf("\n%d checks, %d failed\n", checked, failed);
  return failed ? 1 : 0;
}
