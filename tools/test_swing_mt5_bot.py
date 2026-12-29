"""Testes do robo swing (canal nativo MT5) sem tocar em dinheiro nem no terminal.

Cobre:
- calendario do manifesto (proximo dia util, inclusive fim de semana);
- integridade SHA-256 do manifesto;
- recusa de manifesto vencido / execucao repetida;
- carteira PAPER (compra, custodia, venda, caixa e emolumentos);
- guardas do broker em dry-run (nada e enviado, volume minimo respeitado).
"""

from __future__ import annotations

from datetime import datetime
import json
import pathlib
import sys
import tempfile

TOOLS_DIR = pathlib.Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import swing_mt5_bot as botmod
from swing_mt5_bot import (
    Holding,
    Ledger,
    PaperStore,
    Portfolio,
    SwingBot,
    next_business_day,
    sha256_manifest,
)
from mt5_broker import BrokerError, OrderResult, Quote


class StubBroker:
    """Broker falso: cotacoes fixas, sem IPC, sem envio."""

    def __init__(self, prices: dict[str, float] | None = None) -> None:
        self.prices = prices or {"AMZO34": 74.0, "SMAL11": 100.0}
        self.dry_run = True
        self.sent: list[tuple] = []
        self.cash = 498.95
        self.equity = 498.95

    def quote(self, symbol: str) -> Quote:
        px = self.prices.get(symbol)
        if px is None:
            raise BrokerError(f"sem cotacao {symbol}")
        return Quote(symbol=symbol, bid=px - 0.01, ask=px, last=px, open=px,
                     time=datetime.now(), spread_pct=0.0001)

    def account(self) -> dict:
        return {"cash": self.cash, "equity": self.equity, "balance": self.cash}

    def send(self, symbol: str, side: str, volume: float, sl: float | None = None,
             comment: str = "") -> OrderResult:
        self.sent.append((symbol, side, volume, sl))
        return OrderResult(True, 0, "simulado", symbol, side, int(volume),
                           self.prices[symbol], simulated=True)

    def positions(self) -> list:
        return []


def test_next_business_day_skips_weekend():
    friday = datetime(2026, 12, 11)          # sexta
    assert next_business_day(friday) == "2026-12-14"   # segunda
    monday = datetime(2026, 12, 7)
    assert next_business_day(monday) == "2026-12-08"


def test_manifest_hash_detects_tampering(tmpdir: pathlib.Path):
    body = {"valid_for_session": "2026-12-09", "planned_entries": []}
    body["manifest_sha256"] = sha256_manifest(body)
    assert sha256_manifest(body) == body["manifest_sha256"]

    tampered = dict(body)
    tampered["planned_entries"] = [{"symbol": "AMZO34"}]
    tampered["manifest_sha256"] = body["manifest_sha256"]
    assert sha256_manifest(tampered) != tampered["manifest_sha256"]


def test_paper_portfolio_roundtrip(tmpdir: pathlib.Path):
    store = PaperStore(tmpdir / "paper.json")
    port = Portfolio(StubBroker(), live=False)
    port.paper = store

    port.apply_buy("AMZO34", 3, 74.0, stop=68.08)
    data = store.load()
    assert len(data["positions"]) == 1
    assert data["positions"][0]["quantity"] == 3
    custo = 3 * 74.0 * (1 + botmod.B3_EMOLUMENTS_RATE)
    assert abs(data["cash"] - (botmod.INITIAL_CAPITAL - custo)) < 0.01

    h = Holding(data["positions"][0]["ticket"], "AMZO34", "AMZO34", 3, 74.0, "2026-12-08", 68.08)
    pnl = port.apply_sell(h, 76.0)
    assert abs(pnl - 6.0) < 1e-6
    data = store.load()
    assert data["positions"] == []
    assert len(data["closed"]) == 1
    assert data["closed"][0]["pnl"] == 6.0


