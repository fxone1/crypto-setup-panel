from fastapi import FastAPI, Request, Form
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
import requests

app = FastAPI()
templates = Jinja2Templates(directory="templates")


# -----------------------------
# BYBIT VERİ ÇEKME (GÜVENLİ)
# -----------------------------
def get_bybit_klines(symbol="BTCUSDT", interval="60", limit=50):

    interval_map = {
        "60": "1h",
        "5": "5m"
    }

    binance_interval = interval_map.get(interval, "1h")

    url = "https://api.binance.com/api/v3/klines"

    params = {
        "symbol": symbol,
        "interval": binance_interval,
        "limit": limit
    }

    try:
        response = requests.get(url, params=params, timeout=10)

        if response.status_code != 200:
            print("STATUS ERROR:", response.status_code)
            return None

        if not response.text:
            print("EMPTY RESPONSE")
            return None

        data = response.json()

        if not isinstance(data, list):
            print("FORMAT ERROR:", data)
            return None

        formatted = {
            "result": {
                "list": data[::-1]
            }
        }

        return formatted

    except Exception as e:
        print("API ERROR:", e)
        return None



# -----------------------------
# EMA HESAPLAMA
# -----------------------------

def ema(values, period):
    multiplier = 2 / (period + 1)
    ema_value = values[-1]

    for price in reversed(values[:-1]):
        ema_value = (price - ema_value) * multiplier + ema_value

    return ema_value


# -----------------------------
# ANALİZ MOTORU
# -----------------------------

def trading_brain(symbol, interval):

    data = get_bybit_klines(symbol=symbol, interval=interval, limit=50)

    if not data:
        return "API verisi alınamadı. Lütfen tekrar deneyin."

    klines = data["result"]["list"]

    closes = [float(k[4]) for k in klines]
    highs = [float(k[2]) for k in klines]
    volumes = [float(k[5]) for k in klines]

    score = 0

    # --- BREAKOUT (40 PUAN) ---
    last_close = closes[0]
    resistance = max(highs[1:21])
    breakout = last_close > resistance

    if breakout:
        score += 40

    # --- HACİM (30 PUAN) ---
    last_volume = volumes[0]
    average_volume = sum(volumes[1:21]) / 20
    volume_confirmation = last_volume > (average_volume * 1.2)

    if volume_confirmation:
        score += 30

    # --- EMA TREND (30 PUAN) ---
    ema20 = ema(closes[:50], 20)
    ema50 = ema(closes[:50], 50)

    trend_up = ema20 > ema50

    if trend_up:
        score += 30

    # --- SKOR DEĞERLENDİRME ---
    if score >= 70:
        setup_quality = "GÜÇLÜ SETUP"
    elif score >= 50:
        setup_quality = "ORTA SEVİYE"
    else:
        setup_quality = "ZAYIF"

    return f"""
    Coin: {symbol}
    Timeframe: {interval}

    Breakout: {breakout}
    Hacim Teyidi: {volume_confirmation}
    Trend (EMA20>EMA50): {trend_up}

    Toplam Skor: {score} / 100
    Değerlendirme: {setup_quality}
    """


# -----------------------------
# WEB ROUTES
# -----------------------------

@app.get("/", response_class=HTMLResponse)
async def read_form(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/", response_class=HTMLResponse)
async def handle_form(
    request: Request,
    symbol: str = Form(...),
    interval: str = Form(...)
):
    response_text = trading_brain(symbol, interval)

    return templates.TemplateResponse("index.html", {
        "request": request,
        "response": response_text
    })
