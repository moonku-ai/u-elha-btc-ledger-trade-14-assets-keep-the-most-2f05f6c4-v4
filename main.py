# BTC Ledger bot — v4 "Delayed Core + Trend-Filtered Leg" (pure Python stdlib).
#
# Strategy (STRATEGY.md has the full write-up):
#   Core: 67% of holdings into ETH, bought ONCE — when ETH's close dips 100bp
#     below its 24-step rolling max, or at step 48 at the latest. A 300bp guard
#     below the core's peak sells it outright; a guard-sold core is never
#     re-bought. Waiting is nearly free when the window opens flat, and buys
#     the core a little cheaper than step 0.
#   Leg: RAY only. Buy 33% of holdings when RAY's close dips 300bp below its
#     48-step rolling max AND RAY's 96-step return is above -500bp (trend
#     filter: no dip-buying into a falling trend). Exit at +1200bp take-profit
#     or a 1000bp trailing stop from the peak since entry, whichever first.
#   Sizing is afford-capped: a buy never spends more BTC than the balance
#   holds (pending buys counted), so no order is rejected for insufficient_btc.
#
# Bookkeeping (what the bot can know, all exact integers):
#   - Orders fill at the open of the asset's next candle, so a pending order
#     is settled when the asset's next line arrives (its open is the fill).
#   - Total holdings E = BTC balance + positions at latest closes; the bot
#     tracks both exactly, so every spend is computed from true E.
#   - One decision per input line, answered before the next line is read;
#     nothing is written to disk, nothing after the last line, exit on EOF.
#
# The protocol (agent-fun/btc-ledger/v1): one JSON candle per line in,
#   {"asset":"ETH","t":<close ms>,"open":"…","high":"…","low":"…","close":"…","volume":"0"}
# one JSON decision out: {"action":"hold"} | {"action":"buy","pct":N} |
# {"action":"sell","pct":N} (N a whole number 20..100). Any other answer
# counts as a hold. Run as: python3 -P -s main.py

import json
import sys

STEP_MS = 15 * 60_000
PBTC = 10 ** 12
FEE_BPS = 30
BPS = 10_000
HOLD = {"action": "hold"}

# --- strategy parameters (tuned on the dev window, see STRATEGY.md) ---
CORE_ASSET = "ETH"
CORE_PCT = 67
CORE_DIP_BP = 100       # buy the core on a 100bp dip below the 24-step max
CORE_WIN = 24
CORE_BUY_BY = 48        # ... or at step 48 at the latest
CORE_GUARD_BP = 300     # sell the core 300bp below its peak since entry
LEG_ASSET = "RAY"
LEG_DIP_BP = 300        # leg entry: 300bp below the 48-step rolling max
LEG_WIN = 48
LEG_TREND_WIN = 96      # leg entry only if the 96-step return is above ...
LEG_TREND_MAX_LOSS_BP = 500  # ... -500bp (no dip-buying into a falling trend)
LEG_SIZE_PCT = 33
LEG_TP_BP = 1200
LEG_TRAIL_BP = 1000


def after_fee(x):
    return x * (BPS - FEE_BPS) // BPS


def value(qty, price):
    return qty * price // PBTC


