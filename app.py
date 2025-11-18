import os
from pathlib import Path
from time import time
from typing import Dict, List, Optional, Tuple

import requests
from flask import Flask, jsonify, send_from_directory

PORT_FILE = Path("port.txt")
CACHE_TTL = 30  # seconds

FINNHUB_URL = "https://finnhub.io/api/v1/quote"
FINNHUB_TOKEN = os.getenv("FINNHUB_API_KEY") or "d4dh2qhr01qovljppfi0d4dh2qhr01qovljppfig"

# 보유 주식 수 (티커별)
SHARES_HOLDING = {
    "SPYM": 31,
    "CVX": 10,
    "NVDA": 8,
    "UNH": 3,
    "KO": 18,
    "XLK": 0,  # 아직 미정
}

# 총 원금 (달러) - 입력한 총액
PRINCIPAL_AMOUNT = {
    "SPYM": 2443,
    "CVX": 1563,
    "NVDA": 1497,
    "UNH": 976,
    "KO": 1279,
    "XLK": 0,  # 아직 미정
}


app = Flask(__name__, static_folder="static", static_url_path="")

QUOTE_CACHE: Dict[str, Dict[str, Optional[float]]] = {}
CACHE_TIMESTAMP: float = 0.0


def parse_portfolio() -> List[Dict[str, str]]:
    if not PORT_FILE.exists():
        raise FileNotFoundError(f"포트폴리오 파일을 찾을 수 없습니다: {PORT_FILE}")

    rows: List[Dict[str, str]] = []
    with PORT_FILE.open(encoding="utf-8") as fp:
        for raw_line in fp:
            line = raw_line.strip()
            if not line or line.startswith("| -"):
                continue
            if not line.startswith("|"):
                continue
            cells = [cell.strip() for cell in line.split("|")[1:-1]]
            if not cells or cells[0].lower() == "name":
                continue
            try:
                amount = int(cells[2].replace(",", ""))
                percent = float(cells[3])
            except (IndexError, ValueError) as exc:
                raise ValueError(f"잘못된 데이터 행: {line}") from exc

            rows.append(
                {
                    "name": cells[0],
                    "ticker": cells[1].upper(),
                    "amount_krw": amount,
                    "percent": percent,
                }
            )
    return rows




def fetch_quotes(tickers: List[str]) -> Tuple[Dict[str, Dict[str, Optional[float]]], Optional[str]]:
    global QUOTE_CACHE, CACHE_TIMESTAMP

    if not tickers:
        return {}, None

    now = time()
    cache_valid = now - CACHE_TIMESTAMP < CACHE_TTL and QUOTE_CACHE
    if cache_valid and all(t in QUOTE_CACHE for t in tickers):
        return {t: QUOTE_CACHE[t] for t in tickers}, None

    fetched: Dict[str, Dict[str, Optional[float]]] = {}
    errors = []

    for ticker in tickers:
        params = {"symbol": ticker, "token": FINNHUB_TOKEN}
        try:
            response = requests.get(FINNHUB_URL, params=params, timeout=5)
            response.raise_for_status()
            payload = response.json()
            fetched[ticker] = {
                "price": payload.get("c"),
                "currency": "USD",
                "change": payload.get("d"),
                "changePercent": payload.get("dp"),
                "marketTime": payload.get("t"),
            }
        except requests.HTTPError as exc:
            errors.append(f"{ticker}: {exc}")
            if ticker in QUOTE_CACHE:
                fetched[ticker] = QUOTE_CACHE.get(ticker)
        except requests.RequestException as exc:
            errors.append(f"{ticker}: {exc}")
            if ticker in QUOTE_CACHE:
                fetched[ticker] = QUOTE_CACHE.get(ticker)

    if fetched:
        QUOTE_CACHE.update({k: v for k, v in fetched.items() if v})
        CACHE_TIMESTAMP = now

    result = {t: QUOTE_CACHE.get(t) for t in tickers if QUOTE_CACHE.get(t)}
    error_msg = "; ".join(errors) if errors else None
    return result, error_msg


@app.route("/")
def root() -> str:
    return send_from_directory(app.static_folder, "main.html")


@app.route("/stock")
def stock() -> str:
    return send_from_directory(app.static_folder, "stock.html")


@app.route("/cash")
def cash() -> str:
    return send_from_directory(app.static_folder, "cash.html")


@app.route("/deposit")
def deposit() -> str:
    return send_from_directory(app.static_folder, "deposit.html")


@app.route("/api/portfolio")
def portfolio_info():
    data = parse_portfolio()
    return jsonify({"items": data})


@app.route("/api/portfolio/live")
def portfolio_with_live_prices():
    base = parse_portfolio()
    tickers = [item["ticker"] for item in base]
    quotes, error = fetch_quotes(tickers)

    live_items = []
    total_principal = 0

    for entry in base:
        ticker = entry["ticker"]
        quote = quotes.get(ticker, {})
        shares = SHARES_HOLDING.get(ticker, 0)
        principal = PRINCIPAL_AMOUNT.get(ticker, 0)
        
        live_items.append(
            {
                **entry,
                "shares": shares,
                "price": quote.get("price"),
                "currency": quote.get("currency", "USD"),
                "change": quote.get("change"),
                "changePercent": quote.get("changePercent"),
                "marketTime": quote.get("marketTime"),
                "principal": principal,
            }
        )
        
        total_principal += principal

    response_payload = {
        "items": live_items,
        "total_amount": total_principal,
    }
    if error:
        response_payload["error"] = error
    return jsonify(response_payload)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)