def test_guard_stale_manifest():
    bot = SwingBot(live=False, force=False)
    stale = {"valid_for_session": "2000-01-01", "planned_entries": []}
    stale["manifest_sha256"] = sha256_manifest(stale)
    try:
        bot._guard_session(stale)
    except RuntimeError as exc:
        assert "2000-01-01" in str(exc)
    else:
        raise AssertionError("manifesto vencido deveria ser recusado")


def test_guard_tampered_manifest():
    bot = SwingBot(live=False, force=False)
    body = {"valid_for_session": datetime.now().strftime("%Y-%m-%d"), "planned_entries": []}
    body["manifest_sha256"] = "0" * 64
    try:
        bot._guard_session(body)
    except RuntimeError as exc:
        assert "SHA-256" in str(exc)
    else:
        raise AssertionError("hash invalido deveria ser recusado")


def test_idempotency_blocks_second_execution(tmpdir: pathlib.Path):
    ledger = Ledger(tmpdir / "l.sqlite3")
    ledger.record_run("execute", "2026-12-09", False, "OK", {})
    assert ledger.already_ran("execute", "2026-12-09", False)
    assert not ledger.already_ran("execute", "2026-12-09", True)
    assert not ledger.already_ran("execute", "2026-12-10", False)


def test_high_water_mark():
    with tempfile.TemporaryDirectory() as tmp:
        ledger = Ledger(pathlib.Path(tmp) / "l.sqlite3")
        ledger.record_equity("2026-12-08", False, 500.0, 500.0, 500.0)
        ledger.record_equity("2026-12-09", False, 470.0, 470.0, 500.0)
        assert ledger.high_water_mark(False) == 500.0


def test_broker_dry_run_never_sends(monkeypatch):
    """Em dry-run o broker devolve fill simulado sem chamar order_send."""
    import mt5_broker as mb

    chamadas = {"n": 0}

    def fake_order_send(req):  # pragma: no cover - nao deve ser chamado
        chamadas["n"] += 1
        raise AssertionError("order_send nao deveria ser chamado em dry-run")

    class FakeInfo:
        digits = 2
        point = 0.01
        volume_min = 1.0
        volume_step = 1.0
        trade_stops_level = 0
        visible = True

    class FakeTick:
        bid = 74.0
        ask = 74.02
        last = 74.0
        time = int(datetime.now().timestamp())

    class FakeAccount:
        login = 1001361102
        equity = 498.95
        balance = 498.95
        margin_free = 498.95
        currency = "BRL"

    monkeypatch.setattr(mb.mt5, "symbol_info", lambda s: FakeInfo())
    monkeypatch.setattr(mb.mt5, "symbol_info_tick", lambda s: FakeTick())
    monkeypatch.setattr(mb.mt5, "account_info", lambda: FakeAccount())
    monkeypatch.setattr(mb.mt5, "order_send", fake_order_send)
    monkeypatch.setattr(mb.mt5, "copy_rates_from_pos", lambda *a, **k: [{"open": 74.0}])

    broker = mb.MT5Broker(dry_run=True)
    broker._connected = True
    res = broker.send("AMZO34", "BUY", 3, sl=68.1)
    assert res.ok and res.simulated
    assert chamadas["n"] == 0


def test_broker_rejects_volume_below_minimum(monkeypatch):
    import mt5_broker as mb

    class FakeInfo:
        digits = 2
        point = 0.01
        volume_min = 100.0
        volume_step = 100.0
        trade_stops_level = 0
        visible = True

    class FakeTick:
        bid = 40.0
        ask = 40.01
        last = 40.0
        time = int(datetime.now().timestamp())

    monkeypatch.setattr(mb.mt5, "symbol_info", lambda s: FakeInfo())
    monkeypatch.setattr(mb.mt5, "symbol_info_tick", lambda s: FakeTick())
    monkeypatch.setattr(mb.mt5, "copy_rates_from_pos", lambda *a, **k: [{"open": 40.0}])

    broker = mb.MT5Broker(dry_run=True)
    try:
        broker.send("PETR4", "BUY", 1)
    except BrokerError as exc:
        assert "abaixo do minimo" in str(exc)
    else:
        raise AssertionError("volume invalido deveria ser recusado")


