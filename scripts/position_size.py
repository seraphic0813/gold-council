#!/usr/bin/env python3
"""XAUUSD のRRとロットを計算する（W05用）。

口座・リスク%・契約サイズ・最小ロット・スプレッドは config.yaml から読む。
例:
  python3 scripts/position_size.py --side short --entry 3700 --sl 3711 \
      --tp1 3680 --tp2 3660 --usdjpy 160.6
"""
import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_config():
    """config.yaml を読む。PyYAML が無くても動くよう、必要な値だけ簡易パースする。"""
    text = (ROOT / "config.yaml").read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore
        return yaml.safe_load(text)
    except ImportError:
        pass
    cfg, section = {}, None
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        if not line.startswith(" ") and line.endswith(":"):
            section = line[:-1].strip()
            cfg[section] = {}
            continue
        if ":" in line and section is not None and line.startswith("  ") and not line.strip().startswith("-"):
            k, v = line.strip().split(":", 1)
            v = v.strip().strip('"')
            try:
                v = float(v)
            except ValueError:
                pass
            cfg[section][k.strip()] = v
    return cfg


def calc(side, entry, sl, tp1, tp2, usdjpy, cfg, spread=None):
    inst, acct = cfg["instrument"], cfg["account"]
    contract = float(inst["contract_size_oz"])
    min_lot = float(inst["min_lot"])
    step = float(inst["lot_step"])
    spread = float(inst["normal_spread_usd"]) if spread is None else spread
    max_loss_jpy = float(acct["balance_jpy"]) * float(acct["risk_pct"]) / 100.0

    sign = 1 if side == "long" else -1
    if sign * (entry - sl) <= 0:
        raise ValueError("損切りの位置がエントリーの逆側になっていない")
    for tp in (tp1, tp2):
        if sign * (tp - entry) <= 0:
            raise ValueError("利確の位置がエントリーの順方向になっていない")

    sl_dist = abs(entry - sl)
    risk_per_oz_usd = sl_dist + spread                  # スプレッドは損失側に乗せる
    rr1 = (abs(tp1 - entry) - spread) / risk_per_oz_usd
    rr2 = (abs(tp2 - entry) - spread) / risk_per_oz_usd

    loss_per_lot_jpy = risk_per_oz_usd * contract * usdjpy
    raw_lot = max_loss_jpy / loss_per_lot_jpy
    lot = math.floor(raw_lot / step + 1e-9) * step
    lot = round(lot, 2)
    max_sl_at_min_lot = max_loss_jpy / (min_lot * contract * usdjpy) - spread

    reasons = []
    if lot < min_lot:
        reasons.append(f"最小ロット{min_lot}でも損失{min_lot * loss_per_lot_jpy:,.0f}円 > 上限{max_loss_jpy:,.0f}円")
    if rr1 < 1.0:
        reasons.append(f"RR①が{rr1:.2f}（1.0未満）")
    if rr2 < 1.5:
        reasons.append(f"RR②が{rr2:.2f}（1.5未満）")

    use_lot = lot if lot >= min_lot else min_lot
    return {
        "side": side, "entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2,
        "usdjpy": usdjpy, "spread_usd": spread,
        "sl_distance_usd": round(sl_dist, 2),
        "rr1": round(rr1, 2), "rr2": round(rr2, 2),
        "lot": lot if lot >= min_lot else 0.0,
        "loss_jpy_at_sl": round(use_lot * loss_per_lot_jpy),
        "max_loss_jpy": round(max_loss_jpy),
        "max_sl_usd_at_min_lot": round(max_sl_at_min_lot, 2),
        "ok": not reasons,
        "reasons": reasons,
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--side", choices=["long", "short"], required=True)
    p.add_argument("--entry", type=float, required=True)
    p.add_argument("--sl", type=float, required=True)
    p.add_argument("--tp1", type=float, required=True)
    p.add_argument("--tp2", type=float, required=True)
    p.add_argument("--usdjpy", type=float, required=True)
    p.add_argument("--spread", type=float, default=None, help="省略時は config の平常スプレッド")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    try:
        r = calc(a.side, a.entry, a.sl, a.tp1, a.tp2, a.usdjpy, load_config(), a.spread)
    except ValueError as e:
        print(f"入力エラー: {e}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(r, ensure_ascii=False))
        return 0
    print(f"[{r['side'].upper()}] entry {r['entry']} / SL {r['sl']} (幅 ${r['sl_distance_usd']}) / "
          f"TP {r['tp1']}, {r['tp2']}")
    print(f"  RR①={r['rr1']}  RR②={r['rr2']}  (spread ${r['spread_usd']}, USDJPY {r['usdjpy']})")
    print(f"  ロット={r['lot']}  損切り時の損失={r['loss_jpy_at_sl']:,}円 / 上限 {r['max_loss_jpy']:,}円")
    print(f"  最小ロットで置ける損切り幅の上限: ${r['max_sl_usd_at_min_lot']}")
    print("  実行可否: " + ("OK" if r["ok"] else "NG（" + "／".join(r["reasons"]) + "）"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
