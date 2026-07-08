from __future__ import annotations

from pathlib import Path

import pandas as pd
from ta.momentum import RSIIndicator

from Config import valor_del_RSI


def add_rsi_to_csv(csv_path: Path, print_dataframe: bool = True) -> pd.DataFrame:
    df = pd.read_csv(csv_path)
    df.columns = df.columns.str.strip()
    df["close"] = pd.to_numeric(df["close"], errors="coerce")

    rsi_indicator = RSIIndicator(close=df["close"], window=valor_del_RSI)
    df["RSI_value"] = rsi_indicator.rsi().round(2)
    df["bool"] = df["RSI_value"].lt(30).fillna(False)

    df.to_csv(csv_path, index=False)

    if print_dataframe:
        print_rsi_dataframe(df)

    return df


def print_rsi_dataframe(df: pd.DataFrame) -> None:
    print_df = df[["open_time_utc", "close", "RSI_value"]].copy()
    print_df.rename(columns={"open_time_utc": "fecha"}, inplace=True)
    print_df["value"] = print_df["RSI_value"]
    print_df["RSI"] = print_df["RSI_value"]
    print_df = print_df[["fecha", "close", "value", "RSI"]]

    print(f"\nDataFrame con RSI({valor_del_RSI}):")
    with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 180):
        print(print_df.to_string(index=False))
