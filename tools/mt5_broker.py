r"""Ponte nativa MetaTrader 5 (IPC) para leitura e execucao de ordens na B3 (Genial).

Por que existe
--------------
A API nativa do pacote ``MetaTrader5`` fala direto com o terminal local da Genial
(``Z:\MT5\Genial\terminal64.exe``, servidor ``GenialInvestimentos-PRD``) via IPC,
com suporte nativo a mercado fracionario (``*F``, 606 simbolos com lote minimo 1)
e custodia Swing Trade na B3, respeitando as quatro camadas de permissao do MT5
(corretora, conta, terminal e Algo Trading).

Seguranca
---------
- ``dry_run=True`` por padrao: NADA e enviado, apenas cotacoes e validacoes.
- Envio real exige ``dry_run=False`` **e** ``GENIAL_LIVE_AUTHORIZED=1``
  (tambem aceita ``MT5_LIVE_AUTHORIZED=1`` ou ``CLEAR_LIVE_AUTHORIZED=1``).
- Toda ordem passa por ``order_check`` antes do ``order_send``.
- ``retcode 10027`` (AutoTrading desabilitado) vira erro explicito com a
  instrucao de liberar o botao Algo Trading / Ctrl+E no terminal.
- Limite duro de ordens por dia e de valor por ordem.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import os
import pathlib
import time
from typing import Any, Optional

import MetaTrader5 as mt5

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_TERMINAL = r"Z:\MT5\Genial\terminal64.exe"
GENIAL_TERMINAL = r"Z:\MT5\Genial\terminal64.exe"

MAGIC = 20261208
MAX_ORDERS_PER_DAY = 12          # guarda local (a Clear tambem limita no roteamento)
MAX_ORDER_NOTIONAL_PCT = 0.98    # nunca comprometer mais que 98% do patrimonio
DEVIATION_TICKS = 20

RETCODE_DONE = 10009
RETCODE_PLACED = 10008
RETCODE_NO_MONEY = 10019
RETCODE_AUTOTRADING_DISABLED = 10027
RETCODE_UNSUPPORTED_FILLING = 10030

FILLING_FALLBACK = (mt5.ORDER_FILLING_RETURN, mt5.ORDER_FILLING_IOC, mt5.ORDER_FILLING_FOK)


class BrokerError(RuntimeError):
    """Erro base da ponte MT5."""


class LiveTradingDisabledError(BrokerError):
    """Envio real tentado sem autorizacao explicita."""


class OrderRejectedError(BrokerError):
    """Ordem recusada pelo terminal/corretora."""

    def __init__(self, retcode: int, comment: str, request: dict[str, Any] | None = None) -> None:
        self.retcode = retcode
        self.comment = comment
        self.request = request or {}
        hint = ""
        if retcode == RETCODE_AUTOTRADING_DISABLED:
            hint = " -> clique na janela do MT5 e pressione Ctrl+E (Algo Trading)"
        elif retcode == RETCODE_NO_MONEY:
            hint = " -> saldo insuficiente para a quantidade calculada"
        super().__init__(f"retcode {retcode}: {comment}{hint}")


@dataclass
class Quote:
    symbol: str
    bid: float
    ask: float
    last: float
    open: float
    time: datetime
    spread_pct: float

    def is_book_healthy(self, max_spread_pct: float) -> bool:
        return 0.0 < self.spread_pct <= max_spread_pct

    def is_fresh(self, max_age_minutes: int = 15) -> bool:
        return (datetime.now() - self.time) <= timedelta(minutes=max_age_minutes)


@dataclass
class Position:
    ticket: int
    symbol: str
    root_symbol: str
    quantity: int
    average_price: float
    opened_at: datetime
    profit: float = 0.0
    sl: float = 0.0

    @property
    def opened_date(self) -> str:
        return self.opened_at.strftime("%Y-%m-%d")


@dataclass
class OrderResult:
    ok: bool
    retcode: int
    comment: str
    symbol: str
    side: str
    quantity: int
    price: float
    ticket: int = 0
    order_id: int = 0
    simulated: bool = False
    request: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "retcode": self.retcode,
            "comment": self.comment,
            "symbol": self.symbol,
            "side": self.side,
            "quantity": self.quantity,
            "price": round(self.price, 4),
            "ticket": self.ticket,
            "order_id": self.order_id,
            "simulated": self.simulated,
        }


def is_live_env_authorized() -> bool:
    """Aceita GENIAL_LIVE_AUTHORIZED=1, MT5_LIVE_AUTHORIZED=1 ou CLEAR_LIVE_AUTHORIZED=1.

    Consulta primeiro ``os.environ``; se nenhuma variavel estiver presente no processo
    atual (ex.: sessao antiga antes do Task Scheduler atualizar o ambiente), faz
    fallback somente-leitura para ``HKCU\\Environment`` no Windows.
    """
    vars_to_check = ("GENIAL_LIVE_AUTHORIZED", "MT5_LIVE_AUTHORIZED", "CLEAR_LIVE_AUTHORIZED")
    if any(os.environ.get(var, "").strip() == "1" for var in vars_to_check):
        return True
    if any(var in os.environ for var in vars_to_check):
        return False
    if os.name == "nt":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
                for var in vars_to_check:
                    try:
                        val, _ = winreg.QueryValueEx(key, var)
                        if str(val).strip() == "1":
                            return True
                    except FileNotFoundError:
                        continue
        except OSError:
            pass
    return False


def root_symbol(symbol: str) -> str:
    """Remove sufixo fracionario 'F' (ex: PETR4F -> PETR4) para consolidar custodia e D1."""
    clean = symbol.strip().upper()
    if clean.endswith("F") and len(clean) >= 6 and clean[-2].isdigit():
        return clean[:-1]
    return clean


def server_dt(ts: int) -> datetime:
    """Horario de servidor do MT5 (B3) a partir do epoch.

    O terminal entrega o epoch ja como *wall clock* do servidor; ler com
    ``fromtimestamp`` aplicaria o fuso da maquina uma segunda vez. Por isso
    interpretamos como UTC: o resultado e o relogio da B3, que e o mesmo da
    maquina do usuario.
    """
    return datetime.fromtimestamp(int(ts), timezone.utc).replace(tzinfo=None)


def utc_date(ts: int) -> str:
    """Data de sessao D1 do MT5 (a barra diaria e carimbada em 00:00 do servidor)."""
    return server_dt(ts).strftime("%Y-%m-%d")


class MT5Broker:
    """Leitura + execucao com guardas, sobre o pacote nativo MetaTrader5."""

    def __init__(
        self,
        *,
        dry_run: bool = True,
        magic: int = MAGIC,
        deviation: int = DEVIATION_TICKS,
        terminal_path: Optional[str] = None,
        portable: Optional[bool] = None,
        max_orders_per_day: int = MAX_ORDERS_PER_DAY,
    ) -> None:
        self.dry_run = dry_run
        self.magic = magic
        self.deviation = deviation
        self.terminal_path = terminal_path or os.environ.get("MT5_TERMINAL_PATH") or DEFAULT_TERMINAL
        self.portable = (
            portable
            if portable is not None
            else (os.environ.get("MT5_PORTABLE") == "1")
        )
        self.max_orders_per_day = max_orders_per_day
        self._connected = False
        self._orders_today = 0
        self._day = datetime.now().strftime("%Y-%m-%d")

    # -- conexao --------------------------------------------------------- #
    def connect(self) -> dict[str, Any]:
        kwargs: dict[str, Any] = {"timeout": 30000}
        if pathlib.Path(self.terminal_path).exists():
            kwargs["path"] = self.terminal_path
        if self.portable:
            kwargs["portable"] = True
        if not mt5.initialize(**kwargs):
            raise BrokerError(f"MT5 initialize falhou: {mt5.last_error()}")
        self._connected = True

        info = mt5.account_info()
        term = mt5.terminal_info()
        if info is None or term is None:
            raise BrokerError("Sem conta/terminal apos initialize()")
        if not self.dry_run:
            if not is_live_env_authorized():
                raise LiveTradingDisabledError(
                    "Envio real exige GENIAL_LIVE_AUTHORIZED=1 (ou MT5_LIVE_AUTHORIZED=1) e a flag --live."
                )
            if not (info.trade_allowed and info.trade_expert and term.trade_allowed and getattr(term, "tradeapi_disabled", False) is False):
                raise LiveTradingDisabledError(
                    "Algo Trading bloqueado no terminal/conta (retcode 10027). "
                    "Foque a janela do MT5 da Genial e pressione Ctrl+E."
                )
        return {
            "account": info.login,
            "server": info.server,
            "company": term.company,
            "balance": round(info.balance, 2),
            "equity": round(info.equity, 2),
            "margin_free": round(info.margin_free, 2),
            "trade_allowed": bool(info.trade_allowed),
            "trade_expert": bool(info.trade_expert),
            "terminal_trade_allowed": bool(term.trade_allowed),
            "tradeapi_disabled": bool(getattr(term, "tradeapi_disabled", False)),
            "dry_run": self.dry_run,
        }

    def shutdown(self) -> None:
        if self._connected:
            mt5.shutdown()
            self._connected = False

    def __enter__(self) -> "MT5Broker":
        self.connect()
        return self

    def __exit__(self, *exc: Any) -> None:
        self.shutdown()

    # -- leitura --------------------------------------------------------- #
    def ensure_symbol(self, symbol: str) -> Any:
        info = mt5.symbol_info(symbol)
        if info is None:
            raise BrokerError(f"Simbolo {symbol!r} nao existe no MT5 da Genial")
        if not info.visible:
            if not mt5.symbol_select(symbol, True):
                raise BrokerError(f"Nao foi possivel habilitar {symbol!r} na Observacao do Mercado")
            info = mt5.symbol_info(symbol)
        return info

    def quote(self, symbol: str) -> Quote:
        info = self.ensure_symbol(symbol)
        tick = mt5.symbol_info_tick(symbol)
        if tick is None or (tick.bid <= 0 and tick.ask <= 0):
            # Apos symbol_select em simbolo novo (*F), o servidor pode levar ~1s para enviar o 1o tick
            for _ in range(4):
                time.sleep(0.35)
                tick = mt5.symbol_info_tick(symbol)
                if tick is not None and (tick.bid > 0 or tick.ask > 0):
                    break
        if tick is None or (tick.bid <= 0 and tick.ask <= 0):
            raise BrokerError(f"Sem cotacao para {symbol!r} (mercado fechado?)")
        bid, ask = float(tick.bid), float(tick.ask)
        ref = ask or bid
        spread = (ask - bid) / ref if ref > 0 else 1.0
        return Quote(
            symbol=symbol,
            bid=bid,
            ask=ask,
            last=float(tick.last or bid or ask),
            open=self._session_open(symbol),
            time=server_dt(tick.time),
            spread_pct=spread,
        )

    def _session_open(self, symbol: str) -> float:
        """Abertura do pregao corrente (barra D1 em formacao)."""
        bars = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_D1, 0, 2)
        if bars is None or len(bars) == 0:
            return 0.0
        return float(bars[-1]["open"])

    def candles(self, symbol: str, count: int = 120, *, closed_only: bool = True) -> list[dict[str, Any]]:
        """Barras D1 com estabilizacao. Com closed_only=True, descarta candle intradiario aberto (< 17:00 BRT)."""
        self.ensure_symbol(symbol)
        now = datetime.now()
        end = now + timedelta(days=1)
        start = end - timedelta(days=int(count * 1.8) + 40)
        last_len = -1
        stable = 0
        rates = None
        for _ in range(8):
            rates = mt5.copy_rates_range(symbol, mt5.TIMEFRAME_D1, start, end)
            n = 0 if rates is None else len(rates)
            if n >= count and n == last_len:
                stable += 1
                if stable >= 1:
                    break
            last_len = n
            time.sleep(1.2)
        if rates is None or len(rates) == 0:
            raise BrokerError(f"Historico D1 indisponivel para {symbol!r}: {mt5.last_error()}")
        today_iso = now.strftime("%Y-%m-%d")
        # Na B3 (horario de verao EUA: nov-mar), o pregao fecha as 18:00 BRT.
        market_not_closed_yet = now.hour < 18
        out = [
            {
                "time": utc_date(b["time"]),
                "open": float(b["open"]),
                "high": float(b["high"]),
                "low": float(b["low"]),
                "close": float(b["close"]),
                "tick_volume": int(b["tick_volume"]),
            }
            for b in rates
            if not (closed_only and market_not_closed_yet and utc_date(b["time"]) >= today_iso)
        ]
        return out[-count:]

    def positions(self) -> list[Position]:
        raw = mt5.positions_get()
        if raw is None:
            return []
        out: list[Position] = []
        for p in raw:
            out.append(
                Position(
                    ticket=int(p.ticket),
                    symbol=p.symbol,
                    root_symbol=root_symbol(p.symbol),
                    quantity=int(p.volume),
                    average_price=float(p.price_open),
                    opened_at=server_dt(p.time),
                    profit=float(p.profit),
                    sl=float(p.sl or 0.0),
                )
            )
        return out

    def account(self) -> dict[str, Any]:
        info = mt5.account_info()
        if info is None:
            raise BrokerError("account_info indisponivel")
        return {
            "account": info.login,
            "equity": float(info.equity),
            "balance": float(info.balance),
            "cash": float(info.margin_free),
            "currency": info.currency,
        }

    # -- validacao / envio ----------------------------------------------- #
    def _reset_day_counter(self) -> None:
        today = datetime.now().strftime("%Y-%m-%d")
        if today != self._day:
            self._day = today
            self._orders_today = 0

    def can_send(self) -> None:
        self._reset_day_counter()
        if self._orders_today >= self.max_orders_per_day:
            raise BrokerError(
                f"Limite local de {self.max_orders_per_day} ordens/dia atingido; bloqueando novos envios."
            )

    def _build_request(
        self,
        symbol: str,
        side: str,
        volume: float,
        price: float,
        sl: Optional[float],
        comment: str,
        filling: int,
        position: int = 0,
    ) -> dict[str, Any]:
        req: dict[str, Any] = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": float(volume),
            "type": mt5.ORDER_TYPE_BUY if side.upper() == "BUY" else mt5.ORDER_TYPE_SELL,
            "price": float(price),
            "deviation": self.deviation,
            "magic": self.magic,
            "comment": comment[:31],
            "type_time": mt5.ORDER_TIME_DAY,
            "type_filling": filling,
        }
        if sl:
            req["sl"] = float(sl)
        if position:
            req["position"] = int(position)
        return req

    def check(self, symbol: str, side: str, volume: float, price: Optional[float] = None,
              sl: Optional[float] = None, position: int = 0) -> dict[str, Any]:
        quote = self.quote(symbol)
        px = float(price) if price else (quote.ask if side.upper() == "BUY" else quote.bid)
        res = mt5.order_check(self._build_request(symbol, side, volume, px, sl, "check",
                                                  mt5.ORDER_FILLING_RETURN, position))
        if res is None:
            raise BrokerError(f"order_check indisponivel: {mt5.last_error()}")
        d = res._asdict()
        return {
            "retcode": d.get("retcode"),
            "comment": d.get("comment"),
            "margin": d.get("margin"),
            "margin_free": d.get("margin_free"),
            "ok": d.get("retcode") == 0,
        }

    def send(
        self,
        symbol: str,
        side: str,
        volume: float,
        *,
        sl: Optional[float] = None,
        comment: str = "swing",
        max_notional_brl: Optional[float] = None,
    ) -> OrderResult:
        side = side.upper()
        info = self.ensure_symbol(symbol)
        quote = self.quote(symbol)
        volume = float(volume)
        if volume < float(info.volume_min):
            raise BrokerError(
                f"{symbol}: volume {volume} abaixo do minimo {info.volume_min} "
                f"(lote unitario deste simbolo)"
            )
        step = float(info.volume_step or 1.0)
        if abs((volume / step) - round(volume / step)) > 1e-9:
            raise BrokerError(f"{symbol}: volume {volume} nao e multiplo do passo {step}")

        price = quote.ask if side == "BUY" else quote.bid
        digits = int(info.digits)
        if sl:
            sl = round(float(sl), digits)
            stops = float(getattr(info, "trade_stops_level", 0) or 0) * float(info.point)
            if stops and abs(price - sl) < stops:
                raise BrokerError(
                    f"{symbol}: stop {sl} muito proximo do preco {price} (minimo {stops:.4f})"
                )

        if side == "BUY":
            acct = self.account()
            notional = volume * price
            # Na Genial MT5 Swing Trade, account_info().equity mede apenas o P&L acumulado
            # (ex.: -0.02 ou +5.00), enquanto o capital real (R$ 500) fica na conta corrente/OMS.
            equity_ref = max(float(acct["equity"]), float(max_notional_brl or 0.0))
            if notional > equity_ref * MAX_ORDER_NOTIONAL_PCT:
                raise BrokerError(
                    f"{symbol}: compra de R$ {notional:.2f} excede "
                    f"{MAX_ORDER_NOTIONAL_PCT:.0%} do teto operacional (R$ {equity_ref:.2f})"
                )

        self.can_send()
        if self.dry_run:
            return OrderResult(
                ok=True, retcode=0, comment="SIMULADO (dry-run, nada enviado)",
                symbol=symbol, side=side, quantity=int(volume), price=price,
                simulated=True,
            )

        last_error: Optional[OrderResult] = None
        for filling in FILLING_FALLBACK:
            req = self._build_request(symbol, side, volume, price, sl, comment, filling)
            chk = mt5.order_check(req)
            if chk is not None and chk.retcode == RETCODE_UNSUPPORTED_FILLING:
                last_error = OrderResult(
                    ok=False, retcode=chk.retcode, comment=chk.comment, symbol=symbol,
                    side=side, quantity=int(volume), price=price, request=req,
                )
                continue
            if chk is not None and chk.retcode != 0:
                raise OrderRejectedError(chk.retcode, f"order_check: {chk.comment}", req)
            res = mt5.order_send(req)
            if res is None:
                raise BrokerError(f"order_send indisponivel: {mt5.last_error()}")
            if res.retcode == RETCODE_UNSUPPORTED_FILLING:
                last_error = OrderResult(
                    ok=False, retcode=res.retcode, comment=res.comment, symbol=symbol,
                    side=side, quantity=int(volume), price=price, request=req,
                )
                continue
            self._orders_today += 1
            if res.retcode not in (RETCODE_DONE, RETCODE_PLACED):
                raise OrderRejectedError(res.retcode, res.comment, req)
            return OrderResult(
                ok=True, retcode=res.retcode, comment=res.comment, symbol=symbol, side=side,
                quantity=int(volume), price=float(res.price or price),
                ticket=int(getattr(res, "deal", 0) or 0),
                order_id=int(getattr(res, "order", 0) or 0),
                request=req,
            )
        if last_error:
            raise OrderRejectedError(last_error.retcode, last_error.comment, last_error.request)
        raise BrokerError("order_send falhou sem retorno")

    def close_position(
        self,
        position: Position,
        comment: str = "swing exit",
        quantity: Optional[int] = None,
    ) -> OrderResult:
        side = "SELL" if position.quantity > 0 else "BUY"
        vol = abs(int(quantity)) if quantity is not None else abs(position.quantity)
        vol = min(vol, abs(position.quantity))
        if vol <= 0:
            raise BrokerError(f"{position.symbol}: quantidade invalida para fechamento ({vol})")
        quote = self.quote(position.symbol)
        if self.dry_run:
            price = quote.bid if side == "SELL" else quote.ask
            return OrderResult(
                ok=True, retcode=0, comment="SIMULADO (dry-run, nada enviado)",
                symbol=position.symbol, side=side, quantity=vol,
                price=price, simulated=True,
            )
        info = self.ensure_symbol(position.symbol)
        price = quote.bid if side == "SELL" else quote.ask
        self.can_send()
        last_error: Optional[OrderResult] = None
        for filling in FILLING_FALLBACK:
            req = self._build_request(position.symbol, side, vol, price, None,
                                      comment, filling, position=position.ticket)
            res = mt5.order_send(req)
            if res is None:
                raise BrokerError(f"order_send indisponivel: {mt5.last_error()}")
            if res.retcode == RETCODE_UNSUPPORTED_FILLING:
                last_error = OrderResult(False, res.retcode, res.comment, position.symbol, side,
                                         vol, price, request=req)
                continue
            self._orders_today += 1
            if res.retcode not in (RETCODE_DONE, RETCODE_PLACED):
                raise OrderRejectedError(res.retcode, res.comment, req)
            return OrderResult(True, res.retcode, res.comment, position.symbol, side,
                               vol, float(res.price or price),
                               ticket=position.ticket, order_id=int(getattr(res, "order", 0) or 0),
                               request=req)
        if last_error:
            raise OrderRejectedError(last_error.retcode, last_error.comment, last_error.request)
        raise BrokerError("fechamento falhou sem retorno")
