"""Cliente MCP minimo (HTTP) para o terminal MetaTrader 5.

Le a URL e o token do .mcp.json do projeto. O diagnostico CLI usa
somente consultas de leitura nos dois servidores locais.
"""
import argparse
import json
import pathlib
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _cfg(server="terminal"):
    cfg = json.loads((ROOT / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"][server]
    return cfg["url"], cfg["headers"]["Authorization"]


class MT5:
    def __init__(self, server="terminal", *, timeout=120):
        self.url, auth = _cfg(server)
        self.timeout = timeout
        self.headers = {
            "Authorization": auth,
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        self._id = 0
        r = self._post({
            "jsonrpc": "2.0", "id": self._next(), "method": "initialize",
            "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                       "clientInfo": {"name": "b3-canais", "version": "1"}},
        }, want_session=True)
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _next(self):
        self._id += 1
        return self._id

    def _post(self, body, want_session=False):
        req = urllib.request.Request(self.url, json.dumps(body).encode(), self.headers)
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            if want_session:
                sid = resp.headers.get("Mcp-Session-Id")
                if sid:
                    self.headers["Mcp-Session-Id"] = sid
            raw = resp.read().decode("utf-8", "replace")
        return json.loads(raw) if raw.strip() else None

    def call(self, name, **args):
        r = self._post({"jsonrpc": "2.0", "id": self._next(), "method": "tools/call",
                        "params": {"name": name, "arguments": args}})
        res = r.get("result", {})
        text = "".join(c.get("text", "") for c in res.get("content", []))
        if res.get("isError"):
            raise RuntimeError(f"{name}: {text}")
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text


def main():
    parser = argparse.ArgumentParser(description="Diagnostico dos MCPs locais do MT5")
    parser.add_argument("server", nargs="?", default="all", choices=("all", "terminal", "metaeditor"))
    server = parser.parse_args().server
    failed = False
    for name in ("terminal", "metaeditor") if server == "all" else (server,):
        try:
            client = MT5(name, timeout=5)
            if name == "terminal":
                account = client.call("get_trading_account_info")
                if account["account"]["server"] != "GenialInvestimentos-PRD":
                    raise ValueError("Servidor de corretora inesperado")
                print("terminal: OK (GenialInvestimentos-PRD)")
            else:
                info = client.call("get_time_information")
                if not info:
                    raise ValueError("Resposta de leitura vazia")
                print("metaeditor: OK")
        except urllib.error.HTTPError as exc:
            print(f"{name}: HTTP {exc.code}")
            failed = True
        except (OSError, KeyError, TypeError, ValueError, RuntimeError) as exc:
            print(f"{name}: falha de conexao ou leitura ({type(exc).__name__})")
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
