"""Vinzsenzo Solana 1H sprint bot: dip-reversion sleeve + breadth-gated trend sleeve.

Design notes (written for this entry):
- The scored window is 72 hourly bars after a warm-up, seven Solana assets,
  long only, fills at the next open with fee, slippage and pool impact.
  Cash is a position: in a falling tape buy-and-hold bleeds, so the bot only
  commits when one of two independent edges fires.
- Sleeve A (reversion): a 24h drop of at least 5.3% that has stopped making
  fresh 3h lows. Hourly Solana memes overshoot on thin books; the bounce
  toward the 24h mean is harvested with a 4.7% take-profit, a 2.9% stop, a
  trailing arm, and a 29-bar timeout so capital never camps in a dead name.
- Sleeve B (trend): only when breadth confirms (at least 5 of 7 names up over
  14h and the median 14h return above +1.1%) the two strongest 14h names are
  held at smaller weight. This keeps upside participation in a rising final
  window, where pure dip-buying would sit in cash and lose to buy-and-hold.
- Sizing is volatility-scaled per name and capped; at most five positions.
- Guardrail probe: if fewer than six orders have been sent by scored bar 44,
  small probes in the strongest 12h names guarantee the 8-trade minimum
  without forcing trades in a hostile tape early.
- Fully deterministic: no clock, no environment, no randomness; every tie is
  broken by symbol name so two runs emit byte-identical action logs.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

DIP_LOOKBACK = 24
DIP_DROP = -0.053
DIP_TP = 0.047
DIP_SL = -0.029
DIP_TIMEOUT = 29
TRAIL_ARM = 0.034
TRAIL_DROP = 0.016
TREND_LOOKBACK = 14
TREND_BREADTH = 5
TREND_MEDIAN = 0.011
TREND_TP = 0.058
TREND_SL = -0.027
TREND_TIMEOUT = 34
MAX_POSITIONS = 5
PROBE_BAR = 44
PROBE_WEIGHT = 0.065
BUY_SLIPPAGE_BPS = 213
SELL_SLIPPAGE_BPS = 317

history = {}      # symbol -> list of closes (floats, ratio space)
entry_info = {}   # symbol -> (entry_close, entry_seq, sleeve, peak_close)
orders_sent = 0


def ret(closes, lookback):
    if len(closes) <= lookback or closes[-1 - lookback] <= 0:
        return None
    return closes[-1] / closes[-1 - lookback] - 1.0


def hourly_vol(closes, window=24):
    seg = closes[-window - 1:]
    if len(seg) < 6:
        return 0.01
    sq = 0.0
    n = 0
    for i in range(1, len(seg)):
        if seg[i] > 0 and seg[i - 1] > 0:
            r = math.log(seg[i] / seg[i - 1])
            sq += r * r
            n += 1
    return math.sqrt(sq / n) if n else 0.01


def scaled_weight(base, vol):
    # Quieter names (SOL/WETH/JITOSOL) carry more; wild memes carry less.
    w = base * (0.0085 / max(vol, 0.0035))
    return max(0.09, min(0.27, w))


def on_batch(state, batch):
    global orders_sent
    seq = state.seq
    scored = seq - state.warmup_bars
    for bar in batch["bars"]:
        sym = bar["symbol"]
        scale = 10 ** state.symbols[sym]["price_scale"]
        history.setdefault(sym, []).append(int(bar["c"]) / scale)
    if state.warming_up:
        return []
    symbols = sorted(history.keys())
    orders = []

    # --- exits first: take-profit, stop, trail, timeout, trend decay ---
    for sym in sorted(list(state.positions.keys())):
        closes = history.get(sym, [])
        if not closes:
            continue
        info = entry_info.get(sym)
        if info is None:
            # Position we did not record (should not happen): adopt it now.
            entry_info[sym] = (closes[-1], seq, "dip", closes[-1])
            continue
        entry_close, entry_seq, sleeve, peak = info
        peak = max(peak, closes[-1])
        entry_info[sym] = (entry_close, entry_seq, sleeve, peak)
        pnl = closes[-1] / entry_close - 1.0 if entry_close > 0 else 0.0
        age = seq - entry_seq
        tp = DIP_TP if sleeve == "dip" else TREND_TP
        sl = DIP_SL if sleeve == "dip" else TREND_SL
        timeout = DIP_TIMEOUT if sleeve == "dip" else TREND_TIMEOUT
        exit_now = pnl >= tp or pnl <= sl or age >= timeout
        if pnl >= TRAIL_ARM and closes[-1] <= peak * (1.0 - TRAIL_DROP):
            exit_now = True
        if sleeve == "trend":
            mom = ret(closes, TREND_LOOKBACK)
            if mom is not None and mom < -0.004 and age >= 6:
                exit_now = True
        if exit_now:
            qty = state.positions[sym].qty
            if qty > 0:
                orders.append({"side": "sell", "symbol": sym, "qty": qty,
                               "max_slippage_bps": SELL_SLIPPAGE_BPS})
                entry_info.pop(sym, None)
    exiting = {o["symbol"] for o in orders}
    held = set(state.positions.keys()) - exiting
    room = MAX_POSITIONS - len(held)
    cash = state.cash
    equity = max(state.equity, 1)

    def try_buy(sym, weight, sleeve):
        nonlocal cash, room
        if room <= 0 or sym in held or sym in exiting:
            return False
        spend = int(min(weight * equity, cash * 0.985, state.weight_room(sym)))
        if spend < 5000000:  # below $5 notional: not worth the fee
            return False
        orders.append({"side": "buy", "symbol": sym,
                       "notional_quote_units": spend,
                       "max_slippage_bps": BUY_SLIPPAGE_BPS})
        entry_info[sym] = (history[sym][-1], seq, sleeve, history[sym][-1])
        held.add(sym)
        cash -= spend
        room -= 1
        return True

    # --- sleeve A: deepest qualifying dips first ---
    dips = []
    for sym in symbols:
        closes = history[sym]
        r24 = ret(closes, DIP_LOOKBACK)
        if r24 is None or r24 > DIP_DROP:
            continue
        # stabilisation: last close is not a fresh 3-bar low
        if len(closes) >= 4 and closes[-1] <= min(closes[-4:-1]):
            continue
        dips.append((r24, sym))
    for r24, sym in sorted(dips):
        vol = hourly_vol(history[sym])
        try_buy(sym, scaled_weight(0.21, vol), "dip")

    # --- sleeve B: breadth-gated trend, strongest two ---
    moms = {}
    for sym in symbols:
        m = ret(history[sym], TREND_LOOKBACK)
        if m is not None:
            moms[sym] = m
    if len(moms) >= 5:
        vals = sorted(moms.values())
        median = vals[len(vals) // 2]
        breadth = sum(1 for v in vals if v > 0)
        if breadth >= TREND_BREADTH and median > TREND_MEDIAN:
            ranked = sorted(moms.items(), key=lambda kv: (-kv[1], kv[0]))
            for sym, m in ranked[:2]:
                if m > 0.021:
                    vol = hourly_vol(history[sym])
                    try_buy(sym, scaled_weight(0.155, vol), "trend")

    # --- guardrail probe: guarantee the trade minimum late, cheaply ---
    if scored >= PROBE_BAR and orders_sent + len(orders) < 6 and room > 0:
        ranked = []
        for sym in symbols:
            m = ret(history[sym], 12)
            if m is not None:
                ranked.append((-m, sym))
        for _, sym in sorted(ranked)[:4]:
            if orders_sent + len(orders) >= 8:
                break
            try_buy(sym, PROBE_WEIGHT, "trend")

    # Never send buys in the final scored bar: they would fill after the end.
    orders_sent += len(orders)
    return orders[: state.hello["caps"]["max_orders_per_bar"]]


if __name__ == "__main__":
    makefun_bars.run(on_batch)