def test_execution_symbol_fractional_routing():
    assert botmod.execution_symbol("PETR4", 5) == "PETR4F"
    assert botmod.execution_symbol("WEGE3", 4) == "WEGE3F"
    assert botmod.execution_symbol("PETR4", 100) == "PETR4"
    assert botmod.execution_symbol("AMZO34", 3) == "AMZO34"
    assert botmod.execution_symbol("BOVA11", 1) == "BOVA11"
    assert botmod.execution_symbol("SMAL11", 2) == "SMAL11"


def test_live_env_authorization_accepts_genial(monkeypatch):
    import os
    import mt5_broker as mb

    for k in ("GENIAL_LIVE_AUTHORIZED", "MT5_LIVE_AUTHORIZED", "CLEAR_LIVE_AUTHORIZED"):
        monkeypatch.setattr(os, "environ", {**os.environ, k: "0"})
    assert not mb.is_live_env_authorized()

    monkeypatch.setattr(os, "environ", {**os.environ, "GENIAL_LIVE_AUTHORIZED": "1"})
    assert mb.is_live_env_authorized()


def test_genial_swing_zero_balance_fallback():
    """Genial MT5 Swing Trade reporta balance=0/equity=0; Portfolio usa teto R$ 500 - posicoes."""
    from mt5_broker import Position

    class GenialZeroBroker(StubBroker):
        def __init__(self) -> None:
            super().__init__({"PETR4F": 41.0})
            self.cash = 0.0
            self.equity = 0.0
            self._pos: list[Position] = []

        def positions(self) -> list[Position]:
            return self._pos

    b = GenialZeroBroker()
    port = Portfolio(b, live=True, live_budget=500.0)
    assert port.cash() == 500.0
    assert port.equity() == 500.0

    # Com 5 PETR4F compradas a R$ 40,00 (R$ 200 investidos), cotadas a R$ 41,00 (R$ 205)
    b._pos = [Position(1, "PETR4F", "PETR4", 5, 40.0, datetime.now())]
    assert port.cash() == 300.0
    assert abs(port.equity() - (300.0 + 5 * 40.99)) < 0.02

    # Apos lucro realizado de +R$ 5,00 (Genial mostra balance=+5.00), equity vira R$ 505,00 (nao R$ 5,00!)
    b._pos = []
    b.cash = 5.0
    b.equity = 5.0
    assert port.cash() == 505.0
    assert port.equity() == 505.0


class _SimpleMonkeyPatch:
    """Fallback minimo de monkeypatch para execucao direta sem pytest."""

    def __init__(self) -> None:
        self._undo: list[tuple[object, str, object]] = []

    def setattr(self, target: object, name: str, value: object) -> None:
        old = getattr(target, name)
        self._undo.append((target, name, old))
        setattr(target, name, value)

    def undo(self) -> None:
        for target, name, old in reversed(self._undo):
            setattr(target, name, old)
        self._undo.clear()


def main() -> int:
    testes = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    falhas = 0
    for t in testes:
        mp = _SimpleMonkeyPatch()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                if t.__code__.co_argcount == 1:
                    arg = t.__code__.co_varnames[0]
                    if arg == "tmpdir":
                        t(pathlib.Path(tmp))
                    elif arg == "monkeypatch":
                        t(mp)
                    else:
                        t()
                else:
                    t()
                print(f"OK   {t.__name__}")
            except Exception as exc:  # noqa: BLE001
                falhas += 1
                print(f"FALHA {t.__name__}: {exc}")
            finally:
                mp.undo()
    print(f"\n{len(testes) - falhas}/{len(testes)} testes OK")
    return 1 if falhas else 0


if __name__ == "__main__":
    raise SystemExit(main())
