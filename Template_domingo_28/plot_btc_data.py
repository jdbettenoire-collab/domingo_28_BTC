from __future__ import annotations

import csv
import html
import json
import statistics
import webbrowser
from datetime import datetime
from pathlib import Path

from indicadores.rsi_indicator import add_rsi_to_csv


PROJECT_DIR = Path(__file__).resolve().parent
CSV_PATH = PROJECT_DIR / "data" / "BTC_2026-07-08_datos_15_minutos.csv"
CHARTS_DIR = PROJECT_DIR / "charts"
OUTPUT_HTML = CHARTS_DIR / "BTC_2026-07-08_datos_15_minutos_chart.html"


def title_from_csv_name(csv_path: Path) -> str:
    return csv_path.stem.replace("_", " ")


def read_btc_csv(csv_path: Path) -> list[dict[str, str | float]]:
    if not csv_path.exists():
        raise FileNotFoundError(f"No se ha encontrado el CSV: {csv_path}")

    rows: list[dict[str, str | float]] = []
    with csv_path.open("r", newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        for row in reader:
            row = {key.strip(): value for key, value in row.items() if key}
            rows.append(
                {
                    "time": row["open_time_utc"],
                    "close": float(row["close"]),
                    "volume": float(row["volume"]),
                    "rsi": float(row["RSI_value"]) if row.get("RSI_value") else 0.0,
                }
            )

    if not rows:
        raise RuntimeError(f"El CSV no contiene datos: {csv_path}")

    return rows


def format_axis_datetime(value: str) -> str:
    parsed = datetime.fromisoformat(value)
    return parsed.strftime("%d/%m %H:%M")


def build_svg_path(values: list[float], width: int, height: int, padding: int) -> tuple[str, list[float]]:
    min_price = min(values)
    max_price = max(values)
    price_range = max_price - min_price or 1
    usable_width = width - (padding * 2)
    usable_height = height - (padding * 2)

    points: list[str] = []
    y_points: list[float] = []
    for index, value in enumerate(values):
        x = padding + (index / (len(values) - 1 or 1)) * usable_width
        y = padding + ((max_price - value) / price_range) * usable_height
        points.append(f"{x:.2f},{y:.2f}")
        y_points.append(y)

    return " ".join(points), y_points


def build_rsi_path(rows: list[dict[str, str | float]], width: int, height: int, padding: int) -> str:
    usable_width = width - (padding * 2)
    usable_height = height - (padding * 2)
    path_parts: list[str] = []
    drawing = False

    for index, row in enumerate(rows):
        rsi_value = float(row["rsi"])
        if rsi_value <= 0:
            drawing = False
            continue

        x = padding + (index / (len(rows) - 1 or 1)) * usable_width
        y = padding + ((100 - rsi_value) / 100) * usable_height
        command = "L" if drawing else "M"
        path_parts.append(f"{command} {x:.2f} {y:.2f}")
        drawing = True

    return " ".join(path_parts)


def get_buy_signal_indexes(rows: list[dict[str, str | float]], cooldown_rows: int = 20) -> list[int]:
    signal_indexes: list[int] = []
    next_allowed_index = 0

    for index, row in enumerate(rows):
        if index < next_allowed_index:
            continue

        rsi_value = float(row["rsi"])
        if 0 < rsi_value < 30:
            signal_indexes.append(index)
            next_allowed_index = index + cooldown_rows + 1

    return signal_indexes


def build_html(rows: list[dict[str, str | float]], title: str) -> str:
    width = 1200
    height = 560
    rsi_height = 260
    padding = 64

    closes = [float(row["close"]) for row in rows]
    volumes = [float(row["volume"]) for row in rows]
    rsi_values = [float(row["rsi"]) for row in rows if float(row["rsi"]) > 0]
    points, y_points = build_svg_path(closes, width, height, padding)
    rsi_path = build_rsi_path(rows, width, rsi_height, padding)
    buy_signal_indexes = get_buy_signal_indexes(rows)

    min_price = min(closes)
    max_price = max(closes)
    last_price = closes[-1]
    average_price = statistics.mean(closes)
    last_rsi = rsi_values[-1] if rsi_values else 0.0
    start_label = format_axis_datetime(str(rows[0]["time"]))
    end_label = format_axis_datetime(str(rows[-1]["time"]))
    title_text = title.title()

    y_grid = []
    for step in range(5):
        y = padding + step * ((height - padding * 2) / 4)
        price = max_price - step * ((max_price - min_price) / 4)
        y_grid.append((y, price))

    grid_markup = "\n".join(
        f"""
        <line class="grid-line" x1="{padding}" y1="{y:.2f}" x2="{width - padding}" y2="{y:.2f}" />
        <text class="axis-label" x="{padding - 14}" y="{y + 5:.2f}" text-anchor="end">${price:,.2f}</text>
        """
        for y, price in y_grid
    )

    rsi_grid_markup = "\n".join(
        f"""
        <line class="grid-line" x1="{padding}" y1="{padding + ((100 - value) / 100) * (rsi_height - padding * 2):.2f}" x2="{width - padding}" y2="{padding + ((100 - value) / 100) * (rsi_height - padding * 2):.2f}" />
        <text class="axis-label" x="{padding - 14}" y="{padding + ((100 - value) / 100) * (rsi_height - padding * 2) + 5:.2f}" text-anchor="end">{value}</text>
        """
        for value in [70, 50, 30]
    )

    marker_markup = "\n".join(
        f"""
        <polygon
          class="buy-marker"
          points="{padding + (index / (len(rows) - 1 or 1)) * (width - padding * 2):.2f},{max(padding + 8, y_points[index] - 22):.2f} {padding + (index / (len(rows) - 1 or 1)) * (width - padding * 2) - 10:.2f},{max(padding + 8, y_points[index] - 4):.2f} {padding + (index / (len(rows) - 1 or 1)) * (width - padding * 2) + 10:.2f},{max(padding + 8, y_points[index] - 4):.2f}"
        >
          <title>Compra: RSI {float(rows[index]["rsi"]):.2f} - {html.escape(format_axis_datetime(str(rows[index]["time"])))}</title>
        </polygon>
        """
        for index in buy_signal_indexes
    )

    tooltip_data = [
        {
            "time": format_axis_datetime(str(row["time"])),
            "close": round(float(row["close"]), 2),
            "volume": round(float(row["volume"]), 4),
            "rsi": round(float(row["rsi"]), 2),
        }
        for row in rows
    ]

    return f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title_text)}</title>
  <style>
    :root {{
      color-scheme: light;
      --bg: #f7fafc;
      --panel: #ffffff;
      --ink: #172033;
      --muted: #65758b;
      --grid: #dde6ef;
      --line: #1f9d8a;
      --line-soft: #9ce3d8;
      --accent: #f2b84b;
      --shadow: 0 18px 48px rgba(31, 45, 61, 0.10);
    }}

    * {{
      box-sizing: border-box;
    }}

    body {{
      margin: 0;
      min-height: 100vh;
      font-family: Arial, Helvetica, sans-serif;
      color: var(--ink);
      background: var(--bg);
    }}

    main {{
      width: min(1180px, calc(100vw - 32px));
      margin: 32px auto;
    }}

    header {{
      display: flex;
      align-items: end;
      justify-content: space-between;
      gap: 24px;
      margin-bottom: 18px;
    }}

    h1 {{
      margin: 0;
      font-size: clamp(28px, 4vw, 48px);
      line-height: 1.05;
      font-weight: 800;
      letter-spacing: 0;
    }}

    .subtitle {{
      margin: 10px 0 0;
      color: var(--muted);
      font-size: 15px;
    }}

    .stats {{
      display: grid;
      grid-template-columns: repeat(3, minmax(120px, 1fr));
      gap: 10px;
      min-width: min(440px, 100%);
    }}

    .stat {{
      padding: 12px 14px;
      background: var(--panel);
      border: 1px solid #e8eef4;
      border-radius: 8px;
      box-shadow: 0 8px 24px rgba(31, 45, 61, 0.06);
    }}

    .stat span {{
      display: block;
      color: var(--muted);
      font-size: 12px;
      margin-bottom: 6px;
    }}

    .stat strong {{
      font-size: 18px;
    }}

    .chart-shell {{
      position: relative;
      overflow: hidden;
      background: var(--panel);
      border: 1px solid #e3ebf2;
      border-radius: 8px;
      box-shadow: var(--shadow);
    }}

    .subplot-shell {{
      margin-top: 14px;
    }}

    svg {{
      display: block;
      width: 100%;
      height: auto;
    }}

    .grid-line {{
      stroke: var(--grid);
      stroke-width: 1;
    }}

    .axis-line {{
      stroke: #c8d5e1;
      stroke-width: 1.5;
    }}

    .axis-label {{
      fill: var(--muted);
      font-size: 13px;
    }}

    .price-line {{
      fill: none;
      stroke: var(--line);
      stroke-width: 3.5;
      stroke-linecap: round;
      stroke-linejoin: round;
    }}

    .price-glow {{
      fill: none;
      stroke: var(--line-soft);
      stroke-width: 11;
      stroke-linecap: round;
      stroke-linejoin: round;
      opacity: 0.32;
    }}

    .rsi-line {{
      fill: none;
      stroke: #5f6fdf;
      stroke-width: 2.8;
      stroke-linecap: round;
      stroke-linejoin: round;
    }}

    .rsi-level {{
      fill: var(--muted);
      font-size: 13px;
      font-weight: 700;
    }}

    .cursor-line {{
      display: none;
      stroke: var(--accent);
      stroke-width: 1.5;
      stroke-dasharray: 5 5;
    }}

    .buy-marker {{
      fill: #18a558;
      stroke: #0b7a3b;
      stroke-width: 2;
      filter: drop-shadow(0 4px 6px rgba(11, 122, 59, 0.22));
    }}

    .tooltip {{
      position: absolute;
      display: none;
      min-width: 174px;
      padding: 10px 12px;
      border-radius: 8px;
      background: #ffffff;
      border: 1px solid #dbe6f0;
      box-shadow: 0 12px 34px rgba(31, 45, 61, 0.18);
      pointer-events: none;
      font-size: 13px;
    }}

    .tooltip strong {{
      display: block;
      margin-bottom: 5px;
      font-size: 14px;
    }}

    .tooltip span {{
      display: block;
      color: var(--muted);
      margin-top: 3px;
    }}

    @media (max-width: 860px) {{
      header {{
        align-items: stretch;
        flex-direction: column;
      }}

      .stats {{
        grid-template-columns: 1fr;
        min-width: 0;
      }}
    }}
  </style>
