"""Which characters the device can show: the server's rule, and that the pages have the same one."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from server.display_characters import ENGLISH_ONLY, can_be_shown, only_what_can_be_shown, with_plain_signs

WEB_APP_DIR = Path(__file__).resolve().parent.parent

TEXTS = [
    "", "Take my pills", "CALL MOM", "Pay 50% of bill #3 (now)!", "~`@$^&*_+-=[]{}<>;:,.?/\\|", "0123456789",
    "כדורים של הבוקר", "Call אמא now", "خذ الدواء", "Принять таблетки", "Café at ten", "Call mom 📞", "a\tb", "a\nb",
    "Mom\u2019s birthday", "\u2018Quiet\u2019 hour", "Say \u201chi\u201d", "Nine \u2013 ten \u2014 eleven", "Wait\u2026",
    "Call\u00a0mom", "25°C", "naïve", "日本語", "x" * 300,
]


def test_every_character_from_the_space_to_the_tilde_can_be_shown_and_no_other():
    assert can_be_shown("".join(chr(code) for code in range(0x20, 0x7F)))
    for code in [0x00, 0x09, 0x0A, 0x1F, 0x7F, 0x80, 0xA0, 0xE9, 0x5D0, 0x2019, 0x1F4DE]:
        assert not can_be_shown(chr(code)), hex(code)


def test_the_signs_of_a_phone_become_the_signs_of_a_keyboard():
    assert with_plain_signs("Mom\u2019s \u201cbig\u201d day \u2013 wait\u2026") == 'Mom\'s "big" day - wait...'


@pytest.mark.parametrize("text", TEXTS)
def test_what_is_left_of_a_text_can_always_be_shown(text):
    assert can_be_shown(only_what_can_be_shown(text))


def test_the_pages_erase_exactly_what_the_server_refuses():
    """static/js/common/english_only.js is given the same texts as the server's rule."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is not installed")
    script = (
        'import { ENGLISH_ONLY, onlyWhatCanBeShown } from "./static/js/common/english_only.js";'
        "const texts = JSON.parse(process.argv[1]);"
        "console.log(JSON.stringify({ sentence: ENGLISH_ONLY, shown: texts.map((text) => onlyWhatCanBeShown(text)) }));"
    )
    result = subprocess.run([node, "--input-type=module", "-e", script, json.dumps(TEXTS)],
                            cwd=WEB_APP_DIR, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    of_the_pages = json.loads(result.stdout)

    assert of_the_pages["sentence"] == ENGLISH_ONLY
    for text, shown in zip(TEXTS, of_the_pages["shown"]):
        assert shown["text"] == only_what_can_be_shown(text), text
        # "Erased" on a page is the same as "refused" by the server.
        assert shown["wasErased"] == (not can_be_shown(with_plain_signs(text))), text