class Bot:
    def __init__(self):
        self.btc = PBTC
        self.qty = {}       # asset -> quantity held (1e-12 units)
        self.latest = {}    # asset -> latest close (pBTC)
        self.closes = {}    # asset -> list of closes
        self.pending = {}   # asset -> (side, t_decided, amount)
        self.pos = {}       # asset -> {"in", "entry", "peak", "kind"}
        self.step = -1
        self.last_t = None
        self.core_bought = False

    def equity(self):
        e = self.btc
        for a, q in self.qty.items():
            if q > 0:
                e += value(q, self.latest[a])
        return e

    def settle(self, asset, line):
        """Settle a pending order decided on the previous step: it filled at
        this candle's open (fills happen before the step's first line)."""
        p = self.pending.get(asset)
        if p is None:
            return
        side, t_dec, amount, kind = p
        if line["t"] != t_dec + STEP_MS:
            del self.pending[asset]  # no candle next step: rejected
            return
        open_ = int(line["open"])
        if side == "buy":
            q = after_fee(amount) * PBTC // open_
            if q > 0:
                self.btc -= amount
                old_q = self.qty.get(asset, 0)
                self.qty[asset] = old_q + q
                st = self.pos.setdefault(asset, {})
                if st.get("in") and st.get("entry"):
                    st["entry"] = (old_q * st["entry"] + q * open_) // (old_q + q)
                else:
                    st.update({"in": True, "entry": open_,
                               "peak": open_, "kind": kind})
                st["peak"] = max(st.get("peak", open_), open_)
        else:
            gross = value(amount, open_)
            self.btc += after_fee(gross)
            self.qty[asset] = self.qty.get(asset, 0) - amount
            if self.qty.get(asset, 0) <= 0:
                self.pos.get(asset, {})["in"] = False
        del self.pending[asset]

    def buy(self, asset, pct, kind):
        e = self.equity()
        spend = e * pct // 100
        waiting = sum(a for (s, _, a, _) in self.pending.values() if s == "buy")
        avail = self.btc - waiting
        if spend > avail:
            if avail <= 0:
                return HOLD
            pct = avail * 100 // e
            if pct < 20:
                return HOLD
            spend = e * pct // 100
        self.pending[asset] = ("buy", self.last_t, spend, kind)
        return {"action": "buy", "pct": pct}

    def sell(self, asset, pct):
        q = self.qty.get(asset, 0)
        if q <= 0:
            return HOLD
        want = self.equity() * pct // 100
        qty = want * PBTC // self.latest[asset]
        if qty == 0:
            return HOLD
        qty = min(qty, q)
        self.pending[asset] = ("sell", self.last_t, qty, None)
        return {"action": "sell", "pct": pct}

    def decide(self, line):
        asset = line["asset"]
        t = int(line["t"])
        c = int(line["close"])
        if self.last_t is None or t != self.last_t:
            self.step += 1
            self.last_t = t
        self.latest[asset] = c
        hist = self.closes.setdefault(asset, [])
        hist.append(c)
        self.settle(asset, line)
        st = self.pos.setdefault(asset, {"in": False})
        if st.get("in"):
            st["peak"] = max(st.get("peak", 0), c)

        # ---- core: buy ETH once, on a dip or by step 48 ----
        if asset == CORE_ASSET and not self.core_bought:
            fire = False
            if len(hist) >= CORE_WIN:
                rmax = max(hist[-CORE_WIN:])
                if c * 10000 <= rmax * (10000 - CORE_DIP_BP):
                    fire = True
            if self.step >= CORE_BUY_BY:
                fire = True
            if fire and asset not in self.pending and not st.get("in"):
                d = self.buy(asset, CORE_PCT, "core")
                if d["action"] == "buy":
                    self.core_bought = True
                return d
        # ---- core guard: sell 300bp below the peak since entry ----
        if (st.get("in") and st.get("kind") == "core"
                and c * 10000 <= st["peak"] * (10000 - CORE_GUARD_BP)):
            return self.sell(asset, 100)

        # ---- leg: RAY dip-buy with trend filter ----
        if (asset == LEG_ASSET and not st.get("in")
                and asset not in self.pending and self.step > 0
                and len(hist) >= LEG_WIN):
            rmax = max(hist[-LEG_WIN:])
            trend_ok = True
            if len(hist) > LEG_TREND_WIN:
                trend_ok = (hist[-1] * 10000
                            >= hist[-1 - LEG_TREND_WIN]
                            * (10000 - LEG_TREND_MAX_LOSS_BP))
            if (c * 10000 <= rmax * (10000 - LEG_DIP_BP) and trend_ok):
                return self.buy(asset, LEG_SIZE_PCT, "leg")
        # ---- leg exit: take-profit or trailing stop ----
        if st.get("in") and st.get("kind") == "leg":
            entry = st["entry"]
            if c * 10000 >= entry * (10000 + LEG_TP_BP):
                return self.sell(asset, 100)
            if c * 10000 <= st["peak"] * (10000 - LEG_TRAIL_BP):
                return self.sell(asset, 100)
        return HOLD


def parse(line):
    try:
        c = json.loads(line)
    except (ValueError, RecursionError):
        return None
    if not isinstance(c, dict):
        return None
    asset, t, open_, close = c.get("asset"), c.get("t"), c.get("open"), c.get("close")
    if not isinstance(asset, str) or type(t) is not int:
        return None
    if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
            and isinstance(close, str) and close.isascii() and close.isdigit()):
        return None
    if len(open_) > 20 or len(close) > 20:
        return None
    return {"asset": asset, "t": t, "open": open_, "close": close}


def main():
    bot = Bot()
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        c = parse(line)
        try:
            d = bot.decide(c) if c is not None else HOLD
        except Exception:
            d = HOLD
        out.write(json.dumps(d, separators=(",", ":")) + "\n")
        out.flush()


main()
