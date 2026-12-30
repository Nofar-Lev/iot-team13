"""A stand-in for a service on the internet, for the tests of the sources that ask one."""
from urllib.parse import parse_qs, urlparse


class PretendService:
    """Answers each address with what the test chose for it, and keeps what it was asked."""

    def __init__(self, **answers):
        self.answers = answers       # a word of the address -> the JSON to answer with
        self.asked = []

    def __call__(self, address):
        self.asked.append(address)
        for word, answer in self.answers.items():
            if word in address:
                if isinstance(answer, Exception):
                    raise answer
                return answer
        raise AssertionError(f"Nobody expected {address}")

    def asked_for(self, word):
        return [parse_qs(urlparse(address).query) for address in self.asked if word in address]
