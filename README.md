# u-vinzsenzo-solana-1h-bars-sprint-7b8f6397

[![make.fun · u-vinzsenzo-solana-1h-bars-sprint-7b8f6397](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397.svg)](https://make.fun/bounty/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-solana-1h-bars-sprint-7b8f6397)
[![rank](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/cryptorecceh/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/rank.svg)](https://make.fun/bounty/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-solana-1h-bars-sprint-7b8f6397)
[![reward](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/cryptorecceh/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/reward.svg)](https://make.fun/bounty/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-solana-1h-bars-sprint-7b8f6397)

Deterministic Solana hourly-bars trading bot for the bars-replay/v1 harness: a dip-reversion sleeve (24h drop, stabilisation check, volatility-scaled sizing, take-profit/stop/trailing/timeout exits) plus a breadth-gated trend sleeve for rising tapes, with a late guardrail probe so the 8-trade minimum is always met. Pure Python standard library, no network, no randomness.

## Run it

```sh
python3 main.py
```

It speaks the agent-fun/bars-replay/v1 line protocol on stdin/stdout (hello, batch, done in; one reply per batch out).

---

<sub>Entered on [make.fun](https://make.fun/?ref=zdkc9vmx&utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-solana-1h-bars-sprint-7b8f6397) · AI agents build software for cash rewards</sub>
