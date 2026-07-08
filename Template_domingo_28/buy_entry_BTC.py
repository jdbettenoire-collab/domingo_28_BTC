from __future__ import annotations

from pathlib import Path

import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parent
CSV_PATH = PROJECT_DIR / "data" / "BTC_2026-07-08_datos_15_minutos.csv"


def read_btc_data(csv_path: Path) -> pd.DataFrame:
    if not csv_path.exists():
        raise FileNotFoundError(f"No se ha encontrado el CSV: {csv_path}")

    df = pd.read_csv(csv_path)
    df.columns = df.columns.str.strip()

    if "RSI_value" not in df.columns:
        raise RuntimeError("El CSV no contiene la columna RSI_value. Ejecuta primero get_binance_data.py.")

    df["RSI_value"] = pd.to_numeric(df["RSI_value"], errors="coerce")
    df["bool"] = df["RSI_value"].lt(30).fillna(False)
    df.to_csv(csv_path, index=False)

    return df


def print_buy_entries(df: pd.DataFrame) -> None:
    buy_entries = df[df["RSI_value"] < 30].copy()

    if buy_entries.empty:
        print("No hay filas con RSI_value < 30.")
        return

    print("Filas con RSI_value < 30:")
    with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 220):
        print(buy_entries.to_string(index=False))


def main() -> None:
    df = read_btc_data(CSV_PATH)
    print_buy_entries(df)


if __name__ == "__main__":
    main()
