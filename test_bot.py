"""Tests for the v4 bot (main.py). The e2e test is the gate: the bot run as a
real subprocess over the kit dataset must reproduce the lab score EXACTLY
(1.089.378.837.791). Run: python3 test_bot.py"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "btc-ledger-v4-work", "lab"))
from replay import replay_bot

KIT = os.path.expanduser(
    "~/workspace/makefun/btc-ledger-v4-kit/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4-kit")
BOT = os.path.expanduser("~/workspace/makefun/btc-ledger-v4/main.py")
PY313 = "/tmp/py313/bin/python3"
EXPECT = {"score": 1_089_378_837_791, "final": 1_108_744_797_322,
          "drawdown_ppm": 17_466, "trades": 4}


def test_e2e_exact():
    (score, eng) = replay_bot(BOT, KIT, PY313)
    for k, v in EXPECT.items():
        assert score[k] == v, (k, score[k], v)


def test_determinism():
    (s1, _) = replay_bot(BOT, KIT, PY313)
    (s2, _) = replay_bot(BOT, KIT, PY313)
    assert s1 == s2


def test_malformed_input_holds():
    p = subprocess.run([PY313, "-P", "-s", BOT],
                       input=b"not json\n{\"action\":\"hold\"}\n{\"asset\":\"ETH\"}\n",
                       capture_output=True, timeout=60)
    assert p.returncode == 0, p.stderr.decode()[:500]
    outs = p.stdout.decode().splitlines()
    assert outs == ['{"action":"hold"}'] * 3, outs


def test_no_writes_and_clean_exit():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        p = subprocess.run([PY313, "-P", "-s", BOT],
                           input=b"{\"asset\":\"ETH\",\"t\":1796084100000,\"open\":\"100\",\"high\":\"100\",\"low\":\"100\",\"close\":\"100\",\"volume\":\"0\"}\n",
                           capture_output=True, timeout=60, cwd=d)
        assert p.returncode == 0
        assert p.stdout.decode().splitlines() == ['{"action":"hold"}']
        assert os.listdir(d) == [], os.listdir(d)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items())
             if k.startswith("test_") and callable(v)]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"PASS {t.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {t.__name__}: {e}")
    print(f"{len(tests) - failed}/{len(tests)} passed")
    sys.exit(1 if failed else 0)
