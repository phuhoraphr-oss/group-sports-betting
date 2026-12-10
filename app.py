import base64
from datetime import datetime, timedelta
import hashlib
import hmac
import html
import math
import os
from pathlib import Path
import re
import threading
import time
import uuid
from zoneinfo import ZoneInfo

from football_api import canonical_team_name, fetch_apifootball_events, sync_football_scores_to_matches
from google.oauth2.service_account import Credentials
import gspread
from gspread.exceptions import APIError
import pandas as pd
import requests
from settlement_helper import build_slip_backup_status_map, resolve_slip_outcome
import streamlit as st

st.set_page_config(
    page_title="Sports Match Board",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
        [data-testid="stSidebar"] {
            display: none;
        }
        [data-testid="collapsedControl"] {
            display: none;
        }

        .stApp {
            background-color: #CBE5F8;
            color: #0f172a;
        }
        .stApp p, .stApp span, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp div {
            color: #0f172a;
        }
        [data-testid="stExpander"],
[data-testid="stExpander"] details,
[data-testid="stExpander"] summary,
[data-testid="stExpanderDetails"] {
    background-color: #E3F2FD !important;
    border: 1px solid #90CAF9 !important;
    color: #0f172a !important;
}

[data-testid="stExpander"] summary:hover {
    background-color: #D2E9FC !important;
}

        div[data-testid="stDialog"] > div > div {
            width: 72vw !important;
            max-width: 560px !important;
            background-color: #ffffff !important;
            color: #0f172a !important;
            border: 1px solid #cbd5e1 !important;
            border-radius: 14px !important;
        }
        div[data-testid="stDialog"] p,
        div[data-testid="stDialog"] span,
        div[data-testid="stDialog"] div,
        div[data-testid="stDialog"] strong,
        div[data-testid="stDialog"] h1,
        div[data-testid="stDialog"] h2,
        div[data-testid="stDialog"] h3 {
            color: #0f172a !important;
        }

        .receipt-summary-card {
            background-color: #ffffff;
            border: 1px solid #cbd5e1;
            border-radius: 10px;
            padding: 0.65rem 0.75rem;
            margin-top: 0.35rem;
            margin-bottom: 0.65rem;
        }
        .receipt-meta-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 0.5rem;
            font-size: 0.88rem;
            padding: 0.24rem 0;
            border-bottom: 1px solid #f1f5f9;
            color: #0f172a;
        }
        .receipt-meta-row:last-child {
            border-bottom: none;
        }
        .receipt-meta-label {
            font-weight: 700;
            color: #334155;
        }
        .receipt-meta-val {
            font-weight: 700;
            color: #0f172a;
            text-align: right;
        }
        .receipt-section-title {
            font-size: 0.88rem;
            font-weight: 700;
            color: #0f172a;
            margin-bottom: 0.3rem;
        }
        .receipt-list-box {
            background-color: #ffffff;
            border: 1px solid #cbd5e1;
            border-radius: 8px;
            padding: 0.5rem 0.65rem;
            margin-bottom: 0.75rem;
        }
        .receipt-pick-row {
            font-size: 0.77rem;
            line-height: 1.42;
            padding: 0.2rem 0;
            border-bottom: 1px dashed #e2e8f0;
            color: #0f172a;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .receipt-pick-row:last-child {
            border-bottom: none;
        }

        .credit-plain-text {
            font-size: 1.04rem;
            font-weight: 700;
            color: #0f172a !important;
            background-color: #ffffff;
            border: 1px solid #cbd5e1;
            border-radius: 10px;
            padding: 0.45rem 0.8rem;
            margin-bottom: 0.7rem;
        }

        .cycle-summary-box {
            background-color: #ffffff;
            border: 1px solid #cbd5e1;
            border-left: 4px solid #0284c7;
            border-radius: 10px;
            padding: 0.6rem 0.8rem;
            margin-bottom: 0.65rem;
            font-size: 0.88rem;
        }

        .bonus-log-box {
            background-color: #ffffff;
            border: 1px solid #cbd5e1;
            border-left: 4px solid #16a34a;
            border-radius: 10px;
            padding: 0.6rem 0.8rem;
            margin-top: 0.5rem;
            margin-bottom: 0.65rem;
            font-size: 0.88rem;
        }

        .brand-header {
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            text-align: center;
            padding: 0.7rem 0.5rem 0.9rem 0.5rem;
            margin-bottom: 0.65rem;
            background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
            border: 1px solid #cbd5e1;
            border-top: 4px solid #0284c7;
            border-radius: 12px;
            box-shadow: 0 2px 6px rgba(15, 23, 42, 0.05);
        }
        .brand-logo-box {
            width: 54px;
            height: 54px;
            border-radius: 16px;
            background: #e0f2fe;
            border: 1px solid #7dd3fc;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.7rem;
            margin-bottom: 0.45rem;
        }
        .login-logo-box {
            width: 78px;
            height: 78px;
            border-radius: 50%;
            background: #e0f2fe;
            border: 2px solid #7dd3fc;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.8rem;
            overflow: hidden;
            margin-bottom: 0.45rem;
        }
        .brand-title {
            font-size: 1.25rem;
            font-weight: 700;
            letter-spacing: 0.2px;
            color: #0f172a !important;
            margin: 0;
        }

        div[data-testid="stExpander"] {
            background-color: #ffffff;
            border: 1px solid #cbd5e1;
            border-radius: 10px;
            margin-bottom: 0.6rem;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
        }
        div[data-testid="stExpander"] summary {
            background-color: #ffffff;
            color: #0f172a !important;
            font-weight: 700;
            border-radius: 10px;
        }

        .market-group-title {
            font-size: 0.8rem;
            font-weight: 700;
            color: #475569 !important;
            margin: 0.4rem 0 0.25rem 0;
        }

        .match-card {
            background-color: #ffffff;
            border: 1px solid #cbd5e1;
            border-left: 4px solid #0284c7;
            border-radius: 10px;
            padding: 0.65rem 0.8rem;
            margin-top: 0.25rem;
            margin-bottom: 0.45rem;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        }
        .match-card-locked {
            border-left-color: #94a3b8;
            background-color: #f8fafc;
        }
        .match-top-meta {
            display: flex;
            justify-content: flex-end;
            align-items: center;
            font-size: 0.78rem;
            color: #64748b !important;
            margin-bottom: 0.3rem;
        }
        .match-teams-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 0.5rem;
            font-weight: 700;
            font-size: 0.96rem;
        }
        .team-home {
            flex: 1;
            text-align: left;
            color: #0f172a !important;
        }
        .match-center-time {
            padding: 0.18rem 0.55rem;
            border-radius: 999px;
            background-color: #e0f2fe;
            color: #0369a1 !important;
            font-size: 0.78rem;
            font-weight: 700;
            white-space: nowrap;
        }
        .team-away {
            flex: 1;
            text-align: right;
            color: #0f172a !important;
        }

        .match-end-divider {
            display: block;
            width: 100%;
            height: 4px;
            background-color: #334155;
            border: none;
            border-radius: 999px;
            margin: 1.05rem 0 1.15rem 0;
        }

        .slip-box {
            background-color: #ffffff;
            border: 1px solid #cbd5e1;
            border-top: 4px solid #eab308;
            border-radius: 12px;
            padding: 0.85rem;
            margin-bottom: 0.75rem;
            box-shadow: 0 2px 6px rgba(15, 23, 42, 0.05);
        }
        .slip-item-card {
            background-color: #f8fafc;
            border: 1px solid #cbd5e1;
            border-radius: 8px;
            padding: 0.5rem 0.65rem;
            margin-bottom: 0.45rem;
            font-size: 0.85rem;
            color: #0f172a !important;
        }

        div.stButton > button {
            background-color: #ffffff !important;
            color: #0f172a !important;
            border: 1px solid #cbd5e1 !important;
            font-size: 0.9rem;
            font-weight: 600;
            padding: 0.42rem 0.6rem;
            border-radius: 8px;
            min-height: 2.45rem;
            transition: none;
        }
        div.stButton > button:hover {
            background-color: #e2e8f0 !important;
            border-color: #94a3b8 !important;
            color: #0f172a !important;
        }

        div.stButton > button[kind="primary"] {
            background-color: #fde047 !important;
            border: 2px solid #ca8a04 !important;
            color: #0f172a !important;
            font-weight: 700 !important;
        }
        div.stButton > button[kind="primary"]:hover {
            background-color: #facc15 !important;
            border-color: #a16207 !important;
            color: #0f172a !important;
        }

        .slips-table-wrap {
            width: 100%;
            overflow-x: auto;
            -webkit-overflow-scrolling: touch;
            background-color: #ffffff;
            border: 1px solid #cbd5e1;
            border-radius: 8px;
            margin-top: 0.25rem;
        }
        table.slips-table {
            width: 100%;
            border-collapse: collapse;
            font-size: 0.85rem;
            color: #0f172a;
        }
        table.slips-table th {
            background-color: #e2e8f0;
            color: #0f172a;
            font-weight: 700;
            text-align: left;
            padding: 8px 10px;
            border-bottom: 1px solid #cbd5e1;
            white-space: nowrap;
        }
        table.slips-table td {
            padding: 8px 10px;
            border-bottom: 1px solid #e2e8f0;
            vertical-align: top;
            color: #0f172a;
        }
        table.slips-table tr:last-child td {
            border-bottom: none;
        }
        table.slips-table td.picks-cell {
            white-space: pre-line;
            word-break: break-word;
            min-width: 300px;
            max-width: 760px;
            line-height: 1.58;
        }
        table.slips-table td.nowrap-cell {
            white-space: nowrap;
        }

        @media (max-width: 768px) {
            div[data-testid="stDialog"] > div > div {
                width: 78vw !important;
                max-width: 78vw !important;
            }
            .receipt-meta-row {
                font-size: 0.8rem;
            }
            .receipt-pick-row {
                font-size: 0.72rem;
            }
            .block-container {
                padding-top: 1rem !important;
                padding-left: 0.7rem !important;
                padding-right: 0.7rem !important;
                padding-bottom: 2rem !important;
            }
            .match-teams-row {
                font-size: 0.9rem;
            }
            div.stButton > button {
                font-size: 0.86rem;
                padding: 0.45rem 0.4rem;
                min-height: 2.55rem;
            }
        }
       .stButton > button {
  background-color: #ffffff !important;
  color: #0f4c81 !important;
  border: 1.5px solid #38bdf8 !important;
  border-radius: 10px !important;
  font-weight: 600 !important;
}

.stButton > button:hover {
  background-color: #e0f2fe !important;
  border-color: #0284c7 !important;
  color: #0c4a6e !important;
}

[data-testid="stExpander"] {
  background-color: #ffffff !important;
  border: 1px solid #bae6fd !important;
  border-radius: 10px !important;
}

[data-testid="stExpander"] summary {
  color: #0f4c81 !important;
  font-weight: 600 !important;
}