</head>
<body>
  <main>
    <header>
      <div>
        <h1>{html.escape(title_text)}</h1>
        <p class="subtitle">Precio de cierre BTCUSDT en velas de 15 minutos · {html.escape(start_label)} - {html.escape(end_label)}</p>
      </div>
      <section class="stats" aria-label="Resumen">
        <div class="stat"><span>Último cierre</span><strong>${last_price:,.2f}</strong></div>
        <div class="stat"><span>Máximo</span><strong>${max_price:,.2f}</strong></div>
        <div class="stat"><span>Media</span><strong>${average_price:,.2f}</strong></div>
        <div class="stat"><span>RSI</span><strong>{last_rsi:,.2f}</strong></div>
      </section>
    </header>

    <section class="chart-shell" id="chartShell">
      <svg id="chart" viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(title_text)}">
        <rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff" />
        {grid_markup}
        <line class="axis-line" x1="{padding}" y1="{height - padding}" x2="{width - padding}" y2="{height - padding}" />
        <line class="axis-line" x1="{padding}" y1="{padding}" x2="{padding}" y2="{height - padding}" />
        <text class="axis-label" x="{padding}" y="{height - 24}" text-anchor="start">{html.escape(start_label)}</text>
        <text class="axis-label" x="{width - padding}" y="{height - 24}" text-anchor="end">{html.escape(end_label)}</text>
        <polyline class="price-glow" points="{points}" />
        <polyline class="price-line" points="{points}" />
        {marker_markup}
        <line id="cursorLine" class="cursor-line" x1="{padding}" y1="{padding}" x2="{padding}" y2="{height - padding}" />
      </svg>
      <div class="tooltip" id="tooltip"></div>
    </section>

    <section class="chart-shell subplot-shell" aria-label="RSI">
      <svg viewBox="0 0 {width} {rsi_height}" role="img" aria-label="RSI value">
        <rect x="0" y="0" width="{width}" height="{rsi_height}" fill="#ffffff" />
        <text class="rsi-level" x="{padding}" y="30">RSI value</text>
        {rsi_grid_markup}
        <line class="axis-line" x1="{padding}" y1="{rsi_height - padding}" x2="{width - padding}" y2="{rsi_height - padding}" />
        <line class="axis-line" x1="{padding}" y1="{padding}" x2="{padding}" y2="{rsi_height - padding}" />
        <text class="axis-label" x="{padding}" y="{rsi_height - 24}" text-anchor="start">{html.escape(start_label)}</text>
        <text class="axis-label" x="{width - padding}" y="{rsi_height - 24}" text-anchor="end">{html.escape(end_label)}</text>
        <path class="rsi-line" d="{rsi_path}" />
      </svg>
    </section>
  </main>

  <script>
    const data = {json.dumps(tooltip_data)};
    const yPoints = {json.dumps([round(y, 2) for y in y_points])};
    const chartShell = document.getElementById("chartShell");
    const chart = document.getElementById("chart");
    const tooltip = document.getElementById("tooltip");
    const cursorLine = document.getElementById("cursorLine");
    const padding = {padding};
    const viewWidth = {width};
    const plotWidth = {width - padding * 2};

    chartShell.addEventListener("mousemove", (event) => {{
      const rect = chart.getBoundingClientRect();
      const xInSvg = ((event.clientX - rect.left) / rect.width) * viewWidth;
      const ratio = Math.min(1, Math.max(0, (xInSvg - padding) / plotWidth));
      const index = Math.round(ratio * (data.length - 1));
      const item = data[index];
      const x = padding + ratio * plotWidth;

      cursorLine.style.display = "block";
      cursorLine.setAttribute("x1", x);
      cursorLine.setAttribute("x2", x);
      tooltip.style.display = "block";
      tooltip.innerHTML = `<strong>${{item.time}}</strong><span>Cierre: $${{item.close.toLocaleString("en-US", {{minimumFractionDigits: 2}})}}</span><span>Volumen: ${{item.volume.toLocaleString("en-US", {{maximumFractionDigits: 4}})}} BTC</span><span>RSI: ${{item.rsi.toLocaleString("en-US", {{minimumFractionDigits: 2, maximumFractionDigits: 2}})}}</span>`;

      const shellRect = chartShell.getBoundingClientRect();
      const left = Math.min(shellRect.width - 190, Math.max(12, event.clientX - shellRect.left + 14));
      const top = Math.min(shellRect.height - 86, Math.max(12, (yPoints[index] / {height}) * shellRect.height - 42));
      tooltip.style.left = `${{left}}px`;
      tooltip.style.top = `${{top}}px`;
    }});

    chartShell.addEventListener("mouseleave", () => {{
      cursorLine.style.display = "none";
      tooltip.style.display = "none";
    }});
  </script>
</body>
</html>
"""


def open_in_chrome(html_path: Path) -> None:
    file_url = html_path.resolve().as_uri()
    chrome_paths = [
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    ]

    for chrome_path in chrome_paths:
        if chrome_path.exists():
            webbrowser.register("chrome", None, webbrowser.BackgroundBrowser(str(chrome_path)))
            webbrowser.get("chrome").open_new_tab(file_url)
            return

    webbrowser.open_new_tab(file_url)


def main() -> None:
    add_rsi_to_csv(CSV_PATH)
    rows = read_btc_csv(CSV_PATH)
    title = title_from_csv_name(CSV_PATH)

    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_HTML.write_text(build_html(rows, title), encoding="utf-8")

    print(f"Grafico creado en: {OUTPUT_HTML}")
    open_in_chrome(OUTPUT_HTML)


if __name__ == "__main__":
    main()
