from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from indicadores.rsi_indicator import add_rsi_to_csv


BASE_URL = "https://api.binance.com"
SYMBOL = "BTCUSDT"
INTERVAL = "15m"
LIMIT = 1000

PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "data"


def get_json(endpoint: str, params: dict[str, str | int] | None = None) -> object:
    query = f"?{urlencode(params)}" if params else ""
    request = Request(
        f"{BASE_URL}{endpoint}{query}",
        headers={"User-Agent": "python-binance-data-downloader/1.0"},
    )

    with urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def get_binance_server_date() -> str:
    server_time = get_json("/api/v3/time")
    if not isinstance(server_time, dict) or "serverTime" not in server_time:
        raise RuntimeError(f"Respuesta inesperada de Binance: {server_time}")

    timestamp_ms = int(server_time["serverTime"])
    return datetime.fromtimestamp(timestamp_ms / 1000, tz=timezone.utc).date().isoformat()


def download_klines() -> list[list[object]]:
    klines = get_json(
        "/api/v3/klines",
        {
            "symbol": SYMBOL,
            "interval": INTERVAL,
            "limit": LIMIT,
        },
    )

    if not isinstance(klines, list):
        raise RuntimeError(f"Respuesta inesperada de Binance: {klines}")

    return klines


def format_timestamp(timestamp_ms: int) -> str:
    return datetime.fromtimestamp(timestamp_ms / 1000, tz=timezone.utc).isoformat()


def save_klines(klines: list[list[object]], server_date: str) -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    output_path = DATA_DIR / f"BTC_{server_date}_datos_15_minutos.csv"

    headers = [
        "open_time_utc",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "close_time_utc",
        "quote_asset_volume",
        "number_of_trades",
        "taker_buy_base_asset_volume",
        "taker_buy_quote_asset_volume",
    ]

    with output_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(headers)

        for kline in klines:
            writer.writerow(
                [
                    format_timestamp(int(kline[0])),
                    kline[1],
                    kline[2],
                    kline[3],
                    kline[4],
                    kline[5],
                    format_timestamp(int(kline[6])),
                    kline[7],
                    kline[8],
                    kline[9],
                    kline[10],
                ]
            )

    return output_path


def main() -> None:
    server_date = get_binance_server_date()
    klines = download_klines()
    output_path = save_klines(klines, server_date)
    add_rsi_to_csv(output_path)

    print(f"Descargadas {len(klines)} velas de {SYMBOL} en temporalidad {INTERVAL}.")
    print(f"Archivo guardado con columna RSI_value en: {output_path}")


if __name__ == "__main__":
    main()