.market-group-title {
  color: #0f4c81 !important;
  border-left: 4px solid #0284c7 !important;
  padding-left: 10px !important;
  font-weight: 700 !important;
} 
    </style>
    """,
    unsafe_allow_html=True,
)

SHEET_NAME = "group-sports-betting"
CREDENTIALS_FILE = "credentials.json"
MATCHES_CSV_FILE = Path(__file__).parent / "matches.csv"
LOGIN_DOG_IMAGE_FILE = Path(__file__).parent / "login_dogs.jpg"
DEFAULT_CREDITS = 100
PLAYER_HISTORY_RETENTION_DAYS = 7
MONTHLY_STATS_DAYS = 30
SESSION_TTL_SECONDS = 2 * 60 * 60
DEFAULT_AUTH_SECRET = "sports-match-board-fixed-secret-2026"

API_KEY = ""
BASE_URL = "https://apiv3.apifootball.com/"

WIDE_GAP = "\u00A0\u00A0\u00A0\u00A0"
_SHEET_IO_LOCK = threading.Lock()
TZ_TH = ZoneInfo("Asia/Bangkok")

MATCH_COLUMNS = [
    "match_id",
    "league",
    "time",
    "home_code",
    "home_team",
    "home_odds",
    "handicap",
    "away_odds",
    "away_team",
    "away_code",
    "over_code",
    "over_odds",
    "total_line",
    "under_odds",
    "under_code",
    "result",
]

USER_COLUMNS = [
    "username",
    "display_name",
    "pin",
    "base_credits",
    "role",
    "settled_payout",
    "debt_deducted",
    "cycle_start_ts",
]

BET_COLUMNS = [
    "timestamp",
    "player_name",
    "match_id",
    "choice",
    "stake",
    "match_title",
    "settled_result",
]

CREDIT_LOG_COLUMNS = [
    "timestamp",
    "target_username",
    "target_display_name",
    "action_type",
    "amount",
    "old_base_credits",
    "new_base_credits",
    "admin_name",
    "note",
]

TEAM_ALIASES = {
    "เอฟเวอร์ตัน": ["everton"],
    "ลิเวอร์พูล": ["liverpool"],
    "อาร์เซนอล": ["arsenal"],
    "อาร์เซน่อล": ["arsenal"],
    "แมนเชสเตอร์ ซิตี้": ["manchester city", "man city"],
    "แมนฯ ซิตี้": ["manchester city", "man city"],
    "แมนเชสเตอร์ ยูไนเต็ด": ["manchester united", "man utd", "man united"],
    "แมนเชสเตอร์ยูไนเต็ด": ["manchester united", "man utd", "man united"],
    "เชลซี": ["chelsea"],
    "คริสตัล พาเลซ": ["crystal palace"],
    "คริสตัลพาเลซ": ["crystal palace"],
    "สเปอร์ส": ["tottenham", "tottenham hotspur"],
    "ท็อตแนม ฮ็อทสเปอร์": ["tottenham", "tottenham hotspur"],
    "ท็อตแนมฮ็อทสเปอร์": ["tottenham", "tottenham hotspur"],
    "ฟูแล่ม": ["fulham"],
    "เซบีย่า": ["sevilla"],
    "เกตาเฟ่": ["getafe"],
    "มาลาก้า CF": ["malaga", "málaga"],
    "บาเลนเซีย": ["valencia"],
    "เรอัลซาราโกซา": ["real zaragoza", "zaragoza"],
    "บูร์โกส CF": ["burgos", "burgos cf"],
    "โอซาซูน่า": ["osasuna"],
    "ยูเวนตุส": ["juventus"],
    "ซาสซูโอโล่": ["sassuolo"],
    "ริเยก้า": ["rijeka", "hnk rijeka"],
    "ดินาโม ซาเกร็บ": ["dinamo zagreb", "gnk dinamo zagreb"],
    "เอ็มเมน": ["emmen", "fc emmen"],
    "อูเทร็คท์": ["utrecht", "fc utrecht"],
    "อาแจ็กซ์": ["ajax", "afc ajax"],
    "เดน บอสช์": ["den bosch", "fc den bosch"],
    "ลิงบี้": ["lyngby", "lyngby bk"],
    "นอร์ดเจลแลนด์": ["nordsjaelland", "fc nordsjaelland"],
    "นิวคาสเซิล": ["newcastle", "newcastle united"],
    "แอสตัน วิลล่า": ["aston villa"],
    "ซันเดอร์แลนด์": ["sunderland"],
    "บอร์นมัธ": ["bournemouth", "afc bournemouth"],
    "ไบรท์ตัน": ["brighton", "brighton & hove albion"],
    "เบรนท์ฟอร์ด": ["brentford"],
    "ลีดส์ ยูไนเต็ด": ["leeds united", "leeds"],
    "น็อตติงแฮม ฟอเรสต์": ["nottingham forest", "nottm forest"],
    "เวสต์แฮม": ["west ham", "west ham united"],
    "เรอัล มาดริด": ["real madrid"],
    "บาร์เซโลน่า": ["barcelona", "fc barcelona"],
    "แอตเลติโก้ มาดริด": ["atletico madrid", "atlético madrid"],
    "อินเตอร์ มิลาน": ["inter", "internazionale"],
    "เอซี มิลาน": ["ac milan", "milan"],
    "นาโปลี": ["napoli"],
    "เปแอสเช": ["psg", "paris saint-germain", "paris sg"],
}

COMMON_CLUB_STOPWORDS = {
    "fc",
    "afc",
    "cf",
    "sc",
    "ac",
    "as",
    "us",
    "ss",
    "cd",
    "ud",
    "sd",
    "fk",
    "sk",
    "bk",
    "if",
    "ik",
    "rb",
    "vfl",
    "ue",
    "ce",
    "rc",
    "rcd",
    "ad",
    "united",
    "utd",
    "city",
    "town",
    "rovers",
    "wanderers",
    "athletic",
    "atletico",
    "albion",
    "hotspur",
    "real",
    "inter",
    "club",
    "de",
    "del",
    "la",
    "las",
    "los",
    "el",
    "y",
    "ทีม",
    "สโมสร",
}


def _now_th(now_dt=None):
  if now_dt is None:
    return datetime.now(TZ_TH)
  if getattr(now_dt, "tzinfo", None) is None:
    return now_dt.replace(tzinfo=TZ_TH)
  return now_dt.astimezone(TZ_TH)


def call_with_retry(func, retries=3, base_delay=0.6):
  last_exc = None
  for attempt in range(retries):
    try:
      return func()
    except APIError as exc:
      last_exc = exc
      status_code = getattr(getattr(exc, "response", None), "status_code", None)
      err_text = str(exc)
      is_transient = (
          status_code in (429, 500, 502, 503, 504)
          or "[503]" in err_text
          or "[429]" in err_text
      )
      if not is_transient or attempt == retries - 1:
        raise
      time.sleep(base_delay * (2**attempt))
  raise last_exc


def get_login_logo_html():
  if LOGIN_DOG_IMAGE_FILE.exists():
    b64_data = base64.b64encode(LOGIN_DOG_IMAGE_FILE.read_bytes()).decode(
        "utf-8"
    )
    return (
        f'<img src="data:image/jpeg;base64,{b64_data}" '
        'alt="login avatar" '
        'style="width:100%;height:100%;object-fit:cover;border-radius:50%;" />'
    )
  return "🐶"


def get_auth_signing_key():
  try:
    if "app_secret" in st.secrets and str(st.secrets["app_secret"]).strip():
      return str(st.secrets["app_secret"]).strip().encode("utf-8")
  except Exception:
    pass
  return DEFAULT_AUTH_SECRET.encode("utf-8")


def build_auth_token(username, exp_timestamp):
  payload = f"{username}:{int(exp_timestamp)}"
  sig = hmac.new(
      get_auth_signing_key(), payload.encode("utf-8"), hashlib.sha256
  ).hexdigest()
  return f"{username}|{int(exp_timestamp)}|{sig}"


def parse_and_verify_auth_token(token_str):
  raw = str(token_str or "").strip()
  parts = raw.split("|")
  if len(parts) != 3:
    return None
  uname, exp_str, sig = parts
  if not uname or not sig:
    return None
  try:
    exp_ts = int(exp_str)
  except ValueError:
    return None
  if time.time() > exp_ts:
    return None
  payload = f"{uname}:{exp_ts}"
  expected_sig = hmac.new(
      get_auth_signing_key(), payload.encode("utf-8"), hashlib.sha256
  ).hexdigest()
  if not hmac.compare_digest(sig, expected_sig):
    return None
  return uname, exp_ts


def persist_login_query_param(username, exp_timestamp):
  clear_login_query_param()


def clear_login_query_param():
  try:
    if "auth" in st.query_params:
      del st.query_params["auth"]
  except Exception:
    pass


def norm_key(val):
  return re.sub(r"\s+", " ", str(val or "").strip()).lower()


def strip_stars_and_spaces(text_val):
  cleaned = re.sub(r"\*+", "", str(text_val or ""))
  return re.sub(r"\s+", " ", cleaned).strip()


def clean_price_tag(val):
  text = str(val).strip()
  if not text:
    return ""
  text = re.sub(r"\s*(?:-10|-5|ขาว)\s*$", "", text, flags=re.IGNORECASE).strip()
  return re.sub(r"\s+", " ", text).strip()


def clean_choice_display(choice_text):
  text = re.sub(r"^(?:\[[^\]]+\]\s*)+", "", str(choice_text)).strip()
  text = re.sub(r"\*+", "", text)
  text = text.replace("\u00A0", " ")
  return re.sub(r"\s+", " ", text).strip()


def format_choice_with_water(choice_text):
  cleaned = clean_choice_display(choice_text)
  if not cleaned:
    return ""
  if re.search(r"\bน้ำ\b", cleaned) or "น้ำ " in cleaned:
    return re.sub(r"\s*น้ำ\s*", "  น้ำ ", cleaned).strip()
  m = re.match(r"^(.*?)\s+([+-]?\d+(?:\.\d+)?)$", cleaned)
  if m:
    left_side = m.group(1).strip()
    odds_val = m.group(2).strip()
    return f"{left_side}  น้ำ {odds_val}"
  return cleaned


def parse_stake_number(val):
  if val is None or isinstance(val, bool):
    return 0.0
  if isinstance(val, (int, float)):
    num = float(val)
    return num if num >= 0 else 0.0
  text = str(val).replace(",", "").strip()
  if not text:
    return 0.0
  m = re.search(r"([+-]?\d+(?:\.\d+)?)", text)
  if not m:
    return 0.0
  try:
    num = float(m.group(1))
    return num if num >= 0 else 0.0
  except ValueError:
    return 0.0


def parse_timestamp_dt(ts_val):
  s = str(ts_val or "").strip()
  if not s:
    return None
  for fmt in (
      "%Y-%m-%d %H:%M:%S",
      "%Y-%m-%d %H:%M",
      "%d/%m/%Y %H:%M:%S",
      "%d/%m/%Y %H:%M",
      "%Y-%m-%d",
  ):
    try:
      return datetime.strptime(s, fmt)
    except ValueError:
      continue
  return None


def parse_line_number(line_str):
  s = str(line_str or "").strip()
  if not s:
    return None
  slash_m = re.match(r"^([+-]?\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)$", s)
  if slash_m:
    first_val = float(slash_m.group(1))
    second_val = float(slash_m.group(2))
    sign = -1.0 if first_val < 0 else 1.0
    return (abs(first_val) + sign * abs(second_val)) / 2.0
  num_m = re.search(r"([+-]?\d+(?:\.\d+)?)", s)
  if num_m:
    return float(num_m.group(1))
  return None


def format_line_signed(line_val, force_opposite_sign=False):
  raw = strip_stars_and_spaces(line_val)
  if not raw:
    return ""
  num_match = re.search(r"^([+-]?\d+(?:\.\d+)?)$", raw)
  if not num_match:
    return raw
  num = float(num_match.group(1))
  if force_opposite_sign:
    num = -num
  if abs(num) < 1e-9:
    return "0.0"
  sign_str = "+" if num > 0 else "-"
  val_abs = abs(num)
  frac = val_abs % 1
  if abs(frac - 0.25) < 1e-6 or abs(frac - 0.75) < 1e-6:
    return f"{sign_str}{val_abs:.2f}"
  return f"{sign_str}{val_abs:.1f}"


def format_line_unsigned(line_val):
  raw = strip_stars_and_spaces(line_val)
  if not raw:
    return ""
  num_match = re.search(r"^([+-]?\d+(?:\.\d+)?)$", raw)
  if not num_match:
    return raw
  num = abs(float(num_match.group(1)))
  frac = num % 1
  if abs(frac - 0.25) < 1e-6 or abs(frac - 0.75) < 1e-6:
    return f"{num:.2f}"
  return f"{num:.1f}".rstrip("0").rstrip(".")


def format_odds_clean(odds_val):
  text = strip_stars_and_spaces(odds_val)
  if not text:
    return ""
  try:
    num = float(text)
    return f"{num:.1f}"
  except ValueError:
    return text


def build_spaced_button_text(prefix_label, line_str, odds_str):
  left_part = prefix_label
  if line_str:
    left_part = f"{prefix_label} {line_str}"
  if odds_str:
    return f"{left_part}{WIDE_GAP}{odds_str}"
  return left_part


def parse_deadline(time_val, now_dt=None):
  text = str(time_val or "").strip()
  if not text:
    return None

  ref_now = _now_th(now_dt)

  # 1. กรณีมีวันที่ระบุมาด้วย (เช่น 2026-12-10 00:45 หรือ 10/12/2026 03:00)
  date_formats = [
      "%Y-%m-%d %H:%M:%S",
      "%Y-%m-%d %H:%M",
      "%d/%m/%Y %H:%M:%S",
      "%d/%m/%Y %H:%M",
      "%m/%d/%Y %H:%M:%S",
      "%m/%d/%Y %H:%M",
  ]
  for fmt in date_formats:
    try:
      parsed_dt = datetime.strptime(text, fmt)
      return parsed_dt.replace(tzinfo=TZ_TH)
    except ValueError:
      continue

  for d_only_fmt in ["%Y-%m-%d", "%d/%m/%Y"]:
    try:
      parsed_d = datetime.strptime(text, d_only_fmt).date()
      return datetime.combine(parsed_d, datetime.min.time(), tzinfo=TZ_TH)
    except ValueError:
      continue

  # 2. กรณีระบุแค่เวลา HH:MM หรือ HH:MM:SS (ไม่มีวันที่)
  for hm_fmt in ["%H:%M:%S", "%H:%M"]:
    try:
      parsed_hm = datetime.strptime(text, hm_fmt).time()
      target_date = ref_now.date()

      # ถ้าเป็นเวลาช่วงดึก/เช้ามืด (00:00 - 06:59) แต่ตอนนี้เป็นช่วงกลางวัน-ค่ำ (07:00 - 23:59)
      # ให้เป็นเวลาของเช้ามืดวันถัดไป (ยังไม่ถึงเวลาแข่ง)
      if parsed_hm.hour < 7 and ref_now.hour >= 7:
        target_date = target_date + timedelta(days=1)

      return datetime.combine(target_date, parsed_hm, tzinfo=TZ_TH)
    except ValueError:
      continue

  return None


def get_match_lock_status(match_time_str, result_str, now_dt=None, cutoff_minutes=0):
  res_clean = str(result_str or "").strip()
  if res_clean and res_clean not in ["-", "รอแข่ง", "รอผล"]:
    return True, "จบการแข่งแล้ว"

  now_th = _now_th(now_dt)
  deadline_dt = parse_deadline(match_time_str, now_dt=now_th)

  if deadline_dt is not None:
    deadline_th = _now_th(deadline_dt)
    effective_deadline = deadline_th - timedelta(minutes=cutoff_minutes)
    if now_th >= effective_deadline:
      return True, "หมดเวลาแทง"

  return False, ""


@st.dialog("เดิมพันสำเร็จ")
def show_bet_success_dialog(receipt):
  st.success("บันทึกการเดิมพันสำเร็จแล้วครับ")
  st.markdown(
      f"""
      <div class="receipt-summary-card">
          <div class="receipt-meta-row">
              <span class="receipt-meta-label">ผู้แทง</span>
              <span class="receipt-meta-val">{html.escape(str(receipt['player_name']))}</span>
          </div>
          <div class="receipt-meta-row">
              <span class="receipt-meta-label">รูปแบบ</span>
              <span class="receipt-meta-val">{html.escape(str(receipt['bet_type']))}</span>
          </div>
          <div class="receipt-meta-row">
              <span class="receipt-meta-label">จำนวนเครดิตคงเหลือ</span>
              <span class="receipt-meta-val">{float(receipt['remaining_credits']):,.2f} เครดิต</span>
          </div>
          <div class="receipt-meta-row">
              <span class="receipt-meta-label">จำนวนเครดิตที่ลง</span>
              <span class="receipt-meta-val">{int(receipt['stake']):,} เครดิต</span>
          </div>
          <div class="receipt-meta-row">
              <span class="receipt-meta-label">ยอดรับคาดการณ์</span>
              <span class="receipt-meta-val">{float(receipt['estimated_return']):,.2f} เครดิต</span>
          </div>
      </div>
      <div class="receipt-section-title">รายการที่เลือก</div>
      """,
      unsafe_allow_html=True,
  )

  rows_html = []
  for idx_num, line in enumerate(receipt["items"], start=1):
    rows_html.append(
        f'<div class="receipt-pick-row">{idx_num}.'
        f" {html.escape(str(line))}</div>"
    )

  st.markdown(
      f'<div class="receipt-list-box">{"".join(rows_html)}</div>',
      unsafe_allow_html=True,
  )

  if st.button("ตกลง", type="primary", use_container_width=True):
    st.session_state.bet_receipt_popup = None
    st.rerun()


@st.cache_resource(show_spinner=False)
def get_cached_spreadsheet():
  scopes = [
      "https://www.googleapis.com/auth/spreadsheets",
      "https://www.googleapis.com/auth/drive",
  ]
  if "gcp_service_account" in st.secrets:
    creds_info = dict(st.secrets["gcp_service_account"])
    creds = Credentials.from_service_account_info(creds_info, scopes=scopes)
  elif Path(CREDENTIALS_FILE).exists():
    creds = Credentials.from_service_account_file(
        CREDENTIALS_FILE, scopes=scopes
    )
  else:
    raise RuntimeError(
        "ไม่พบข้อมูล [gcp_service_account] ใน Streamlit Secrets และไม่พบไฟล์"
        " credentials.json"
    )

  client = gspread.authorize(creds)
  sh = call_with_retry(lambda: client.open(SHEET_NAME))

  try:
    users_ws = call_with_retry(lambda: sh.worksheet("users"))
  except gspread.WorksheetNotFound:
    users_ws = call_with_retry(
        lambda: sh.add_worksheet(title="users", rows=100, cols=10)
    )
    default_rows = [
        USER_COLUMNS,
        ["admin", "ผู้ดูแลระบบ", "9999", DEFAULT_CREDITS, "admin", 0, 0, ""],
    ]
    for i in range(1, 21):
      uid = f"user{i:02d}"
      pin = f"{i:02d}{i:02d}"
      default_rows.append(
          [uid, f"สมาชิก {i:02d}", pin, DEFAULT_CREDITS, "user", 0, 0, ""]
      )
    call_with_retry(
        lambda: users_ws.update(
            "A1", default_rows, value_input_option="USER_ENTERED"
        )
    )

  try:
    matches_ws = call_with_retry(lambda: sh.worksheet("matches"))
  except gspread.WorksheetNotFound:
    matches_ws = call_with_retry(
        lambda: sh.add_worksheet(title="matches", rows=200, cols=20)
    )
    call_with_retry(
        lambda: matches_ws.update(
            "A1", [MATCH_COLUMNS], value_input_option="USER_ENTERED"
        )
    )

  try:
    bets_ws = call_with_retry(lambda: sh.worksheet("bets"))
  except gspread.WorksheetNotFound:
    bets_ws = call_with_retry(
        lambda: sh.add_worksheet(title="bets", rows=1000, cols=10)
    )
    call_with_retry(
        lambda: bets_ws.update(
            "A1", [BET_COLUMNS], value_input_option="USER_ENTERED"
        )
    )

  try:
    credit_logs_ws = call_with_retry(lambda: sh.worksheet("credit_logs"))
  except gspread.WorksheetNotFound:
    credit_logs_ws = call_with_retry(
        lambda: sh.add_worksheet(title="credit_logs", rows=1000, cols=10)
    )
    call_with_retry(
        lambda: credit_logs_ws.update(
            "A1", [CREDIT_LOG_COLUMNS], value_input_option="USER_ENTERED"
        )
    )

  return sh, users_ws, matches_ws, bets_ws, credit_logs_ws


def get_worksheets_cached():
  _, users_ws, matches_ws, bets_ws, credit_logs_ws = get_cached_spreadsheet()
  return users_ws, matches_ws, bets_ws, credit_logs_ws


@st.cache_data(ttl=60, show_spinner=False)
def fetch_all_sheet_data(cache_buster=0, csv_mtime=0.0):
  _ = cache_buster, csv_mtime
  with _SHEET_IO_LOCK:
    users_ws, matches_ws, bets_ws, credit_logs_ws = get_worksheets_cached()

    u_records = call_with_retry(users_ws.get_all_records)
    if not u_records:
      df_u = pd.DataFrame(columns=USER_COLUMNS)
    else:
      df_u = pd.DataFrame(u_records)
      for col in USER_COLUMNS:
        if col not in df_u.columns:
          if col in ["settled_payout", "debt_deducted"]:
            df_u[col] = 0.0
          elif col == "cycle_start_ts":
            df_u[col] = ""
          else:
            df_u[col] = ""
      df_u["username"] = df_u["username"].astype(str).str.strip()
      df_u["display_name"] = df_u["display_name"].astype(str).str.strip()
      df_u["pin"] = df_u["pin"].astype(str).str.strip()
      df_u["base_credits"] = pd.to_numeric(
          df_u["base_credits"], errors="coerce"
      ).fillna(DEFAULT_CREDITS)
      df_u["role"] = df_u["role"].astype(str).str.strip().str.lower()
      df_u.loc[df_u["role"] == "", "role"] = "user"
      df_u["settled_payout"] = pd.to_numeric(
          df_u["settled_payout"], errors="coerce"
      ).fillna(0.0)
      df_u["debt_deducted"] = pd.to_numeric(
          df_u["debt_deducted"], errors="coerce"
      ).fillna(0.0)
      df_u["cycle_start_ts"] = df_u["cycle_start_ts"].astype(str).str.strip()

    b_records = call_with_retry(bets_ws.get_all_records)
    df_b = (
        pd.DataFrame(b_records)
        if b_records
        else pd.DataFrame(columns=BET_COLUMNS)
    )
    for col in BET_COLUMNS:
      if col not in df_b.columns:
        df_b[col] = ""

    try:
      l_records = call_with_retry(credit_logs_ws.get_all_records)
    except Exception:
      l_records = []
    df_l = (
        pd.DataFrame(l_records)
        if l_records
        else pd.DataFrame(columns=CREDIT_LOG_COLUMNS)
    )
    for col in CREDIT_LOG_COLUMNS:
      if col not in df_l.columns:
        df_l[col] = ""

    m_records = call_with_retry(matches_ws.get_all_records)
    if m_records:
      df_m = pd.DataFrame(m_records)
      df_m.columns = [str(c).strip() for c in df_m.columns]
      for col in MATCH_COLUMNS:
        if col not in df_m.columns:
          df_m[col] = ""
      df_m = df_m[MATCH_COLUMNS].fillna("")
      df_m = df_m[
          (df_m["home_team"].astype(str).str.strip() != "")
          | (df_m["away_team"].astype(str).str.strip() != "")
      ].reset_index(drop=True)
    elif MATCHES_CSV_FILE.exists():
      df_m = pd.read_csv(MATCHES_CSV_FILE, dtype=str).fillna("")
      df_m.columns = [str(c).strip() for c in df_m.columns]
      for col in MATCH_COLUMNS:
        if col not in df_m.columns:
          df_m[col] = ""
      df_m = df_m[MATCH_COLUMNS]
      df_m = df_m[
          (df_m["home_team"].astype(str).str.strip() != "")
          | (df_m["away_team"].astype(str).str.strip() != "")
      ].reset_index(drop=True)
    else:
      df_m = pd.DataFrame(columns=MATCH_COLUMNS)

  return df_u, df_b, df_m, df_l


def append_bets_rows_safe(rows_to_insert):
  with _SHEET_IO_LOCK:
    _, _, bets_ws, _ = get_worksheets_cached()
    call_with_retry(
        lambda: bets_ws.append_rows(
            rows_to_insert, value_input_option="USER_ENTERED"
        )
    )


def update_user_credit_with_log_safe(
    row_idx_in_sheet,
    target_username,
    target_display_name,
    action_type,
    amount_val,
    old_base_val,
    new_base_val,
    admin_name,
    note_text="",
):
  now_str = _now_th().strftime("%Y-%m-%d %H:%M:%S")
  log_row = [
      now_str,
      str(target_username).strip(),
      str(target_display_name).strip(),
      str(action_type).strip(),
      int(round(amount_val)),
      int(round(old_base_val)),
      int(round(new_base_val)),
      str(admin_name).strip(),
      str(note_text).strip(),
  ]
  with _SHEET_IO_LOCK:
    users_ws, _, _, credit_logs_ws = get_worksheets_cached()
    call_with_retry(
        lambda: users_ws.update_cell(
            row_idx_in_sheet, 4, int(round(new_base_val))
        )
    )
    call_with_retry(
        lambda: credit_logs_ws.append_rows(
            [log_row], value_input_option="USER_ENTERED"
        )
    )


def build_credit_log_display_df(
    df_logs, filter_username=None, filter_display_name=None, after_dt=None
):
  if df_logs is None or df_logs.empty:
    return pd.DataFrame(), 0.0

  df = df_logs.copy()
  for col in CREDIT_LOG_COLUMNS:
    if col not in df.columns:
      df[col] = ""

  df["ts_str"] = df["timestamp"].astype(str).str.strip()
  df["u_str"] = df["target_username"].astype(str).str.strip()
  df["d_str"] = df["target_display_name"].astype(str).str.strip()
  df["act_str"] = df["action_type"].astype(str).str.strip()
  df["amt_num"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)
  df["old_num"] = pd.to_numeric(df["old_base_credits"], errors="coerce").fillna(
      0.0
  )
  df["new_num"] = pd.to_numeric(df["new_base_credits"], errors="coerce").fillna(
      0.0
  )
  df["adm_str"] = df["admin_name"].astype(str).str.strip()
  df["note_str"] = df["note"].astype(str).str.strip()

  rows = []
  added_sum = 0.0

  for _, r in df.iterrows():
    if filter_username or filter_display_name:
      u_match = filter_username and (
          norm_key(r["u_str"]) == norm_key(filter_username)
      )
      d_match = filter_display_name and (
          norm_key(r["d_str"]) == norm_key(filter_display_name)
      )
      if not (u_match or d_match):
        continue

    r_dt = parse_timestamp_dt(r["ts_str"])
    in_cycle = True
    if after_dt is not None and r_dt is not None and r_dt < after_dt:
      in_cycle = False

    amt_val = float(r["amt_num"])
    is_add = ("บวก" in r["act_str"]) or ("เติม" in r["act_str"])
    if in_cycle and is_add:
      added_sum += amt_val

    amt_disp = (
        f"+{int(round(amt_val)):,}" if is_add else f"{int(round(amt_val)):,}"
    )
    rows.append({
        "เวลา": r["ts_str"],
        "username": r["u_str"],
        "ชื่อสมาชิก": r["d_str"],
        "ประเภทการทำรายการ": r["act_str"],
        "ยอดบวกเพิ่ม / กำหนด": amt_disp,
        "เครดิตตั้งต้นเดิม": f"{int(round(r['old_num'])):,}",
        "เครดิตตั้งต้นใหม่": f"{int(round(r['new_num'])):,}",
        "ผู้ทำรายการ": r["adm_str"],
        "หมายเหตุ": r["note_str"] or "-",
        "_in_cycle": in_cycle,
        "_is_add": is_add,
        "_amt_num": amt_val,
    })

  return pd.DataFrame(rows), round(added_sum, 2)


def get_csv_mtime():
  return MATCHES_CSV_FILE.stat().st_mtime if MATCHES_CSV_FILE.exists() else 0.0


def save_matches_everywhere(df_matches):
  clean_df = df_matches[MATCH_COLUMNS].fillna("")
  try:
    clean_df.to_csv(MATCHES_CSV_FILE, index=False, encoding="utf-8-sig")
  except OSError:
    pass
  rows_to_write = [MATCH_COLUMNS] + clean_df.values.tolist()
  with _SHEET_IO_LOCK:
    _, matches_ws, _, _ = get_worksheets_cached()
    call_with_retry(matches_ws.clear)
    call_with_retry(
        lambda: matches_ws.update(
            "A1", rows_to_write, value_input_option="USER_ENTERED"
        )
    )


def settle_selected_users_keep_history(
    selected_usernames,
    df_users_cur,
    df_bets_cur,
    df_matches_cur,
    deduct_debt_mode="auto_negative",
):
  target_set = {
      str(u).strip() for u in (selected_usernames or []) if str(u).strip()
  }
  if not target_set:
    return 0

  now_str = _now_th().strftime("%Y-%m-%d %H:%M:%S")
  cleared_count = 0

  rows_to_update = []
  for _, u_r in df_users_cur.iterrows():
    uname = str(u_r.get("username", "")).strip()
    disp = str(u_r.get("display_name", "")).strip() or uname
    pin = str(u_r.get("pin", "")).strip()
    base_c = parse_stake_number(u_r.get("base_credits", DEFAULT_CREDITS))
    role = str(u_r.get("role", "user")).strip() or "user"
    prev_settled = round(parse_stake_number(u_r.get("settled_payout", 0)), 2)
    prev_debt = round(parse_stake_number(u_r.get("debt_deducted", 0)), 2)
    cycle_start = str(u_r.get("cycle_start_ts", "")).strip()

    if uname in target_set:
      cycle_dt = parse_timestamp_dt(cycle_start)
      _, used_map, settled_map = build_grouped_bet_history(
          df_bets_cur, df_matches_cur, filter_player=None, after_dt=cycle_dt
      )
      p_k = norm_key(disp)
      u_k = norm_key(uname)
      used_val = float(used_map.get(p_k, used_map.get(u_k, 0.0)))
      settled_val = float(settled_map.get(p_k, settled_map.get(u_k, 0.0)))
      net_cycle = round(base_c - used_val + settled_val - prev_debt, 2)

      added_debt = 0.0
      if deduct_debt_mode == "auto_negative" and net_cycle < 0:
        added_debt = round(abs(net_cycle), 2)

      total_debt = round(prev_debt + added_debt, 2)
      rows_to_update.append([
          uname,
          disp,
          pin,
          int(round(base_c)),
          role,
          0,
          total_debt,
          now_str,
      ])
      cleared_count += 1
    else:
      rows_to_update.append([
          uname,
          disp,
          pin,
          int(round(base_c)),
          role,
          prev_settled,
          prev_debt,
          cycle_start,
      ])

  if rows_to_update:
    with _SHEET_IO_LOCK:
      users_ws, _, _, _ = get_worksheets_cached()
      call_with_retry(
          lambda: users_ws.update(
              f"A2:H{len(rows_to_update) + 1}",
              rows_to_update,
              value_input_option="USER_ENTERED",
          )
      )

  return cleared_count


def normalize_team_name(name):
  s = str(name or "").lower()
  s = s.replace("&", " and ")
  cleaned = re.sub(r"[^a-z0-9ก-๙\s]", " ", s).strip()
  return re.sub(r"\s+", " ", cleaned)


def core_team_name(name):
  norm = normalize_team_name(name)
  if not norm:
    return ""
  tokens = [
      t
      for t in norm.split(" ")
      if t and t not in COMMON_CLUB_STOPWORDS and not re.match(r"^\d{3,4}$", t)
  ]
  return " ".join(tokens).strip()


def team_matches_api(local_team, api_team):
  local_norm = normalize_team_name(local_team)
  api_norm = normalize_team_name(api_team)
  if not local_norm or not api_norm:
    return False
  if local_norm == api_norm or local_norm in api_norm or api_norm in local_norm:
    return True

  local_core = core_team_name(local_team)
  api_core = core_team_name(api_team)
  if local_core and api_core:
    if (
        local_core == api_core
        or local_core in api_core
        or api_core in local_core
    ):
      return True

  aliases = TEAM_ALIASES.get(str(local_team).strip(), [])
  for al in aliases:
    al_norm = normalize_team_name(al)
    al_core = core_team_name(al)
    if al_norm and (
        al_norm == api_norm or al_norm in api_norm or api_norm in al_norm
    ):
      return True
    if al_core and api_core and (
        al_core == api_core or al_core in api_core or api_core in al_core
    ):
      return True
  return False


def fetch_apifootball_scores(from_date_str, to_date_str):
  params = {
      "action": "get_events",
      "from": from_date_str,
      "to": to_date_str,
      "APIkey": API_KEY,
  }
  resp = requests.get(BASE_URL, params=params, timeout=20)
  resp.raise_for_status()
  data = resp.json()
  return data if isinstance(data, list) else []


def extract_odds_from_choice(choice_text):
  text = clean_choice_display(choice_text)
  m_water = re.search(r"น้ำ\s*([+-]?\d+(?:\.\d+)?)\s*$", text)
  if m_water:
    val = float(m_water.group(1))
    return val if val > 0 else 1.0
  text_no_slash_line = re.sub(
      r"(?:เจ้าบ้าน|ทีมเยือน|สูง|ต่ำ)\s+[+-]?\d+(?:\.\d+)?(?:/\d+(?:\.\d+)?)?",
      "",
      text,
  )
  matches = re.findall(r"([+-]?\d+(?:\.\d+)?)", text_no_slash_line)
  if matches:
    val = float(matches[-1])
    return val if val > 0 else 1.0
  return 1.0


def calc_leg_multiplier(odds_val, outcome_code):
  odds = float(odds_val)
  code = str(outcome_code).strip().upper()
  if code == "W":
    return odds
  if code == "HW":
    return 1.0 + 0.5 * (odds - 1.0)
  if code in ["D", "P"]:
    return 1.0
  if code == "HL":
    return 0.5
  if code == "L":
    return 0.0
  return odds


def evaluate_raw_result_string(raw_res, choice_text):
  res_str = str(raw_res or "").strip()
  odds = extract_odds_from_choice(choice_text)
  if not res_str or res_str == "-":
    return "PENDING", "รอผล", "", odds

  upper_res = res_str.upper()
  if upper_res in {
      "PENDING",
      "WAIT",
      "WAITING",
      "รอผล",
      "รอการแข่งขัน",
      "NONE",
      "NAN",
  }:
    return "PENDING", "รอผล", "", odds

  score_match = re.search(r"(\d+)\s*[-:]\s*(\d+)", res_str)
  score_str = (
      f"{int(score_match.group(1))}-{int(score_match.group(2))}"
      if score_match
      else ""
  )

  if upper_res in ["W", "WIN", "ได้เต็ม", "เข้าเต็ม", "ชนะ"]:
    return "W", "ชนะ", score_str, calc_leg_multiplier(odds, "W")
  if upper_res in ["HW", "HALF_WIN", "ได้ครึ่ง", "เข้าครึ่ง", "ชนะครึ่ง"]:
    return "HW", "ชนะครึ่ง", score_str, calc_leg_multiplier(odds, "HW")
  if upper_res in ["D", "P", "PUSH", "DRAW", "เสมอ", "คืนทุน"]:
    return "D", "เสมอ", score_str, calc_leg_multiplier(odds, "D")
  if upper_res in ["HL", "HALF_LOSS", "เสียครึ่ง", "แพ้ครึ่ง"]:
    return "HL", "เสียครึ่ง", score_str, calc_leg_multiplier(odds, "HL")
  if upper_res in ["L", "LOSS", "เสีย", "เสียเต็ม", "ผิด", "แพ้"]:
    return "L", "แพ้", score_str, calc_leg_multiplier(odds, "L")

  if score_match:
    h_goals = int(score_match.group(1))
    a_goals = int(score_match.group(2))
    clean_choice = clean_choice_display(choice_text)

    hc_m = re.match(
        r"^(เจ้าบ้าน|ทีมเยือน)\s+([+-]?\d+(?:\.\d+)?(?:/\d+(?:\.\d+)?)?)",
        clean_choice,
    )
    if hc_m:
      side = hc_m.group(1)
      raw_line = hc_m.group(2).strip()
      slash_m = re.match(
          r"^([+-]?\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)$", raw_line
      )
      if slash_m:
        v1 = float(slash_m.group(1))
        v2_abs = abs(float(slash_m.group(2)))
        sign = -1.0 if v1 < 0 else 1.0
        v2 = sign * v2_abs
        parts = []
        for sub_v in (v1, v2):
          adj = (
              (h_goals - a_goals + sub_v)
              if side == "เจ้าบ้าน"
              else (a_goals - h_goals + sub_v)
          )
          if adj > 0.05:
            parts.append("W")
          elif abs(adj) <= 0.05:
            parts.append("D")
          else:
            parts.append("L")

        if parts == ["W", "D"] or parts == ["D", "W"]:
          return "HW", "ชนะครึ่ง", score_str, calc_leg_multiplier(odds, "HW")
        if parts == ["W", "W"]:
          return "W", "ชนะ", score_str, calc_leg_multiplier(odds, "W")
        if parts == ["D", "D"]:
          return "D", "เสมอ", score_str, calc_leg_multiplier(odds, "D")
        if parts == ["L", "D"] or parts == ["D", "L"]:
          return "HL", "เสียครึ่ง", score_str, calc_leg_multiplier(odds, "HL")
        if parts == ["L", "L"]:
          return "L", "แพ้", score_str, calc_leg_multiplier(odds, "L")

      hcap_num = parse_line_number(raw_line)
      if hcap_num is not None:
        adj_diff = (
            (h_goals - a_goals + hcap_num)
            if side == "เจ้าบ้าน"
            else (a_goals - h_goals + hcap_num)
        )
        if adj_diff >= 0.5:
          return "W", "ชนะ", score_str, calc_leg_multiplier(odds, "W")
        if abs(adj_diff - 0.25) < 1e-6:
          return "HW", "ชนะครึ่ง", score_str, calc_leg_multiplier(odds, "HW")
        if abs(adj_diff) < 1e-6:
          return "D", "เสมอ", score_str, calc_leg_multiplier(odds, "D")
        if abs(adj_diff + 0.25) < 1e-6:
          return "HL", "เสียครึ่ง", score_str, calc_leg_multiplier(odds, "HL")
        return "L", "แพ้", score_str, calc_leg_multiplier(odds, "L")

    ou_m = re.match(
        r"^(สูง|ต่ำ)\s+([+-]?\d+(?:\.\d+)?(?:/\d+(?:\.\d+)?)?)", clean_choice
    )
    if ou_m:
      side = ou_m.group(1)
      raw_line = ou_m.group(2).strip()
      slash_m = re.match(
          r"^([+-]?\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)$", raw_line
      )
      total_goals = h_goals + a_goals
      if slash_m:
        v1 = float(slash_m.group(1))
        v2 = float(slash_m.group(2))
        parts = []
        for sub_v in (v1, v2):
          diff = (
              (total_goals - sub_v) if side == "สูง" else (sub_v - total_goals)
          )
          if diff > 0.05:
            parts.append("W")
          elif abs(diff) <= 0.05:
            parts.append("D")
          else:
            parts.append("L")
        if parts == ["W", "D"] or parts == ["D", "W"]:
          return "HW", "ชนะครึ่ง", score_str, calc_leg_multiplier(odds, "HW")
        if parts == ["W", "W"]:
          return "W", "ชนะ", score_str, calc_leg_multiplier(odds, "W")
        if parts == ["D", "D"]:
          return "D", "เสมอ", score_str, calc_leg_multiplier(odds, "D")
        if parts == ["L", "D"] or parts == ["D", "L"]:
          return "HL", "เสียครึ่ง", score_str, calc_leg_multiplier(odds, "HL")
        if parts == ["L", "L"]:
          return "L", "แพ้", score_str, calc_leg_multiplier(odds, "L")

      line_num = parse_line_number(raw_line)
      if line_num is not None:
        diff = (
            (total_goals - line_num)
            if side == "สูง"
            else (line_num - total_goals)
        )
        if diff >= 0.5:
          return "W", "ชนะ", score_str, calc_leg_multiplier(odds, "W")
        if abs(diff - 0.25) < 1e-6:
          return "HW", "ชนะครึ่ง", score_str, calc_leg_multiplier(odds, "HW")
        if abs(diff) < 1e-6:
          return "D", "เสมอ", score_str, calc_leg_multiplier(odds, "D")
        if abs(diff + 0.25) < 1e-6:
          return "HL", "เสียครึ่ง", score_str, calc_leg_multiplier(odds, "HL")
        return "L", "แพ้", score_str, calc_leg_multiplier(odds, "L")

    if h_goals > a_goals:
      return "W", "ชนะ", score_str, calc_leg_multiplier(odds, "W")
    if h_goals < a_goals:
      return "L", "แพ้", score_str, calc_leg_multiplier(odds, "L")
    return "D", "เสมอ", score_str, calc_leg_multiplier(odds, "D")

  return "PENDING", "รอผล", score_str, odds


def toggle_match_pick(match_row_key, slot_name, payload, is_locked=False):
  if is_locked:
    st.session_state.selected_picks_by_match.pop(match_row_key, None)
    return
  current = st.session_state.selected_picks_by_match.get(match_row_key)
  if current and current.get("slot") == slot_name:
    del st.session_state.selected_picks_by_match[match_row_key]
  else:
    st.session_state.selected_picks_by_match[match_row_key] = {
        **payload,
        "slot": slot_name,
    }


def render_pick_cell(
    container,
    is_picked,
    btn_text,
    key,
    is_disabled,
    on_click_fn,
):
  if container.button(
      btn_text,
      key=key,
      type="primary" if is_picked else "secondary",
      disabled=is_disabled,
      use_container_width=True,
  ):
    on_click_fn()
    st.rerun()


def format_numbered_lines(pick_parts):
  return "\n".join(
      f"{idx}. {part}" for idx, part in enumerate(pick_parts, start=1)
  )


def format_stake_display(val):
  num = float(val)
  if abs(num - round(num)) < 0.01:
    return f"{int(round(num)):,}"
  return f"{num:,.2f}"


def build_grouped_bet_history(
    bets_df,
    matches_df,
    filter_player=None,
    after_dt=None,
    before_dt=None,
    within_days=None,
):
  if bets_df.empty or "player_name" not in bets_df.columns:
    return pd.DataFrame(), {}, {}

  match_lookup = {}
  if (
      matches_df is not None
      and not matches_df.empty
      and "match_id" in matches_df.columns
  ):
    for _, m_r in matches_df.iterrows():
      mid = _clean_match_id_safe(m_r.get("match_id", ""))
      if mid:
        match_lookup[mid] = m_r

  df = bets_df.copy()
  df["timestamp_str"] = df.get("timestamp", "").astype(str).str.strip()
  df["player_str"] = df["player_name"].astype(str).str.strip()
  df["match_id_str"] = df.get("match_id", "").apply(_clean_match_id_safe)
  df["choice_str"] = df.get("choice", "").astype(str).str.strip()
  df["saved_title_str"] = df.get("match_title", "").astype(str).str.strip()
  df["saved_res_str"] = df.get("settled_result", "").astype(str).str.strip()

  stake_col_name = None
  for col in df.columns:
    if str(col).strip().lower() == "stake":
      stake_col_name = col
      break
  if stake_col_name is not None:
    df["stake_num"] = df[stake_col_name].apply(parse_stake_number)
  else:
    df["stake_num"] = 0.0

  def extract_slip_key(row):
    c_str = row["choice_str"]
    slip_m = re.search(r"\[SLIP_([^\]]+)\]", c_str)
    if slip_m:
      return f"{norm_key(row['player_str'])}__{slip_m.group(1)}"
    if row["timestamp_str"]:
      return f"{norm_key(row['player_str'])}__{row['timestamp_str']}"
    return f"{norm_key(row['player_str'])}__row_{row.name}"

  df["slip_group"] = df.apply(extract_slip_key, axis=1)

  summary_rows = []
  used_credits_by_player = {}
  settled_payout_by_player = {}
  cutoff_days_dt = (
      _now_th().replace(tzinfo=None) - timedelta(days=int(within_days))
      if within_days is not None
      else None
  )

  for _, grp in df.groupby("slip_group", sort=False):
    player = grp["player_str"].iloc[0]
    p_key = norm_key(player)
    ts = grp["timestamp_str"].iloc[0]
    slip_dt = parse_timestamp_dt(ts)
    team_count = len(grp)

    stakes_list = [float(x) for x in grp["stake_num"].tolist()]
    non_zero_stakes = [x for x in stakes_list if x > 0]
    slip_stake = float(non_zero_stakes[0]) if non_zero_stakes else 0.0

    pick_parts = []
    initial_mult = 1.0
    actual_mult = 1.0
    any_pending = False
    any_full_loss = False
    any_half_win = False
    any_half_loss = False

    for _, item in grp.iterrows():
      mid = _clean_match_id_safe(item["match_id_str"])
      clean_choice = clean_choice_display(item["choice_str"])
      formatted_choice = format_choice_with_water(clean_choice)
      leg_odds = extract_odds_from_choice(clean_choice)
      initial_mult *= leg_odds

      saved_title = item["saved_title_str"]
      saved_res = item["saved_res_str"]

      m_row = match_lookup.get(mid)
      board_title = ""
      board_res = ""
      if m_row is not None:
        ht = strip_stars_and_spaces(m_row.get("home_team", ""))
        at = strip_stars_and_spaces(m_row.get("away_team", ""))
        if ht or at:
          board_title = f"{ht} vs {at}"
        board_res = str(m_row.get("result", "")).strip()

      if saved_res and saved_res != "-":
        effective_title = saved_title or board_title
        effective_res = saved_res
      else:
        effective_title = saved_title or board_title
        if saved_title and board_title and saved_title != board_title:
          effective_res = ""
        else:
          effective_res = board_res

      st_code, st_th, score_str, leg_mult = evaluate_raw_result_string(
          effective_res, clean_choice
      )
      label_prefix = (
          f"{effective_title} — {formatted_choice}"
          if effective_title
          else formatted_choice
      )
      score_tag = f" [สกอร์ {score_str}]" if score_str else ""

      if st_code == "PENDING":
        any_pending = True
        actual_mult *= leg_odds
        pick_parts.append(f"{label_prefix} [{st_th}]")
      else:
        if st_code == "L":
          any_full_loss = True
        if st_code == "HW":
          any_half_win = True
        if st_code == "HL":
          any_half_loss = True
        actual_mult *= leg_mult
        pick_parts.append(f"{label_prefix}{score_tag} ({st_th})")

    slip_type = (
        "เดี่ยว 1 คู่" if team_count == 1 else f"ชุด {team_count} คู่"
    )
    est_win = slip_stake * initial_mult

    slip_result_text, actual_payout_text, actual_payout_num, is_settled = (
        resolve_slip_outcome(
            any_full_loss=any_full_loss,
            any_pending=any_pending,
            any_half_win=any_half_win,
            any_half_loss=any_half_loss,
            slip_stake=slip_stake,
            actual_mult=actual_mult,
        )
    )

    in_window = True
    if after_dt is not None and slip_dt is not None and slip_dt < after_dt:
      in_window = False
    if before_dt is not None and slip_dt is not None and slip_dt >= before_dt:
      in_window = False
    if (
        cutoff_days_dt is not None
        and slip_dt is not None
        and slip_dt < cutoff_days_dt
    ):
      in_window = False

    if in_window:
      used_credits_by_player[p_key] = (
          used_credits_by_player.get(p_key, 0.0) + slip_stake
      )
      if is_settled:
        settled_payout_by_player[p_key] = (
            settled_payout_by_player.get(p_key, 0.0) + actual_payout_num
        )

    if filter_player and norm_key(player) != norm_key(filter_player):
      continue

    if not in_window:
      continue

    summary_rows.append({
        "เวลา": ts,
        "ผู้แทง": player,
        "รูปแบบ": slip_type,
        "รายการที่เลือกในชุด": format_numbered_lines(pick_parts),
        "ยอดแทง": format_stake_display(slip_stake),
        "ตัวคูณรวม": f"{initial_mult:.2f}",
        "ยอดรับถ้าเข้าหมด": f"{est_win:,.2f}",
        "สถานะผล": slip_result_text,
        "ยอดรับจริง": actual_payout_text,
        "_stake_num": slip_stake,
        "_payout_num": actual_payout_num if is_settled else 0.0,
        "_is_settled": is_settled,
    })

  return (
      pd.DataFrame(summary_rows),
      used_credits_by_player,
      settled_payout_by_player,
  )


def render_slips_dataframe(df_slips, page_size=None, key_prefix="slips"):
  df_view = df_slips.copy()

  if page_size and page_size > 0 and not df_view.empty:
    total_items = len(df_view)
    total_pages = max(1, math.ceil(total_items / page_size))
    page_key = f"{key_prefix}_page_select"

    if (
        page_key not in st.session_state
        or st.session_state[page_key] not in range(1, total_pages + 1)
    ):
      st.session_state[page_key] = 1

    st.markdown(
        """
        <style>
        div[data-testid="stSelectbox"]:has(div[aria-label*="เลือกหน้าประวัติบิล"]) {
            max-width: 170px !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    top_cols = st.columns([1.2, 2.8])
    with top_cols[0]:
      selected_page = st.selectbox(
          "เลือกหน้าประวัติบิล",
          options=list(range(1, total_pages + 1)),
          index=st.session_state[page_key] - 1,
          format_func=lambda p: f"หน้า {p}",
          key=page_key,
          label_visibility="collapsed",
      )
    with top_cols[1]:
      start_idx = (selected_page - 1) * page_size
      end_idx = start_idx + page_size
      st.markdown(
          f"<div style='padding-top:0.45rem; font-size:0.88rem; color:#475569;'>"
          f"หน้า <strong>{selected_page}</strong> / {total_pages} "
          f"(แสดง {start_idx + 1}-{min(end_idx, total_items)} จาก {total_items} รายการ)"
          f"</div>",
          unsafe_allow_html=True,
      )

    df_view = df_view.iloc[start_idx:end_idx]
  display_cols = [c for c in df_view.columns if not str(c).startswith("_")]
  ths = "".join(f"<th>{html.escape(str(c))}</th>" for c in display_cols)
  trs = []
  for _, row in df_view.iterrows():
    tds = []
    for c in display_cols:
      val_esc = html.escape(str(row.get(c, "")))
      if c == "รายการที่เลือกในชุด":
        tds.append(f'<td class="picks-cell">{val_esc}</td>')
      else:
        tds.append(f'<td class="nowrap-cell">{val_esc}</td>')
    trs.append(f"<tr>{''.join(tds)}</tr>")

  table_html = (
      '<div class="slips-table-wrap">'
      '<table class="slips-table">'
      f"<thead><tr>{ths}</tr></thead>"
      f"<tbody>{''.join(trs)}</tbody>"
      "</table>"
      "</div>"
  )
  st.markdown(table_html, unsafe_allow_html=True)


def _clean_match_id_safe(val) -> str:
  if val is None or pd.isna(val):
    return ""
  s = str(val).strip()
  if not s or s.lower() in {"nan", "none", "nat"}:
    return ""
  if s.endswith(".0"):
    s = s[:-2].strip()
  return s


def _is_valid_score_result(res_val: str) -> bool:
  s = str(res_val or "").strip()
  if not s or s in {"-", "รอผล", "pending", "none", "nan"}:
    return False
  return bool(re.match(r"^\d+\s*[-:]\s*\d+$", s))


def recalculate_users_from_matches(df_matches, df_bets, df_users):
  match_lookup = {}
  if (
      df_matches is not None
      and not df_matches.empty
      and "match_id" in df_matches.columns
  ):
    for _, m_r in df_matches.iterrows():
      mid = _clean_match_id_safe(m_r.get("match_id", ""))
      if mid:
        match_lookup[mid] = m_r

  updated_bets = df_bets.copy() if df_bets is not None else pd.DataFrame()
  if not updated_bets.empty:
    for col in BET_COLUMNS:
      if col not in updated_bets.columns:
        updated_bets[col] = ""
    for col in updated_bets.columns:
      if pd.api.types.is_integer_dtype(updated_bets[col]):
        updated_bets[col] = updated_bets[col].astype("object")
    if "match_id" in updated_bets.columns:
      updated_bets["match_id"] = (
          updated_bets["match_id"].apply(_clean_match_id_safe).astype("object")
      )

    df_grp_helper = updated_bets.copy()
    df_grp_helper["timestamp_str"] = (
        df_grp_helper.get("timestamp", "").astype(str).str.strip()
    )
    df_grp_helper["player_str"] = (
        df_grp_helper.get("player_name", "").astype(str).str.strip()
    )
    df_grp_helper["match_id_str"] = (
        df_grp_helper.get("match_id", "").apply(_clean_match_id_safe)
    )
    df_grp_helper["choice_str"] = (
        df_grp_helper.get("choice", "").astype(str).str.strip()
    )
    df_grp_helper["saved_title_str"] = (
        df_grp_helper.get("match_title", "").astype(str).str.strip()
    )
    df_grp_helper["saved_res_str"] = (
        df_grp_helper.get("settled_result", "").astype(str).str.strip()
    )
    stake_col_name = next(
        (c for c in df_grp_helper.columns if str(c).strip().lower() == "stake"),
        None,
    )
    df_grp_helper["stake_num"] = (
        df_grp_helper[stake_col_name].apply(parse_stake_number)
        if stake_col_name
        else 0.0
    )

    def _slip_key_for_sync(r):
      slip_m = re.search(r"\[SLIP_([^\]]+)\]", r["choice_str"])
      if slip_m:
        return f"{norm_key(r['player_str'])}__{slip_m.group(1)}"
      if r["timestamp_str"]:
        return f"{norm_key(r['player_str'])}__{r['timestamp_str']}"
      return f"{norm_key(r['player_str'])}__row_{r.name}"

    df_grp_helper["slip_group"] = df_grp_helper.apply(_slip_key_for_sync, axis=1)
    slip_status_map = build_slip_backup_status_map(
        df_grp_helper,
        evaluate_raw_result_string,
        match_lookup,
        strip_stars_and_spaces,
    )

    for b_idx, b_r in updated_bets.iterrows():
      mid = _clean_match_id_safe(b_r.get("match_id", ""))
      saved_title = str(b_r.get("match_title", "")).strip()
      m_row = match_lookup.get(mid)
      has_valid_match_score = False
      if m_row is not None:
        ht = strip_stars_and_spaces(m_row.get("home_team", ""))
        at = strip_stars_and_spaces(m_row.get("away_team", ""))
        board_title = f"{ht} vs {at}" if (ht or at) else ""
        board_res = str(m_row.get("result", "")).strip()
        if saved_title and board_title and saved_title != board_title:
          continue
        if not saved_title and board_title:
          updated_bets.at[b_idx, "match_title"] = board_title
        if _is_valid_score_result(board_res):
          updated_bets.at[b_idx, "settled_result"] = board_res
          has_valid_match_score = True

      g_key = _slip_key_for_sync(df_grp_helper.loc[b_idx])
      if (
          has_valid_match_score
          and g_key in slip_status_map
          and slip_status_map[g_key]
      ):
        updated_bets.at[b_idx, "settled_result"] = slip_status_map[g_key]

    rows_bets_write = (
        [BET_COLUMNS] + updated_bets[BET_COLUMNS].fillna("").values.tolist()
    )
    with _SHEET_IO_LOCK:
      _, _, bets_ws, _ = get_worksheets_cached()
      call_with_retry(bets_ws.clear)
      call_with_retry(
          lambda: bets_ws.update(
              "A1", rows_bets_write, value_input_option="USER_ENTERED"
          )
      )

  users_out_df = df_users.copy() if df_users is not None else pd.DataFrame()
  col6_updates = []
  if not users_out_df.empty:
    for u_idx, u_r in users_out_df.iterrows():
      u_disp = norm_key(u_r.get("display_name", ""))
      u_name = norm_key(u_r.get("username", ""))
      cycle_dt = parse_timestamp_dt(u_r.get("cycle_start_ts", ""))
      _, _, settled_cycle = build_grouped_bet_history(
          updated_bets, df_matches, filter_player=None, after_dt=cycle_dt
      )
      val_disp = settled_cycle.get(u_disp)
      val_user = settled_cycle.get(u_name)
      raw_settled = (
          val_disp
          if val_disp is not None
          else (val_user if val_user is not None else 0.0)
      )
      new_settled = round(float(raw_settled), 2)
      users_out_df.at[u_idx, "settled_payout"] = new_settled
      col6_updates.append([new_settled])

  if col6_updates:
    with _SHEET_IO_LOCK:
      users_ws, _, _, _ = get_worksheets_cached()
      call_with_retry(
          lambda: users_ws.update(
              f"F2:F{len(col6_updates) + 1}",
              col6_updates,
              value_input_option="USER_ENTERED",
          )
      )

  return users_out_df, updated_bets


def _get_apifootball_key() -> str:
  for sec_key in ("APIFOOTBALL_KEY", "apifootball_key"):
    try:
      if sec_key in st.secrets:
        val = st.secrets[sec_key]
        if str(val or "").strip():
          return str(val).strip()
    except Exception:
      pass
  try:
    if "gcp_service_account" in st.secrets:
      gcp_sec = st.secrets["gcp_service_account"]
      for sec_key in ("APIFOOTBALL_KEY", "apifootball_key"):
        if sec_key in gcp_sec and str(gcp_sec[sec_key] or "").strip():
          return str(gcp_sec[sec_key]).strip()
  except Exception:
    pass
  env_val = str(os.environ.get("APIFOOTBALL_KEY", "") or "").strip()
  if env_val:
    return env_val
  return str(globals().get("API_KEY", "") or "").strip()


def sync_scores_from_api(df_matches, df_bets, df_users, extra_days_pad=2):
  today = _now_th().date()
  from_str = (today - timedelta(days=extra_days_pad)).strftime("%Y-%m-%d")
  to_str = (today + timedelta(days=extra_days_pad)).strftime("%Y-%m-%d")

  parsed_dates = []
  if df_matches is not None and not df_matches.empty:
    for t_val in df_matches.get("time", []):
      dt_obj = parse_deadline(t_val)
      if dt_obj:
        parsed_dates.append(dt_obj.date())

  if parsed_dates:
    min_d = min(parsed_dates) - timedelta(days=extra_days_pad)
    max_d = max(parsed_dates) + timedelta(days=extra_days_pad)
    from_str = min(min_d, today - timedelta(days=extra_days_pad)).strftime(
        "%Y-%m-%d"
    )
    to_str = max(max_d, today + timedelta(days=extra_days_pad)).strftime(
        "%Y-%m-%d"
    )

  api_key = _get_apifootball_key()
  api_events = fetch_apifootball_events(
      api_key=api_key,
      from_date=from_str,
      to_date=to_str,
  )

  api_sample_labels = []
  api_canon_pairs = set()
  for ev in api_events:
    h_a = str(ev.get("match_hometeam_name", "")).strip()
    a_a = str(ev.get("match_awayteam_name", "")).strip()
    lg_a = str(ev.get("league_name", "")).strip()
    dt_a = str(ev.get("match_date", "")).strip()
    h_c = canonical_team_name(h_a)
    a_c = canonical_team_name(a_a)
    if h_c and a_c:
      api_canon_pairs.add((h_c, a_c))
    if h_a or a_a:
      api_sample_labels.append(
          f"{h_a} vs {a_a}"
          + (f" ({lg_a})" if lg_a else "")
          + (f" [{dt_a}]" if dt_a else "")
      )

  updated_df, matched_count = sync_football_scores_to_matches(
      df_matches=df_matches,
      api_key=api_key,
      from_date=from_str,
      to_date=to_str,
  )

  unmatched_teams = []
  if updated_df is not None and not updated_df.empty:
    updated_df = updated_df.copy()
    for col in updated_df.columns:
      if pd.api.types.is_integer_dtype(updated_df[col]):
        updated_df[col] = updated_df[col].astype("object")
    if "match_id" in updated_df.columns:
      updated_df["match_id"] = (
          updated_df["match_id"]
          .astype(str)
          .str.replace(r"\.0$", "", regex=True)
          .str.strip()
      )
      updated_df.loc[
          updated_df["match_id"].str.lower().isin(["", "nan", "none", "nat"]),
          "match_id",
      ] = ""

    for _, row in updated_df.iterrows():
      cur_res = str(row.get("result", "")).strip()
      if cur_res and cur_res != "-":
        continue
      h_raw = str(row.get("home_team", "")).strip()
      a_raw = str(row.get("away_team", "")).strip()
      h_c = canonical_team_name(h_raw)
      a_c = canonical_team_name(a_raw)
      if (h_c, a_c) not in api_canon_pairs and (h_raw or a_raw):
        unmatched_teams.append(f"{h_raw} vs {a_raw}")

  save_matches_everywhere(updated_df)
  users_out_df, updated_bets = recalculate_users_from_matches(
      updated_df, df_bets, df_users
  )
  return (
      updated_df,
      users_out_df,
      updated_bets,
      matched_count,
      len(api_events),
      from_str,
      to_str,
      unmatched_teams,
      api_sample_labels,
  )


try:
  if "data_cache_buster" not in st.session_state:
    st.session_state.data_cache_buster = 0
  if "logged_in_user" not in st.session_state:
    st.session_state.logged_in_user = None
  if "session_exp_ts" not in st.session_state:
    st.session_state.session_exp_ts = 0
  if "selected_picks_by_match" not in st.session_state:
    st.session_state.selected_picks_by_match = {}
  if "stake_credit_value" not in st.session_state:
    st.session_state.stake_credit_value = 50
  if "bet_receipt_popup" not in st.session_state:
    st.session_state.bet_receipt_popup = None
  if "last_api_debug" not in st.session_state:
    st.session_state.last_api_debug = None

  if (
      st.session_state.logged_in_user is not None
      and time.time() > float(st.session_state.get("session_exp_ts", 0))
  ):
    st.session_state.logged_in_user = None
    st.session_state.session_exp_ts = 0
    st.session_state.selected_picks_by_match = {}
    clear_login_query_param()

  token_param = st.query_params.get("auth")
  if token_param:
    clear_login_query_param()
  else:
    clear_login_query_param()

  df_users, df_bets, df_matches, df_credit_logs = fetch_all_sheet_data(
      st.session_state.data_cache_buster, get_csv_mtime()
  )

  if st.session_state.logged_in_user is not None and not df_users.empty:
    cur_uname = st.session_state.logged_in_user.get("username", "")
    matched_u = df_users[df_users["username"] == cur_uname]
    if not matched_u.empty:
      row_sync = matched_u.iloc[0]
      st.session_state.logged_in_user = {
          "username": row_sync["username"],
          "display_name": row_sync["display_name"] or row_sync["username"],
          "role": row_sync["role"],
          "base_credits": float(row_sync["base_credits"]),
      }

  if st.session_state.bet_receipt_popup is not None:
    show_bet_success_dialog(st.session_state.bet_receipt_popup)

  if st.session_state.logged_in_user is None:
    login_logo_html = get_login_logo_html()
    st.markdown(
        f"""
        <div class="brand-header">
            <div class="login-logo-box">{login_logo_html}</div>
            <div class="brand-title">เข้าสู่ระบบสมาชิก</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.form("login_form"):
      login_id = st.text_input("ชื่อผู้ใช้ (username) หรือชื่อที่แสดง")
      login_pin = st.text_input("รหัส PIN / รหัสผ่าน", type="password")
      login_submitted = st.form_submit_button(
          "เข้าสู่ระบบ", type="primary", use_container_width=True
      )

      if login_submitted:
        u_clean = login_id.strip()
        p_clean = login_pin.strip()
        matched = df_users[
            (
                (df_users["username"] == u_clean)
                | (df_users["display_name"] == u_clean)
            )
            & (df_users["pin"] == p_clean)
        ]
        if matched.empty:
          st.error("ชื่อผู้ใช้หรือรหัส PIN ไม่ถูกต้องครับ")
        else:
          row_u = matched.iloc[0]
          exp_ts = int(time.time()) + SESSION_TTL_SECONDS
          st.session_state.logged_in_user = {
              "username": row_u["username"],
              "display_name": row_u["display_name"] or row_u["username"],
              "role": row_u["role"],
              "base_credits": float(row_u["base_credits"]),
          }
          st.session_state.session_exp_ts = exp_ts
          st.session_state.selected_picks_by_match = {}
          persist_login_query_param(row_u["username"], exp_ts)
          st.rerun()
    st.stop()

  current_user = st.session_state.logged_in_user
  active_player_name = current_user["display_name"]
  active_player_key = norm_key(active_player_name)
  is_admin = current_user.get("role") == "admin"

  user_row_latest = df_users[df_users["username"] == current_user["username"]]
  my_cycle_dt = (
      parse_timestamp_dt(user_row_latest.iloc[0].get("cycle_start_ts", ""))
      if not user_row_latest.empty
      else None
  )
  my_debt_deducted = (
      float(user_row_latest.iloc[0].get("debt_deducted", 0.0))
      if not user_row_latest.empty
      else 0.0
  )

  _, my_cycle_used_map, my_cycle_settled_map = build_grouped_bet_history(
      df_bets, df_matches, filter_player=None, after_dt=my_cycle_dt
  )

  base_credits_current = (
      float(user_row_latest.iloc[0]["base_credits"])
      if not user_row_latest.empty
      else float(current_user.get("base_credits", DEFAULT_CREDITS))
  )
  settled_by_me = float(
      my_cycle_settled_map.get(
          active_player_key,
          my_cycle_settled_map.get(
              norm_key(current_user["username"]),
              float(user_row_latest.iloc[0]["settled_payout"])
              if not user_row_latest.empty
              else 0.0,
          ),
      )
  )
  used_by_me = float(
      my_cycle_used_map.get(
          active_player_key,
          my_cycle_used_map.get(norm_key(current_user["username"]), 0.0),
      )
  )
  remaining_credits_exact = (
      base_credits_current - used_by_me + settled_by_me - my_debt_deducted
  )
  remaining_credits = max(0.0, round(remaining_credits_exact, 2))
  remaining_credits_display = (
      f"{int(round(remaining_credits)):,}"
      if abs(remaining_credits - round(remaining_credits)) < 1e-6
      else f"{remaining_credits:,.2f}"
  )

  top_l, top_m, top_r = st.columns([4, 1, 1])
  top_l.markdown(f"ผู้ใช้: **{active_player_name}**")
  if top_m.button("อัปเดต", use_container_width=True):
    st.cache_data.clear()
    st.session_state.data_cache_buster += 1
    st.rerun()
  if top_r.button("ออก", use_container_width=True):
    st.session_state.logged_in_user = None
    st.session_state.session_exp_ts = 0
    st.session_state.selected_picks_by_match = {}
    clear_login_query_param()
    st.rerun()

  st.markdown(
      f'<div style="font-size: 1.15rem; font-weight: 700; color: #111827;'
      f' margin-bottom: 0.15rem;">เครดิตคงเหลือ:'
      f' {remaining_credits_display} เครดิต</div>',
      unsafe_allow_html=True,
  )
  if str(active_player_name or "").strip():
    st.markdown(
        f'<div style="font-size: 0.875rem; font-weight: 600; color: #374151;'
        f' margin-top: 0rem; margin-bottom: 0.5rem;">ชื่อสมาชิก:'
        f' {html.escape(str(active_player_name).strip())}</div>',
        unsafe_allow_html=True,
    )

  if is_admin:
    with st.expander(
        "หลังบ้านผู้ดูแลระบบ: ดึงสกอร์จาก API + สถิติรอบ/30วัน + เคลียร์ยอด + Log เครดิต",
        expanded=False,
    ):
      adm_c1, adm_c2 = st.columns(2)
      with adm_c1:
        if st.button(
            "ดึงสกอร์จริงจาก API อัตโนมัติทุกคู่",
            type="primary",
            use_container_width=True,
        ):
          try:
            (
                df_matches,
                df_users,
                df_bets,
                m_cnt,
                ev_total,
                f_d,
                t_d,
                unmatched_list,
                api_samples,
            ) = sync_scores_from_api(
                df_matches, df_bets, df_users, extra_days_pad=2
            )
            st.session_state.last_api_debug = {
                "range": f"{f_d} ถึง {t_d}",
                "total_events": ev_total,
                "matched": m_cnt,
                "unmatched": unmatched_list,
                "samples": api_samples[:120],
            }
            st.cache_data.clear()
            st.session_state.data_cache_buster += 1
            st.success(
                f"ช่วงวัน {f_d} ถึง {t_d} | API คืนมา {ev_total} คู่ |"
                f" อัปเดตสกอร์สำเร็จ {m_cnt} คู่"
            )
            st.rerun()
          except Exception as api_err:
            st.error(f"ดึงสกอร์จาก API ไม่สำเร็จ: {api_err}")

      with adm_c2:
        if st.button(
            "คำนวณผลบิล + เครดิตจากสกอร์ในชีต (ไม่ทับสกอร์)",
            use_container_width=True,
        ):
          try:
            df_users, df_bets = recalculate_users_from_matches(
                df_matches, df_bets, df_users
            )
            st.cache_data.clear()
            st.session_state.data_cache_buster += 1
            st.success(
                "คำนวณผลบิล ยอดรับจริง และเครดิตสมาชิกจากสกอร์ในชีตเรียบร้อยแล้วครับ"
            )
            st.rerun()
          except Exception as calc_err:
            st.error(f"คำนวณผลไม่สำเร็จ: {calc_err}")

      st.markdown("---")
      st.markdown(
          "**เคลียร์ยอดเฉพาะ user ที่เลือก (รีเซ็ตยอดรอบนี้เป็น 0 แต่เก็บสถิติ 30 วันไว้)**"
      )
      user_label_to_uname = {}
      user_option_labels = []
      for _, u_opt in df_users.iterrows():
        un = str(u_opt.get("username", "")).strip()
        dn = str(u_opt.get("display_name", "")).strip() or un
        if un:
          lbl = f"{dn} ({un})"
          user_option_labels.append(lbl)
          user_label_to_uname[lbl] = un

      selected_clear_labels = st.multiselect(
          "เลือกสมาชิกที่ต้องการเคลียร์ยอด (เลือกได้ 1 คน หรือหลายคนพร้อมกัน)",
          options=user_option_labels,
          key="admin_selected_clear_users",
      )
      settle_mode = st.radio(
          "การหักหนี้ตอนเคลียร์ยอดให้ผู้ที่ถูกเลือก",
          options=[
              "บันทึกยอดติดลบเป็นยอดหักหนี้อัตโนมัติ",
              "ไม่หักหนี้เพิ่ม (เริ่มรอบใหม่เลย)",
          ],
          index=0,
          key="admin_settle_debt_mode",
      )
      confirm_settle = st.checkbox(
          "ยืนยันเคลียร์ยอดเฉพาะรายชื่อที่เลือก (ยอดรอบนี้จะเริ่มนับใหม่เป็น 0 ส่วนประวัติบิลและสถิติรายเดือนยังคงอยู่ครบ)",
          key="confirm_settle_cycle_cb",
      )
      if st.button(
          "เคลียร์ยอดเฉพาะคนที่เลือก",
          disabled=(not confirm_settle) or (len(selected_clear_labels) == 0),
          use_container_width=True,
      ):
        try:
          chosen_unames = [
              user_label_to_uname[lbl]
              for lbl in selected_clear_labels
              if lbl in user_label_to_uname
          ]
          mode_code = (
              "auto_negative"
              if settle_mode == "บันทึกยอดติดลบเป็นยอดหักหนี้อัตโนมัติ"
              else "none"
          )
          done_cnt = settle_selected_users_keep_history(
              chosen_unames,
              df_users,
              df_bets,
              df_matches,
              deduct_debt_mode=mode_code,
          )
          st.session_state.selected_picks_by_match = {}
          st.cache_data.clear()
          st.session_state.data_cache_buster += 1
          st.success(
              f"เคลียร์ยอดเรียบร้อยแล้ว {done_cnt} คน ({', '.join(selected_clear_labels)}) คนอื่นไม่ถูกกระทบครับ"
          )
          st.rerun()
        except Exception as set_err:
          st.error(f"เคลียร์ยอดไม่สำเร็จ: {set_err}")

      if st.session_state.last_api_debug:
        dbg = st.session_state.last_api_debug
        if dbg["unmatched"]:
          st.warning(
              "คู่ในชีตที่ยังจับชื่อทีมกับ API ไม่ตรง"
              " (กรอกสกอร์ลงในชีตเองได้เลย): "
              + ", ".join(dbg["unmatched"])
          )
        if dbg["samples"]:
          with st.expander(
              f"ดูรายชื่อคู่ที่ API คืนมา ({dbg['total_events']} คู่ ในช่วง"
              f" {dbg['range']})",
              expanded=False,
          ):
            kw = st.text_input("ค้นหาชื่อทีมในรายการ API", key="api_search_kw")
            filtered_samples = (
                [s for s in dbg["samples"] if kw.strip().lower() in s.lower()]
                if kw.strip()
                else dbg["samples"]
            )
            st.write("\n".join(f"- {x}" for x in filtered_samples))

      _, wk_used_map, wk_settled_map = build_grouped_bet_history(
          df_bets,
          df_matches,
          filter_player=None,
          within_days=PLAYER_HISTORY_RETENTION_DAYS,
      )
      _, mo_used_map, mo_settled_map = build_grouped_bet_history(
          df_bets,
          df_matches,
          filter_player=None,
          within_days=MONTHLY_STATS_DAYS,
      )

      credit_records = []
      for _, u_r in df_users.iterrows():
        u_disp = u_r["display_name"] or u_r["username"]
        u_disp_k = norm_key(u_disp)
        u_user_k = norm_key(u_r["username"])
        u_base = float(u_r["base_credits"])
        u_debt = float(u_r.get("debt_deducted", 0.0))
        u_cyc_ts = str(u_r.get("cycle_start_ts", "")).strip()
        u_cyc_dt = parse_timestamp_dt(u_cyc_ts)

        _, cyc_u_map, cyc_s_map = build_grouped_bet_history(
            df_bets, df_matches, filter_player=None, after_dt=u_cyc_dt
        )
        cyc_used = float(cyc_u_map.get(u_disp_k, cyc_u_map.get(u_user_k, 0.0)))
        cyc_settled = float(
            cyc_s_map.get(
                u_disp_k,
                cyc_s_map.get(u_user_k, float(u_r.get("settled_payout", 0.0))),
            )
        )
        u_rem = round(u_base - cyc_used + cyc_settled - u_debt, 2)
        cyc_net_plus_minus = round(cyc_settled - cyc_used, 2)

        wk_used = float(wk_used_map.get(u_disp_k, wk_used_map.get(u_user_k, 0.0)))
        wk_settled = float(
            wk_settled_map.get(u_disp_k, wk_settled_map.get(u_user_k, 0.0))
        )
        wk_net_plus_minus = round(wk_settled - wk_used, 2)

        mo_used = float(mo_used_map.get(u_disp_k, mo_used_map.get(u_user_k, 0.0)))
        mo_settled = float(
            mo_settled_map.get(u_disp_k, mo_settled_map.get(u_user_k, 0.0))
        )
        mo_net_plus_minus = round(mo_settled - mo_used, 2)

        credit_records.append({
            "username": u_r["username"],
            "ชื่อสมาชิก": u_disp,
            "เครดิตตั้งต้น": int(round(u_base)),
            "แทงรอบนี้": int(round(cyc_used)),
            "รับรอบนี้": round(cyc_settled, 2),
            "บวก/ลบ รอบนี้": cyc_net_plus_minus,
            "ยอดหักหนี้สะสม": round(u_debt, 2),
            "เครดิตคงเหลือ": u_rem,
            "บวก/ลบ 7 วัน": wk_net_plus_minus,
            "บวก/ลบ 30 วัน": mo_net_plus_minus,
            "เคลียร์ล่าสุด": u_cyc_ts or "-",
        })
      st.markdown(
          "**ตารางเครดิต + บวก/ลบ รอบนี้ (รีเซ็ตเมื่อเคลียร์) + สถิติ 7 วัน & 30 วัน**"
      )
      st.dataframe(
          pd.DataFrame(credit_records), use_container_width=True, hide_index=True
      )

      st.markdown(
          "**บวกเครดิตเพิ่ม / ปรับเครดิตตั้งต้นให้สมาชิก (บันทึก Log ลงชีตอัตโนมัติ)**"
      )
      target_usernames = df_users["username"].tolist()
      with st.form("admin_credit_form"):
        c_col1, c_col2 = st.columns([2, 2])
        target_u = c_col1.selectbox("เลือกสมาชิก", options=target_usernames)
        target_row_u = df_users.loc[df_users["username"] == target_u].iloc[0]
        target_disp_u = (
            str(target_row_u.get("display_name", "")).strip() or target_u
        )
        current_u_base = int(round(float(target_row_u["base_credits"])))

        c_col2.markdown(
            f"เครดิตตั้งต้นปัจจุบันของ **{target_u}**: `{current_u_base:,}`"
        )
        credit_mode = st.radio(
            "เลือกรูปแบบการทำรายการ",
            options=[
                "บวกเครดิตเพิ่มจากของเดิม (ไม่ทับค่าเดิม)",
                "กำหนดเครดิตตั้งต้นใหม่ (ทับค่าเดิม)",
            ],
            index=0,
            horizontal=True,
        )
        quick_add_1000 = st.checkbox(
            "เติมด่วน +1,000 เครดิต (ใช้กับโหมดบวกเครดิตเพิ่ม)",
            value=False,
        )
        input_credit_val = st.number_input(
            "จำนวนเครดิต (ยอดบวกเพิ่ม หรือยอดตั้งต้นใหม่)",
            min_value=0,
            max_value=1000000,
            value=1000,
            step=100,
        )
        note_input = st.text_input(
            "หมายเหตุเพิ่มเติม (ถ้ามี เช่น เติมเพิ่มรอบดึก / คืนเครดิต)",
            value="",
        )
        if st.form_submit_button("บันทึกเครดิตและจด Log", type="primary"):
          row_idx_in_sheet = target_usernames.index(target_u) + 2
          if credit_mode.startswith("บวกเครดิตเพิ่ม"):
            add_amt = 1000 if quick_add_1000 else int(input_credit_val)
            new_base_val = max(0, current_u_base + add_amt)
            act_label = "บวกเครดิตเพิ่ม"
            logged_amt = add_amt
            success_msg = (
                f"บวกเครดิตเพิ่มให้ {target_u} อีก +{add_amt:,} เครดิต "
                f"(เครดิตตั้งต้นรวมเป็น {new_base_val:,}) และบันทึก Log แล้วครับ"
            )
          else:
            new_base_val = int(input_credit_val)
            act_label = "กำหนดเครดิตตั้งต้นใหม่"
            logged_amt = new_base_val
            success_msg = (
                f"กำหนดเครดิตตั้งต้นใหม่ของ {target_u} เป็น {new_base_val:,} เครดิต "
                "และบันทึก Log แล้วครับ"
            )

          update_user_credit_with_log_safe(
              row_idx_in_sheet=row_idx_in_sheet,
              target_username=target_u,
              target_display_name=target_disp_u,
              action_type=act_label,
              amount_val=logged_amt,
              old_base_val=current_u_base,
              new_base_val=new_base_val,
              admin_name=active_player_name,
              note_text=note_input,
          )
          st.cache_data.clear()
          st.session_state.data_cache_buster += 1
          st.success(success_msg)
          st.rerun()

      st.markdown("**ประวัติการบวกเครดิตเพิ่ม / ปรับเครดิตทั้งหมด (Log)**")
      df_all_credit_logs, _ = build_credit_log_display_df(df_credit_logs)
      if df_all_credit_logs.empty:
        st.info("ยังไม่มีประวัติการบวก/ปรับเครดิตในระบบครับ")
      else:
        show_cols_adm_log = [
            c for c in df_all_credit_logs.columns if not str(c).startswith("_")
        ]
        st.dataframe(
            df_all_credit_logs[show_cols_adm_log],
            use_container_width=True,
            hide_index=True,
        )

    st.markdown("**ประวัติการแทงทั้งหมดในชีท (เก็บข้อมูลย้อนหลังทั้งหมด)**")
    df_raw_slips, _, _ = build_grouped_bet_history(
        df_bets, df_matches, filter_player=None
    )

    if df_raw_slips.empty:
      st.info("ยังไม่มีประวัติการแทงในระบบครับ")
    else:
      alias_groups = [
          ["ทดสอบ1", "สมาชิก 01"],
      ]
      alias_map = {}
      for grp in alias_groups:
        canonical = grp[0].strip()
        for item in grp:
          alias_map[item.strip()] = canonical

      name_col = next(
          (
              c
              for c in ["ผู้แทง", "ชื่อสมาชิก", "display_name"]
              if c in df_raw_slips.columns
          ),
          None,
      )
      user_col = next(
          (
              c
              for c in ["username", "user", "login_user"]
              if c in df_raw_slips.columns
          ),
          None,
      )

      user_to_name = {}
      name_to_user = {}
      for src_df in [globals().get("df_users"), df_bets]:
        if isinstance(src_df, pd.DataFrame) and not src_df.empty:
          u_c = next(
              (
                  c
                  for c in ["username", "user", "login_user"]
                  if c in src_df.columns
              ),
              None,
          )
          n_c = next(
              (
                  c
                  for c in [
                      "ผู้แทง",
                      "ชื่อสมาชิก",
                      "name",
                      "player",
                      "display_name",
                  ]
                  if c in src_df.columns
              ),
              None,
          )
          if u_c and n_c:
            for _, r in src_df[[u_c, n_c]].dropna(how="all").iterrows():
              u_val = str(r.get(u_c) or "").strip()
              n_val = str(r.get(n_c) or "").strip()
              if u_val and n_val:
                n_canon = alias_map.get(n_val, n_val)
                user_to_name[u_val] = n_canon
                name_to_user[n_val] = u_val
                name_to_user[n_canon] = u_val

      def _resolve_identity(row):
        raw_n = str(row.get(name_col) or "").strip() if name_col else ""
        raw_u = str(row.get(user_col) or "").strip() if user_col else ""

        canon_n = alias_map.get(raw_n, raw_n)
        u_final = (
            raw_u or name_to_user.get(raw_n) or name_to_user.get(canon_n) or ""
        )
        n_final = canon_n or user_to_name.get(u_final, "")

        if u_final and n_final and u_final != n_final:
          label = f"{n_final} ({u_final})"
        elif n_final:
          label = n_final
        elif u_final:
          label = u_final
        else:
          label = ""

        matched_names = {raw_n, canon_n} - {""}
        if u_final:
          matched_names.add(u_final)
          if u_final in user_to_name:
            matched_names.add(user_to_name[u_final])
        for k, v in alias_map.items():
          if v in matched_names or k in matched_names:
            matched_names.add(k)
            matched_names.add(v)

        return label, u_final, matched_names

      label_to_names = {}
      row_labels = []
      for _, row in df_raw_slips.iterrows():
        lbl, _, m_names = _resolve_identity(row)
        row_labels.append(lbl)
        if lbl:
          label_to_names.setdefault(lbl, set()).update(m_names)

      df_raw_slips = df_raw_slips.copy()
      df_raw_slips["_display_label"] = row_labels

      player_options = ["ทั้งหมด"] + sorted(label_to_names.keys())
      selected_player = st.selectbox(
          "เลือกดูประวัติตามสมาชิก",
          options=player_options,
          key="admin_history_player_filter",
      )

      if selected_player == "ทั้งหมด":
        df_filtered = df_raw_slips.copy()
      else:
        allowed_set = label_to_names.get(selected_player, {selected_player})
        mask = pd.Series(False, index=df_raw_slips.index)
        if name_col:
          mask = mask | df_raw_slips[name_col].astype(str).str.strip().isin(
              allowed_set
          )
        if user_col:
          mask = mask | df_raw_slips[user_col].astype(str).str.strip().isin(
              allowed_set
          )
        mask = mask | (df_raw_slips["_display_label"] == selected_player)
        df_filtered = df_raw_slips[mask].copy()

      if df_filtered.empty:
        st.info(f"ไม่พบประวัติการแทงของ {selected_player} ครับ")
      else:
        if "เวลา" in df_filtered.columns:
          df_filtered["_sort_dt"] = pd.to_datetime(
              df_filtered["เวลา"], errors="coerce"
          )
          df_filtered = df_filtered.sort_values(
              by="_sort_dt", ascending=False, na_position="last"
          ).drop(columns=["_sort_dt"])
        else:
          df_filtered = df_filtered.iloc[::-1]

        df_filtered = df_filtered.drop(
            columns=["_display_label"], errors="ignore"
        ).reset_index(drop=True)
        page_size = 10
        total_rows = len(df_filtered)
        total_pages = max(1, (total_rows + page_size - 1) // page_size)

        col_p1, col_p2, col_p3 = st.columns([2, 2, 3])
        with col_p1:
          current_page = st.number_input(
              "หน้า",
              min_value=1,
              max_value=total_pages,
              value=1,
              step=1,
              key="admin_history_page_num",
          )
        with col_p2:
          st.caption(f"หน้า {current_page} / {total_pages}")
        with col_p3:
          st.caption(
              f"ทั้งหมด {total_rows} รายการ (แสดงทีละ {page_size} รายการ)"
          )

        start_idx = (current_page - 1) * page_size
        end_idx = start_idx + page_size
        render_slips_dataframe(df_filtered.iloc[start_idx:end_idx])

  board_col, slip_col = st.columns([7, 3])
  now_dt = _now_th()

  with board_col:
    logo_b64 = ""
    for _p in ["logo.png", "assets/logo.png"]:
      if os.path.exists(_p):
        with open(_p, "rb") as _f:
          logo_b64 = base64.b64encode(_f.read()).decode("utf-8")
        break

    _logo_html = (
        f'<img src="data:image/jpeg;base64,{logo_b64}"'
        ' style="width:56px;height:56px;object-fit:contain;border-radius:10px;"'
        " />"
        if logo_b64
        else "⚽"
    )

    st.markdown(
        f"""
        <div class="brand-header" style="background:transparent !important;box-shadow:none !important;border:none !important;">
            <div class="brand-logo-box" style="background:transparent !important;border:none !important;box-shadow:none !important;">{_logo_html}</div>
            <div class="brand-title">รายการแข่งขันฟุตบอล</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if df_matches.empty:
      st.info(
          "ยังไม่มีข้อมูลรายการแข่งขัน เพิ่มคู่แข่งในไฟล์ matches.csv หรือแท็บ"
          " matches ได้เลยครับ"
      )
    else:
      df_board = df_matches.copy()
      visible_mask = []
      for _, r_chk in df_board.iterrows():
        locked_chk, _ = get_match_lock_status(
            r_chk.get("time", ""), r_chk.get("result", ""), now_dt=now_dt
        )
        visible_mask.append(not locked_chk)
      df_board = df_board[visible_mask].copy()

      df_board["league_clean"] = (
          df_board["league"]
          .astype(str)
          .str.strip()
          .replace("", "รายการทั่วไป")
      )

      for league_name, league_df in df_board.groupby(
          "league_clean", sort=False
      ):
        match_count = len(league_df)
        default_open = False

        with st.expander(
            f"⚽ {league_name} ({match_count})", expanded=default_open
        ):
          for idx, m_row in league_df.iterrows():
            m_id = str(m_row.get("match_id", "")).strip() or f"row_{idx}"
            m_time = str(m_row.get("time", "")).strip()
            h_team = strip_stars_and_spaces(m_row.get("home_team", ""))
            a_team = strip_stars_and_spaces(m_row.get("away_team", ""))
            m_res = str(m_row.get("result", "")).strip()

            is_locked, lock_reason = get_match_lock_status(
                m_time, m_res, now_dt=now_dt
            )
            pick_key = f"{m_id}__{idx}"
            if is_locked and pick_key in st.session_state.selected_picks_by_match:
              del st.session_state.selected_picks_by_match[pick_key]

            if m_res and m_res != "-":
              top_status_text = m_res
            elif is_locked:
              top_status_text = lock_reason
            else:
              top_status_text = "รอแข่ง"

            st.markdown(
                f"""
                <div class="match-card {'match-card-locked' if is_locked else ''}">
                    <div class="match-top-meta">
                        <span>{html.escape(top_status_text)}</span>
                    </div>
                    <div class="match-teams-row">
                        <div class="team-home">{html.escape(h_team)}</div>
                        <div class="match-center-time">{html.escape(m_time) if m_time else "-"}</div>
                        <div class="team-away">{html.escape(a_team)}</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            h_odds = format_odds_clean(
                clean_price_tag(m_row.get("home_odds", ""))
            )
            hcap_raw = clean_price_tag(m_row.get("handicap", ""))
            a_odds = format_odds_clean(
                clean_price_tag(m_row.get("away_odds", ""))
            )

            over_odds = format_odds_clean(
                clean_price_tag(m_row.get("over_odds", ""))
            )
            under_odds = format_odds_clean(
                clean_price_tag(m_row.get("under_odds", ""))
            )
            t_line = format_line_unsigned(
                clean_price_tag(m_row.get("total_line", ""))
            )

            h_line = format_line_signed(hcap_raw, force_opposite_sign=False)
            a_line = format_line_signed(hcap_raw, force_opposite_sign=True)

            current_pick = st.session_state.selected_picks_by_match.get(
                pick_key
            )

            st.markdown(
                '<div class="market-group-title">แฮนดิแคป</div>',
                unsafe_allow_html=True,
            )
            hc1, hc2 = st.columns(2)

            h_btn_text = build_spaced_button_text("เจ้าบ้าน", h_line, h_odds)
            h_clean_text = clean_choice_display(h_btn_text)
            render_pick_cell(
                hc1,
                is_picked=(
                    current_pick is not None
                    and current_pick.get("slot") == "home"
                    and not is_locked
                ),
                btn_text=h_btn_text,
                key=f"pick_h_{pick_key}",
                is_disabled=is_locked,
                on_click_fn=lambda k=pick_key, mid=m_id, lbl=h_clean_text, ht=h_team, at=a_team, lk=is_locked: toggle_match_pick(
                    k,
                    "home",
                    {
                        "match_id": mid,
                        "choice": f"[{mid}] {lbl}",
                        "display_choice": lbl,
                        "match_label": f"{ht} vs {at}",
                    },
                    is_locked=lk,
                ),
            )

            a_btn_text = build_spaced_button_text("ทีมเยือน", a_line, a_odds)
            a_clean_text = clean_choice_display(a_btn_text)
            render_pick_cell(
                hc2,
                is_picked=(
                    current_pick is not None
                    and current_pick.get("slot") == "away"
                    and not is_locked
                ),
                btn_text=a_btn_text,
                key=f"pick_a_{pick_key}",
                is_disabled=is_locked,
                on_click_fn=lambda k=pick_key, mid=m_id, lbl=a_clean_text, ht=h_team, at=a_team, lk=is_locked: toggle_match_pick(
                    k,
                    "away",
                    {
                        "match_id": mid,
                        "choice": f"[{mid}] {lbl}",
                        "display_choice": lbl,
                        "match_label": f"{ht} vs {at}",
                    },
                    is_locked=lk,
                ),
            )

            st.markdown(
                '<div class="market-group-title">สูง / ต่ำ</div>',
                unsafe_allow_html=True,
            )
            ou1, ou2 = st.columns(2)

            over_btn_text = build_spaced_button_text("สูง", t_line, over_odds)
            over_clean_text = clean_choice_display(over_btn_text)
            render_pick_cell(
                ou1,
                is_picked=(
                    current_pick is not None
                    and current_pick.get("slot") == "over"
                    and not is_locked
                ),
                btn_text=over_btn_text,
                key=f"pick_over_{pick_key}",
                is_disabled=is_locked,
                on_click_fn=lambda k=pick_key, mid=m_id, lbl=over_clean_text, ht=h_team, at=a_team, lk=is_locked: toggle_match_pick(
                    k,
                    "over",
                    {
                        "match_id": mid,
                        "choice": f"[{mid}] {lbl}",
                        "display_choice": lbl,
                        "match_label": f"{ht} vs {at}",
                    },
                    is_locked=lk,
                ),
            )

            under_btn_text = build_spaced_button_text("ต่ำ", t_line, under_odds)
            under_clean_text = clean_choice_display(under_btn_text)
            render_pick_cell(
                ou2,
                is_picked=(
                    current_pick is not None
                    and current_pick.get("slot") == "under"
                    and not is_locked
                ),
                btn_text=under_btn_text,
                key=f"pick_under_{pick_key}",
                is_disabled=is_locked,
                on_click_fn=lambda k=pick_key, mid=m_id, lbl=under_clean_text, ht=h_team, at=a_team, lk=is_locked: toggle_match_pick(
                    k,
                    "under",
                    {
                        "match_id": mid,
                        "choice": f"[{mid}] {lbl}",
                        "display_choice": lbl,
                        "match_label": f"{ht} vs {at}",
                    },
                    is_locked=lk,
                ),
            )

            st.markdown(
                '<div class="match-end-divider"></div>', unsafe_allow_html=True
            )

  with slip_col:
    picks_list = list(st.session_state.selected_picks_by_match.items())
    bet_type_label = (
        "เดี่ยว 1 คู่" if len(picks_list) == 1 else f"ชุด {len(picks_list)} คู่"
    )
    st.markdown(f"#### บิลของฉัน ({bet_type_label})")

    if not picks_list:
      st.caption("กดเลือกราคาจากรายการแข่งขันเพื่อเพิ่มลงบิลครับ")
    else:
      total_mult = 1.0
      for p_key, p_info in picks_list:
        leg_o = extract_odds_from_choice(p_info.get("display_choice", ""))
        total_mult *= leg_o
        disp_with_water = format_choice_with_water(
            p_info.get("display_choice", "")
        )
        col_txt, col_rm = st.columns([4, 1])
        col_txt.markdown(
            f"""
            <div class="slip-item-card">
                <div><strong>{html.escape(p_info.get("match_label", ""))}</strong></div>
                <div>{html.escape(disp_with_water)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if col_rm.button("ลบ", key=f"rm_{p_key}", use_container_width=True):
          del st.session_state.selected_picks_by_match[p_key]
          st.rerun()

      max_stake = max(1, int(remaining_credits))
      default_stake = min(int(st.session_state.stake_credit_value), max_stake)
      stake_val = st.number_input(
          "จำนวนเครดิตที่ลง",
          min_value=1,
          max_value=max_stake,
          value=default_stake,
          step=10,
      )
      st.session_state.stake_credit_value = int(stake_val)

      est_return = float(stake_val) * total_mult
      st.write(f"**ตัวคูณรวม:** `{total_mult:.2f}`")
      st.write(f"**ยอดรับคาดการณ์:** `{est_return:,.2f}` เครดิต")

      c_clear, c_submit = st.columns([1, 2])
      if c_clear.button("ล้างบิล", use_container_width=True):
        st.session_state.selected_picks_by_match = {}
        st.rerun()

      can_submit = (remaining_credits >= float(stake_val)) and (
          len(picks_list) > 0
      )
      if c_submit.button(
          "ยืนยันเดิมพัน",
          type="primary",
          disabled=not can_submit,
          use_container_width=True,
      ):
        submit_now_dt = _now_th()
        expired_labels = []
        for _, p_info in picks_list:
          p_mid = _clean_match_id_safe(p_info.get("match_id", ""))
          p_lbl = str(p_info.get("match_label", "")).strip()
          matched_rows = (
              df_matches[
                  df_matches["match_id"].apply(_clean_match_id_safe) == p_mid
              ]
              if (
                  df_matches is not None
                  and not df_matches.empty
                  and p_mid
              )
              else pd.DataFrame()
          )
          if matched_rows.empty and p_lbl and not df_matches.empty:
            board_labels = (
                df_matches["home_team"].astype(str).str.strip()
                + " vs "
                + df_matches["away_team"].astype(str).str.strip()
            )
            matched_rows = df_matches[board_labels == p_lbl]

          if not matched_rows.empty:
            m_chk = matched_rows.iloc[0]
            chk_locked, chk_reason = get_match_lock_status(
                m_chk.get("time", ""),
                m_chk.get("result", ""),
                now_dt=submit_now_dt,
            )
            if chk_locked:
              expired_labels.append(
                  f"{p_info.get('match_label', p_mid)} ({chk_reason})"
              )

        if expired_labels:
          st.error(
              "ไม่สามารถรับบิลได้ เนื่องจากมีคู่ที่เริ่มแข่งหรือหมดเวลาแทงไปแล้ว: "
              + ", ".join(expired_labels)
          )
        else:
          now_str = submit_now_dt.strftime("%Y-%m-%d %H:%M:%S")
          slip_id = uuid.uuid4().hex[:8].upper()
          rows_to_append = []
          receipt_items = []

          for idx_item, (_, p_info) in enumerate(picks_list):
            row_stake = int(stake_val) if idx_item == 0 else 0
            choice_with_tag = f"[SLIP_{slip_id}] {p_info['choice']}"
            rows_to_append.append([
                now_str,
                active_player_name,
                p_info["match_id"],
                choice_with_tag,
                row_stake,
                p_info.get("match_label", ""),
                "",
            ])
            choice_water = format_choice_with_water(
                p_info.get("display_choice", "")
            )
            receipt_items.append(
                f"{p_info.get('match_label', '')} — {choice_water}"
            )

          append_bets_rows_safe(rows_to_append)
          after_stake_credits = max(
              0.0, round(remaining_credits - float(stake_val), 2)
          )
          st.session_state.selected_picks_by_match = {}
          st.session_state.bet_receipt_popup = {
              "player_name": active_player_name,
              "bet_type": bet_type_label,
              "remaining_credits": after_stake_credits,
              "stake": int(stake_val),
              "estimated_return": est_return,
              "items": receipt_items,
          }
          st.cache_data.clear()
          st.session_state.data_cache_buster += 1
          st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)

  st.markdown("---")
  st.markdown(
      f"#### ประวัติบิลของฉัน (แสดงย้อนหลัง {PLAYER_HISTORY_RETENTION_DAYS} วัน)"
  )
  history_view_mode = st.radio(
      "เลือกรูปแบบการดูประวัติบิล",
      options=[
          "รอบปัจจุบัน (หลังเคลียร์ล่าสุด)",
          "รอบบิลก่อนหน้า (รอบที่เคลียร์ไปแล้ว)",
          "ทั้งหมด (7 วัน)",
      ],
      horizontal=True,
      key="player_history_cycle_mode",
  )

  if history_view_mode == "รอบปัจจุบัน (หลังเคลียร์ล่าสุด)":
    df_my_slips, _, _ = build_grouped_bet_history(
        df_bets,
        df_matches,
        filter_player=active_player_name,
        after_dt=my_cycle_dt,
        within_days=PLAYER_HISTORY_RETENTION_DAYS,
    )
    cycle_label_note = (
        f"เริ่มนับรอบตั้งแต่เวลา {my_cycle_dt.strftime('%Y-%m-%d %H:%M:%S')}"
        if my_cycle_dt is not None
        else "รอบปัจจุบัน (ยังไม่เคยเคลียร์ยอด)"
    )
  elif history_view_mode == "รอบบิลก่อนหน้า (รอบที่เคลียร์ไปแล้ว)":
    df_my_slips, _, _ = build_grouped_bet_history(
        df_bets,
        df_matches,
        filter_player=active_player_name,
        before_dt=my_cycle_dt,
        within_days=PLAYER_HISTORY_RETENTION_DAYS,
    )
    cycle_label_note = (
        f"บิลก่อนเวลาเคลียร์ {my_cycle_dt.strftime('%Y-%m-%d %H:%M:%S')} (ย้อนหลัง 7 วัน)"
        if my_cycle_dt is not None
        else "ยังไม่มีรอบบิลก่อนหน้า (ยังไม่เคยเคลียร์ยอด)"
    )
  else:
    df_my_slips, _, _ = build_grouped_bet_history(
        df_bets,
        df_matches,
        filter_player=active_player_name,
        within_days=PLAYER_HISTORY_RETENTION_DAYS,
    )
    cycle_label_note = "แสดงทุกบิลที่เดิมพันในช่วง 7 วันล่าสุด"

  if df_my_slips.empty:
    st.caption(cycle_label_note)
    st.info("ไม่มีประวัติบิลในช่วงรอบที่เลือกครับ")
  else:
    total_slips_cnt = len(df_my_slips)
    sum_stake_val = round(float(df_my_slips["_stake_num"].sum()), 2)
    sum_payout_val = round(float(df_my_slips["_payout_num"].sum()), 2)
    net_diff_val = round(sum_payout_val - sum_stake_val, 2)
    net_diff_str = (
        f"+{net_diff_val:,.2f}"
        if net_diff_val > 0
        else f"{net_diff_val:,.2f}"
    )

    st.markdown(
        f"""
        <div class="cycle-summary-box">
            <div><strong>{html.escape(cycle_label_note)}</strong></div>
            <div style="margin-top:0.25rem;">
                เดิมพันทั้งหมด: <strong>{total_slips_cnt}</strong> บิล
                &nbsp;|&nbsp; ยอดแทงรวม: <strong>{sum_stake_val:,.2f}</strong>
                &nbsp;|&nbsp; ยอดรับจริงรวม: <strong>{sum_payout_val:,.2f}</strong>
                &nbsp;|&nbsp; บวก/ลบสุทธิ: <strong>{net_diff_str}</strong> เครดิต
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
  render_slips_dataframe(
      df_my_slips.iloc[::-1],
      page_size=5,
      key_prefix=f"user_slips_{history_view_mode}",
  )

  df_my_credit_logs, my_cycle_added_credits = build_credit_log_display_df(
      df_credit_logs,
      filter_username=current_user["username"],
      filter_display_name=active_player_name,
      after_dt=my_cycle_dt,
  )
  st.markdown("#### ประวัติการบวกเครดิตเพิ่ม / ปรับเครดิตของฉัน")
  st.markdown(
      f"""
      <div class="bonus-log-box">
          <div><strong>ยอดเครดิตที่ได้รับบวกเพิ่มในรอบปัจจุบัน: +{my_cycle_added_credits:,.2f} เครดิต</strong></div>
          <div style="margin-top:0.2rem; color:#334155;">
              แยกจากผลได้/เสียของบิลเดิมพัน เพื่อให้ตรวจสอบยอดเติมเพิ่มและผลแพ้ชนะได้ชัดเจน
          </div>
      </div>
      """,
      unsafe_allow_html=True,
  )
  if df_my_credit_logs.empty:
    st.info("ยังไม่มีประวัติการบวกเครดิตเพิ่มหรือปรับเครดิตของบัญชีนี้ครับ")
  else:
    show_cols_user_log = [
        "เวลา",
        "ประเภทการทำรายการ",
        "ยอดบวกเพิ่ม / กำหนด",
        "เครดิตตั้งต้นเดิม",
        "เครดิตตั้งต้นใหม่",
        "หมายเหตุ",
    ]
    st.dataframe(
        df_my_credit_logs[show_cols_user_log],
        use_container_width=True,
        hide_index=True,
    )

except Exception as main_err:
  st.error(f"เกิดข้อผิดพลาดในการโหลดแอป: {main_err}")
