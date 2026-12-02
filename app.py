from datetime import datetime, timedelta
import html
from pathlib import Path
import re
import gspread
from google.oauth2.service_account import Credentials
import pandas as pd
import requests
import streamlit as st

st.set_page_config(page_title="ระบบแทงเกมกีฬากลุ่มหมาดำ", layout="wide")

st.markdown(
    """
    <style>
        .league-header {
            font-size: 1.05rem;
            font-weight: 600;
            margin-top: 0.85rem;
            margin-bottom: 0.3rem;
            color: #e5e7eb;
        }
        .board-col-head {
            font-size: 0.85rem;
            font-weight: 600;
            color: #9ca3af;
        }
        div.stButton > button {
            font-size: 0.88rem;
            padding: 0.22rem 0.45rem;
            transition: none;
        }
        .picked-badge {
            display: block;
            width: 100%;
            box-sizing: border-box;
            background-color: rgba(250, 204, 21, 0.22);
            border: 1.5px solid #facc15;
            color: #fde047;
            font-weight: 700;
            font-size: 0.86rem;
            padding: 0.24rem 0.45rem;
            border-radius: 0.5rem;
            text-align: center;
            margin-bottom: 0.15rem;
        }
        .slips-table-wrap {
            width: 100%;
            overflow-x: auto;
            border: 1px solid rgba(250, 250, 250, 0.14);
            border-radius: 8px;
            margin-top: 0.25rem;
        }
        table.slips-table {
            width: 100%;
            border-collapse: collapse;
            font-size: 0.86rem;
            color: #f3f4f6;
        }
        table.slips-table th {
            background-color: rgba(255, 255, 255, 0.05);
            color: #d1d5db;
            font-weight: 600;
            text-align: left;
            padding: 8px 10px;
            border-bottom: 1px solid rgba(250, 250, 250, 0.16);
            white-space: nowrap;
        }
        table.slips-table td {
            padding: 8px 10px;
            border-bottom: 1px solid rgba(250, 250, 250, 0.08);
            vertical-align: top;
        }
        table.slips-table tr:last-child td {
            border-bottom: none;
        }
        table.slips-table td.picks-cell {
            white-space: pre-line;
            word-break: break-word;
            min-width: 340px;
            max-width: 680px;
            line-height: 1.45;
        }
        table.slips-table td.nowrap-cell {
            white-space: nowrap;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

SHEET_NAME = "group-sports-betting"
CREDENTIALS_FILE = "credentials.json"
MATCHES_CSV_FILE = Path(__file__).parent / "matches.csv"
DEFAULT_CREDITS = 100

API_KEY = "38c8607e5226f8feb74421aea837750b7dbcda0017e4ff425176845e74339160"
BASE_URL = "https://apiv3.apifootball.com/"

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
]

TEAM_ALIASES = {
    "เอฟเวอร์ตัน": ["everton"],
    "ลิเวอร์พูล": ["liverpool"],
    "อาร์เซนอล": ["arsenal"],
    "แมนเชสเตอร์ ซิตี้": ["manchester city", "man city"],
    "แมนฯ ซิตี้": ["manchester city", "man city"],
    "แมนเชสเตอร์ ยูไนเต็ด": ["manchester united", "man utd", "man united"],
    "เชลซี": ["chelsea"],
    "สเปอร์ส": ["tottenham", "tottenham hotspur"],
    "ท็อตแนม ฮ็อทสเปอร์": ["tottenham", "tottenham hotspur"],
    "นิวคาสเซิล": ["newcastle", "newcastle united"],
    "แอสตัน วิลล่า": ["aston villa"],
    "ไบรท์ตัน": ["brighton", "brighton & hove albion"],
    "เวสต์แฮม": ["west ham", "west ham united"],
    "โบรุสเซีย ดอร์ทมุนด์": ["borussia dortmund", "dortmund"],
    "ไบเออร์เลเวอร์คูเซ่น": ["bayer leverkusen", "leverkusen"],
    "บาเยิร์น มิวนิค": ["bayern munich", "bayern münchen"],
    "เรอัล มาดริด": ["real madrid"],
    "บาร์เซโลน่า": ["barcelona", "fc barcelona"],
    "อินเตอร์ มิลาน": ["inter", "internazionale"],
    "เอซี มิลาน": ["ac milan", "milan"],
    "ยูเวนตุส": ["juventus"],
    "นาโปลี": ["napoli"],
    "เปแอสเช": ["psg", "paris saint-germain", "paris sg"],
}


def clean_price_tag(val):
  """ตัดคำต่อท้ายราคาที่ไม่ต้องการ เช่น -10, -5, ขาว"""
  text = str(val).strip()
  if not text:
    return ""
  text = re.sub(r"\s*(?:-10|-5|ขาว)\s*$", "", text, flags=re.IGNORECASE).strip()
  text = re.sub(r"\s+", " ", text).strip()
  return text


def clean_choice_display(choice_text):
  """ตัด tag ในวงเล็บเหลี่ยมออก และจัดดอกจันให้ไม่ซ้ำ"""
  text = re.sub(r"^\[[^\]]+\]\s*", "", str(choice_text)).strip()
  text = re.sub(r"(?:\s*\*\*)+", " **", text)
  return re.sub(r"\s+", " ", text).strip()


@st.dialog("เดิมพันสำเร็จ")
def show_bet_success_dialog(receipt):
  st.success("บันทึกการเดิมพันและทำรายการสำเร็จเรียบร้อยแล้วครับ")
  st.write(f"**ผู้แทง:** {receipt['player_name']}")
  st.write(f"**รูปแบบ:** {receipt['bet_type']}")
  st.write(f"**จำนวนเครดิตที่ลง:** {receipt['stake']:,} เครดิต")
  st.write(f"**ยอดรับคาดการณ์:** {receipt['estimated_return']:,.2f}")
  st.markdown("**รายการที่เลือก:**")
  for line in receipt["items"]:
    st.write(f"- {line}")

  if st.button("ตกลง", type="primary", use_container_width=True):
    st.session_state.bet_receipt_popup = None
    st.rerun()


def create_gspread_client():
  scopes = [
      "https://www.googleapis.com/auth/spreadsheets",
      "https://www.googleapis.com/auth/drive",
  ]
  try:
    if "gcp_service_account" in st.secrets:
      creds = Credentials.from_service_account_info(
          dict(st.secrets["gcp_service_account"]), scopes=scopes
      )
      return gspread.authorize(creds)
  except Exception:
    pass

  creds = Credentials.from_service_account_file(CREDENTIALS_FILE, scopes=scopes)
  return gspread.authorize(creds)


def get_spreadsheet(fresh=False):
  if fresh:
    st.cache_resource.clear()
  client = create_gspread_client()
  return client.open(SHEET_NAME)


def ensure_users_worksheet(sh):
  try:
    ws = sh.worksheet("users")
  except gspread.WorksheetNotFound:
    ws = sh.add_worksheet(title="users", rows=100, cols=10)
    default_rows = [
        USER_COLUMNS,
        ["admin", "ผู้ดูแลระบบ", "9999", DEFAULT_CREDITS, "admin", 0],
    ]
    for i in range(1, 21):
      uid = f"user{i:02d}"
      pin = f"{i:02d}{i:02d}"
      default_rows.append(
          [uid, f"สมาชิก {i:02d}", pin, DEFAULT_CREDITS, "user", 0]
      )
    ws.update("A1", default_rows, value_input_option="USER_ENTERED")
  return ws


def get_worksheets_fresh():
  sh = get_spreadsheet(fresh=False)
  users_ws = ensure_users_worksheet(sh)
  matches_ws = sh.worksheet("matches")
  bets_ws = sh.worksheet("bets")
  return users_ws, matches_ws, bets_ws


@st.cache_data(ttl=20, show_spinner=False)
def fetch_cached_users_and_bets(cache_buster=0):
  _ = cache_buster
  users_ws, _, bets_ws = get_worksheets_fresh()

  u_records = users_ws.get_all_records()
  if not u_records:
    df_u = pd.DataFrame(columns=USER_COLUMNS)
  else:
    df_u = pd.DataFrame(u_records)
    for col in USER_COLUMNS:
      if col not in df_u.columns:
        df_u[col] = 0 if col == "settled_payout" else ""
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

  df_b = pd.DataFrame(bets_ws.get_all_records())
  return df_u, df_b


@st.cache_data(ttl=5, show_spinner=False)
def load_matches_cached(csv_mtime, fallback_buster=0):
  _ = csv_mtime, fallback_buster
  if MATCHES_CSV_FILE.exists():
    df = pd.read_csv(MATCHES_CSV_FILE, dtype=str).fillna("")
    df.columns = [str(c).strip() for c in df.columns]
    for col in MATCH_COLUMNS:
      if col not in df.columns:
        df[col] = ""
    df = df[MATCH_COLUMNS]
    df = df[
        (df["home_team"].astype(str).str.strip() != "")
        | (df["away_team"].astype(str).str.strip() != "")
    ]
    return df.reset_index(drop=True)

  _, matches_ws, _ = get_worksheets_fresh()
  records = matches_ws.get_all_records()
  if not records:
    return pd.DataFrame(columns=MATCH_COLUMNS)
  df = pd.DataFrame(records)
  for col in MATCH_COLUMNS:
    if col not in df.columns:
      df[col] = ""
  return df[MATCH_COLUMNS].fillna("")


def append_bets_rows_safe(rows_to_insert):
  try:
    _, _, bets_ws = get_worksheets_fresh()
    bets_ws.append_rows(rows_to_insert, value_input_option="USER_ENTERED")
  except AttributeError:
    sh = get_spreadsheet(fresh=True)
    bets_ws = sh.worksheet("bets")
    bets_ws.append_rows(rows_to_insert, value_input_option="USER_ENTERED")


def update_user_base_credit_safe(row_idx_in_sheet, new_base_val):
  try:
    users_ws, _, _ = get_worksheets_fresh()
    users_ws.update_cell(row_idx_in_sheet, 4, int(new_base_val))
  except AttributeError:
    sh = get_spreadsheet(fresh=True)
    users_ws = ensure_users_worksheet(sh)
    users_ws.update_cell(row_idx_in_sheet, 4, int(new_base_val))


def get_csv_mtime():
  return MATCHES_CSV_FILE.stat().st_mtime if MATCHES_CSV_FILE.exists() else 0.0


def save_matches_everywhere(df_matches):
  clean_df = df_matches[MATCH_COLUMNS].fillna("")
  clean_df.to_csv(MATCHES_CSV_FILE, index=False, encoding="utf-8-sig")
  rows_to_write = [MATCH_COLUMNS] + clean_df.values.tolist()
  try:
    _, matches_ws, _ = get_worksheets_fresh()
    matches_ws.clear()
    matches_ws.update("A1", rows_to_write, value_input_option="USER_ENTERED")
  except AttributeError:
    sh = get_spreadsheet(fresh=True)
    matches_ws = sh.worksheet("matches")
    matches_ws.clear()
    matches_ws.update("A1", rows_to_write, value_input_option="USER_ENTERED")


def normalize_team_name(name):
  cleaned = re.sub(r"[^a-z0-9ก-๙\s]", " ", str(name).lower()).strip()
  cleaned = re.sub(r"\s+", " ", cleaned)
  return cleaned


def team_matches_api(local_team, api_team):
  local_norm = normalize_team_name(local_team)
  api_norm = normalize_team_name(api_team)
  if not local_norm or not api_norm:
    return False
  if local_norm == api_norm or local_norm in api_norm or api_norm in local_norm:
    return True
  aliases = TEAM_ALIASES.get(str(local_team).strip(), [])
  for al in aliases:
    al_norm = normalize_team_name(al)
    if al_norm and (al_norm == api_norm or al_norm in api_norm):
      return True
  return False


def parse_deadline(time_val):
  text = str(time_val).strip()
  if not text:
    return None

  formats = [
      "%Y-%m-%d %H:%M:%S",
      "%Y-%m-%d %H:%M",
      "%d/%m/%Y %H:%M:%S",
      "%d/%m/%Y %H:%M",
      "%m/%d/%Y %H:%M:%S",
      "%m/%d/%Y %H:%M",
  ]
  for fmt in formats:
    try:
      return datetime.strptime(text, fmt)
    except ValueError:
      continue

  for hm_fmt in ["%H:%M:%S", "%H:%M"]:
    try:
      parsed_hm = datetime.strptime(text, hm_fmt).time()
      now = datetime.now()
      return datetime.combine(now.date(), parsed_hm)
    except ValueError:
      continue

  return None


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


def clean_match_number(match_id_val):
  text = str(match_id_val).strip()
  digits = re.sub(r"^[Mm]+0*", "", text)
  if digits.isdigit():
    return str(int(digits))
  only_nums = "".join(re.findall(r"\d+", text))
  return str(int(only_nums)) if only_nums else text


def parse_odds_float(odds_val):
  text = str(odds_val).strip()
  try:
    val = float(text)
    return val if val > 0 else 1.0
  except ValueError:
    return 1.0


def extract_odds_from_choice(choice_text):
  text = str(choice_text).strip()
  match = re.search(r"(\d+(?:\.\d+)?)", text)
  if match:
    val = float(match.group(1))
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


def evaluate_match_leg(match_row, choice_text):
  if match_row is None:
    return "PENDING", "รอผล", extract_odds_from_choice(choice_text)

  raw_res = str(match_row.get("result", "")).strip()
  if not raw_res or raw_res == "-":
    return "PENDING", "รอผล", extract_odds_from_choice(choice_text)

  odds = extract_odds_from_choice(choice_text)
  upper_res = raw_res.upper()

  if upper_res in ["W", "WIN", "ได้เต็ม", "เข้าเต็ม"]:
    return "W", "ได้เต็ม", calc_leg_multiplier(odds, "W")
  if upper_res in ["HW", "HALF_WIN", "ได้ครึ่ง", "เข้าครึ่ง"]:
    return "HW", "ได้ครึ่ง", calc_leg_multiplier(odds, "HW")
  if upper_res in ["D", "P", "PUSH", "DRAW", "เสมอ", "คืนทุน"]:
    return "D", "เสมอ/คืนทุน", calc_leg_multiplier(odds, "D")
  if upper_res in ["HL", "HALF_LOSS", "เสียครึ่ง"]:
    return "HL", "เสียครึ่ง", calc_leg_multiplier(odds, "HL")
  if upper_res in ["L", "LOSS", "เสีย", "เสียเต็ม", "ผิด"]:
    return "L", "เสียเต็ม", calc_leg_multiplier(odds, "L")

  score_match = re.search(r"(\d+)\s*[-:]\s*(\d+)", raw_res)
  if score_match:
    h_goals = int(score_match.group(1))
    a_goals = int(score_match.group(2))
    home_team = str(match_row.get("home_team", "")).strip()
    away_team = str(match_row.get("away_team", "")).strip()
    clean_choice = clean_choice_display(choice_text)

    if "สูง" in clean_choice or "ต่ำ" in clean_choice:
      return (
          "PENDING",
          f"ผล {h_goals}-{a_goals} (ระบุ W/HW/D/HL/L)",
          calc_leg_multiplier(odds, "W"),
      )

    if home_team and home_team in clean_choice:
      if h_goals > a_goals:
        return "W", f"ได้เต็ม ({h_goals}-{a_goals})", calc_leg_multiplier(
            odds, "W"
        )
      if h_goals < a_goals:
        return "L", f"เสียเต็ม ({h_goals}-{a_goals})", calc_leg_multiplier(
            odds, "L"
        )
      return "D", f"เสมอ ({h_goals}-{a_goals})", calc_leg_multiplier(odds, "D")

    if away_team and away_team in clean_choice:
      if a_goals > h_goals:
        return "W", f"ได้เต็ม ({h_goals}-{a_goals})", calc_leg_multiplier(
            odds, "W"
        )
      if a_goals < h_goals:
        return "L", f"เสียเต็ม ({h_goals}-{a_goals})", calc_leg_multiplier(
            odds, "L"
        )
      return "D", f"เสมอ ({h_goals}-{a_goals})", calc_leg_multiplier(odds, "D")

  return "W", f"ผล: {raw_res}", calc_leg_multiplier(odds, "W")


def format_odds_1dec(odds_val):
  text = str(odds_val).strip()
  if not text:
    return ""
  try:
    num = float(text)
    return f"{num:.1f}"
  except ValueError:
    return text


def format_middle_circle(odds_val, circle_char, body_text):
  odds = format_odds_1dec(odds_val)
  body = str(body_text).strip()
  parts = []
  if odds:
    parts.append(odds)
  parts.append(circle_char)
  if body:
    parts.append(body)
  return " ".join(parts)


def format_bet_label(odds_val, body_text):
  odds = format_odds_1dec(odds_val)
  body = re.sub(r"(?:\s*\*\*)+", " **", str(body_text).strip()).strip()
  if odds and body:
    return f"{odds} {body}"
  return body or odds


def toggle_match_pick(match_row_key, slot_name, payload):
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
  """แสดงปุ่มเลือก และถ้าถูกเลือกแล้วให้มีป้ายสีเหลืองเด่นชัดด้านบนเพื่อยกเลิกหรือดูสถานะ"""
  if is_picked:
    container.markdown(
        f'<div class="picked-badge">{html.escape(btn_text)}</div>',
        unsafe_allow_html=True,
    )
  if container.button(
      "ยกเลิกเลือก" if is_picked else btn_text,
      key=key,
      disabled=is_disabled,
      use_container_width=True,
  ):
    on_click_fn()
    st.rerun()


def format_combo_picks_two_lines(pick_parts):
  """แบ่งรายการชุดที่ยาว (ตั้งแต่ 4 คู่ขึ้นไป) เป็น 2 บรรทัดเพื่อให้อ่านง่าย"""
  if len(pick_parts) >= 4:
    mid_idx = (len(pick_parts) + 1) // 2
    line1 = " | ".join(pick_parts[:mid_idx])
    line2 = " | ".join(pick_parts[mid_idx:])
    return f"{line1}\n{line2}"
  return " | ".join(pick_parts)


def build_grouped_bet_history(bets_df, matches_df, filter_player=None):
  if bets_df.empty or "player_name" not in bets_df.columns:
    return pd.DataFrame(), {}

  match_lookup = {}
  if (
      matches_df is not None
      and not matches_df.empty
      and "match_id" in matches_df.columns
  ):
    for _, m_r in matches_df.iterrows():
      mid = str(m_r.get("match_id", "")).strip()
      if mid:
        match_lookup[mid] = m_r

  df = bets_df.copy()
  df["timestamp_str"] = df.get("timestamp", "").astype(str).str.strip()
  df["player_str"] = df["player_name"].astype(str).str.strip()
  df["match_id_str"] = df.get("match_id", "").astype(str).str.strip()
  df["choice_str"] = df.get("choice", "").astype(str).str.strip()
  df["stake_num"] = pd.to_numeric(df.get("stake", 0), errors="coerce").fillna(
      0.0
  )

  df["slip_group"] = df.apply(
      lambda r: (
          f"{r['timestamp_str']}__{r['player_str']}"
          if r["timestamp_str"]
          else f"row_{r.name}__{r['player_str']}"
      ),
      axis=1,
  )

  summary_rows = []
  used_credits_by_player = {}

  for _, grp in df.groupby("slip_group", sort=False):
    player = grp["player_str"].iloc[0]
    ts = grp["timestamp_str"].iloc[0]
    team_count = len(grp)

    first_choice = grp["choice_str"].iloc[0]
    combo_match = re.search(r"\[COMBO_(\d+)\]", first_choice)
    if combo_match and team_count > 1:
      unique_stakes = grp["stake_num"].round(2).nunique()
      if unique_stakes == 1 and team_count == int(combo_match.group(1)):
        slip_stake = float(grp["stake_num"].iloc[0])
      else:
        slip_stake = float(grp["stake_num"].sum())
    else:
      slip_stake = float(grp["stake_num"].sum())

    used_credits_by_player[player] = (
        used_credits_by_player.get(player, 0.0) + slip_stake
    )

    if filter_player and player != filter_player:
      continue

    pick_parts = []
    initial_mult = 1.0
    actual_mult = 1.0
    any_pending = False
    any_full_loss = False

    for _, item in grp.iterrows():
      mid = item["match_id_str"]
      clean_choice = clean_choice_display(item["choice_str"])
      leg_odds = extract_odds_from_choice(clean_choice)
      initial_mult *= leg_odds

      m_row = match_lookup.get(mid)
      st_code, st_th, leg_mult = evaluate_match_leg(m_row, clean_choice)

      if st_code == "PENDING":
        any_pending = True
        actual_mult *= leg_odds
        pick_parts.append(f"{clean_choice} [{st_th}]")
      else:
        if st_code == "L":
          any_full_loss = True
        actual_mult *= leg_mult
        pick_parts.append(f"{clean_choice} ({st_th})")

    slip_type = (
        "เดี่ยว 1 คู่" if team_count == 1 else f"ชุด {team_count} คู่"
    )
    est_win = slip_stake * initial_mult

    if any_pending:
      slip_result_text = "รอผลครบ"
      actual_payout_text = "-"
    elif any_full_loss:
      slip_result_text = "ผิด (เสียเต็ม)"
      actual_payout_text = "0.00"
    else:
      actual_payout = slip_stake * actual_mult
      actual_payout_text = f"{actual_payout:,.2f}"
      if actual_payout > slip_stake + 1e-6:
        slip_result_text = "ถูก / ได้ยอด"
      elif abs(actual_payout - slip_stake) <= 1e-6:
        slip_result_text = "เสมอ / คืนทุน"
      else:
        slip_result_text = "เสียครึ่ง / รับบางส่วน"

    summary_rows.append({
        "เวลา": ts,
        "ผู้แทง": player,
        "รูปแบบ": slip_type,
        "รายการที่เลือกในชุด": format_combo_picks_two_lines(pick_parts),
        "ยอดแทง": (
            f"{int(round(slip_stake)):,}"
            if abs(slip_stake - round(slip_stake)) < 0.01
            else f"{slip_stake:,.2f}"
        ),
        "ตัวคูณรวม": f"{initial_mult:.2f}",
        "ยอดรับถ้าเข้าหมด": f"{est_win:,.2f}",
        "สถานะผล": slip_result_text,
        "ยอดรับจริง": actual_payout_text,
    })

  return pd.DataFrame(summary_rows), used_credits_by_player


def render_slips_dataframe(df_slips):
  """เรนเดอร์ตารางประวัติบิลแบบห่อบรรทัดและขึ้น 2 บรรทัดได้จริงโดยไม่ตัดหรือล้นกรอบ"""
  cols = list(df_slips.columns)
  ths = "".join(f"<th>{html.escape(str(c))}</th>" for c in cols)
  trs = []
  for _, row in df_slips.iterrows():
    tds = []
    for c in cols:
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


def sync_scores_and_users(df_matches, df_bets, df_users):
  today = datetime.now().date()
  from_str = (today - timedelta(days=1)).strftime("%Y-%m-%d")
  to_str = today.strftime("%Y-%m-%d")

  parsed_dates = []
  for t_val in df_matches.get("time", []):
    dt_obj = parse_deadline(t_val)
    if dt_obj:
      parsed_dates.append(dt_obj.date())
  if parsed_dates:
    min_d = min(parsed_dates) - timedelta(days=1)
    max_d = max(parsed_dates) + timedelta(days=1)
    from_str = min(min_d, today - timedelta(days=1)).strftime("%Y-%m-%d")
    to_str = max(max_d, today).strftime("%Y-%m-%d")

  api_events = fetch_apifootball_scores(from_str, to_str)

  updated_df = df_matches.copy()
  matched_count = 0

  for idx, r in updated_df.iterrows():
    h_local = str(r.get("home_team", "")).strip()
    a_local = str(r.get("away_team", "")).strip()
    if not h_local or not a_local:
      continue

    for ev in api_events:
      h_api = str(ev.get("match_hometeam_name", "")).strip()
      a_api = str(ev.get("match_awayteam_name", "")).strip()
      if team_matches_api(h_local, h_api) and team_matches_api(a_local, a_api):
        h_score = str(ev.get("match_hometeam_score", "")).strip()
        a_score = str(ev.get("match_awayteam_score", "")).strip()
        status_api = str(ev.get("match_status", "")).strip().upper()
        if h_score != "" and a_score != "":
          score_label = f"{h_score}-{a_score}"
          if status_api in ["FT", "AET", "PEN", "FINISHED"]:
            updated_df.at[idx, "result"] = f"FT {score_label}"
          else:
            updated_df.at[idx, "result"] = score_label
          matched_count += 1
        break

  save_matches_everywhere(updated_df)

  df_slips, _ = build_grouped_bet_history(
      df_bets, updated_df, filter_player=None
  )
  settled_by_player = {}
  if not df_slips.empty:
    for _, s_r in df_slips.iterrows():
      if str(s_r.get("สถานะผล", "")) != "รอผลครบ":
        payout_str = (
            str(s_r.get("ยอดรับจริง", "0")).replace(",", "").strip()
        )
        try:
          p_val = float(payout_str)
        except ValueError:
          p_val = 0.0
        p_name = str(s_r.get("ผู้แทง", "")).strip()
        settled_by_player[p_name] = settled_by_player.get(p_name, 0.0) + p_val

  users_out_df = df_users.copy()
  users_ws, _, _ = get_worksheets_fresh()
  for u_idx, u_r in users_out_df.iterrows():
    u_disp = str(u_r.get("display_name", "")).strip()
    new_settled = round(float(settled_by_player.get(u_disp, 0.0)), 2)
    users_out_df.at[u_idx, "settled_payout"] = new_settled
    users_ws.update_cell(u_idx + 2, 6, new_settled)

  return updated_df, users_out_df, matched_count, len(api_events)


try:
  if "data_cache_buster" not in st.session_state:
    st.session_state.data_cache_buster = 0
  if "logged_in_user" not in st.session_state:
    st.session_state.logged_in_user = None
  if "selected_picks_by_match" not in st.session_state:
    st.session_state.selected_picks_by_match = {}
  if "stake_credit_value" not in st.session_state:
    st.session_state.stake_credit_value = 50
  if "bet_receipt_popup" not in st.session_state:
    st.session_state.bet_receipt_popup = None

  df_users, df_bets = fetch_cached_users_and_bets(
      st.session_state.data_cache_buster
  )
  df_matches = load_matches_cached(
      get_csv_mtime(), st.session_state.data_cache_buster
  )

  if st.session_state.bet_receipt_popup is not None:
    show_bet_success_dialog(st.session_state.bet_receipt_popup)

  if st.session_state.logged_in_user is None:
    st.markdown("#### เข้าสู่ระบบสมาชิกกลุ่มหมาดำ")
    st.caption(
        "ล็อกอินด้วยชื่อผู้ใช้ / ชื่อที่แสดง และรหัส PIN ของตัวเอง (รองรับสมาชิกประมาณ"
        " 20 คน)"
    )

    with st.form("login_form"):
      login_id = st.text_input("ชื่อผู้ใช้ (username) หรือชื่อเล่นที่ลงทะเบียน")
      login_pin = st.text_input("รหัส PIN / รหัสผ่าน", type="password")
      login_submitted = st.form_submit_button("เข้าสู่ระบบ", type="primary")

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
          st.session_state.logged_in_user = {
              "username": row_u["username"],
              "display_name": row_u["display_name"] or row_u["username"],
              "role": row_u["role"],
              "base_credits": float(row_u["base_credits"]),
          }
          st.session_state.selected_picks_by_match = {}
          st.rerun()
    st.stop()

  current_user = st.session_state.logged_in_user
  active_player_name = current_user["display_name"]
  is_admin = current_user.get("role") == "admin"

  _, all_used_credits = build_grouped_bet_history(
      df_bets, df_matches, filter_player=None
  )

  user_row_latest = df_users[df_users["username"] == current_user["username"]]
  base_credits_current = (
      float(user_row_latest.iloc[0]["base_credits"])
      if not user_row_latest.empty
      else float(current_user.get("base_credits", DEFAULT_CREDITS))
  )
  settled_by_me = (
      float(user_row_latest.iloc[0]["settled_payout"])
      if not user_row_latest.empty
      else 0.0
  )
  used_by_me = float(all_used_credits.get(active_player_name, 0.0))
  remaining_credits = max(
      0, int(round(base_credits_current - used_by_me + settled_by_me))
  )

  top_l, top_m, top_r = st.columns([4, 1, 1])
  top_l.markdown(
      f"#### ระบบแทงเกมกีฬากลุ่มหมาดำ — ผู้ใช้: **{active_player_name}**"
      f" (`{current_user['username']}`)"
  )
  if top_m.button("อัปเดตข้อมูล", use_container_width=True):
    st.session_state.data_cache_buster += 1
    st.rerun()
  if top_r.button("ออกจากระบบ", use_container_width=True):
    st.session_state.logged_in_user = None
    st.session_state.selected_picks_by_match = {}
    st.rerun()

  if is_admin:
    with st.expander(
        "หลังบ้านผู้ดูแลระบบ: ดึงสกอร์อัตโนมัติจาก API + จัดการเครดิตและบิลทุกคน",
        expanded=False,
    ):
      if st.button(
          "ดึงสกอร์จาก API และอัปเดตผลบิล + เครดิตทุกคนทันที", type="primary"
      ):
        try:
          df_matches, df_users, m_cnt, ev_total = sync_scores_and_users(
              df_matches, df_bets, df_users
          )
          st.session_state.data_cache_buster += 1
          st.success(
              f"ดึงข้อมูลจาก API สำเร็จ ({ev_total} แมตช์) | จับคู่และอัปเดตสกอร์"
              f" {m_cnt} คู่ + คำนวณเครดิตสมาชิกใหม่แล้วครับ"
          )
          st.rerun()
        except Exception as api_err:
          st.error(f"ดึงสกอร์จาก API ไม่สำเร็จ: {api_err}")

      credit_records = []
      for _, u_r in df_users.iterrows():
        u_disp = u_r["display_name"] or u_r["username"]
        u_base = float(u_r["base_credits"])
        u_settled = float(u_r.get("settled_payout", 0.0))
        u_used = float(all_used_credits.get(u_disp, 0.0))
        u_rem = u_base - u_used + u_settled
        credit_records.append({
            "username": u_r["username"],
            "ชื่อสมาชิก": u_disp,
            "สิทธิ์": u_r["role"],
            "เครดิตตั้งต้น": int(round(u_base)),
            "เครดิตใช้ไป": int(round(u_used)),
            "ยอดรับที่สรุปผลแล้ว": round(u_settled, 2),
            "เครดิตคงเหลือ": round(u_rem, 2),
        })
      st.markdown("**ตารางเครดิตรายบุคคลทั้งหมด**")
      st.dataframe(
          pd.DataFrame(credit_records), use_container_width=True, hide_index=True
      )

      st.markdown("**ปรับ/เติมเครดิตตั้งต้นให้สมาชิก**")
      target_usernames = df_users["username"].tolist()
      with st.form("admin_credit_form"):
        c_col1, c_col2 = st.columns([2, 2])
        target_u = c_col1.selectbox("เลือกสมาชิก", options=target_usernames)
        current_u_base = int(
            round(
                float(
                    df_users.loc[
                        df_users["username"] == target_u, "base_credits"
                    ].iloc[0]
                )
            )
        )
        new_base_val = c_col2.number_input(
            "กำหนดเครดิตตั้งต้นใหม่",
            min_value=0,
            max_value=1000000,
            value=current_u_base,
            step=10,
        )
        if st.form_submit_button("บันทึกเครดิตสมาชิก"):
          row_idx_in_sheet = target_usernames.index(target_u) + 2
          update_user_base_credit_safe(row_idx_in_sheet, int(new_base_val))
          st.session_state.data_cache_buster += 1
          st.success(f"อัปเดตเครดิตของ {target_u} เป็น {int(new_base_val):,}")
          st.rerun()

      st.markdown("**รายการที่ทุกคนแทงไปแล้ว + ผลจาก API / matches.csv**")
      df_all_slips, _ = build_grouped_bet_history(
          df_bets, df_matches, filter_player=None
      )
      if df_all_slips.empty:
        st.info("ยังไม่มีประวัติการแทงในระบบครับ")
      else:
        render_slips_dataframe(df_all_slips)

  if df_matches.empty:
    st.info(
        "ยังไม่มีข้อมูลรายการแข่งขัน เพิ่มคู่แข่งในไฟล์ matches.csv หรือแท็บ"
        " matches ได้เลยครับ"
    )
  else:
    grouped = (
        df_matches.groupby("league", sort=False)
        if "league" in df_matches.columns
        else [("รายการทั่วไป", df_matches)]
    )

    for league_name, group_df in grouped:
      league_title = (
          str(league_name).strip() if str(league_name).strip() else "รายการทั่วไป"
      )
      st.markdown(
          f'<div class="league-header">{league_title}</div>',
          unsafe_allow_html=True,
      )

      h_cols = st.columns([1.4, 2.2, 1.1, 2.3, 1.6, 1.6, 1.0])
      headers = [
          "เวลา",
          "เจ้าบ้าน",
          "ราคาต่อ",
          "ทีมเยือน",
          "สูง",
          "ต่ำ",
          "ผลบอล",
      ]
      for col, text in zip(h_cols, headers):
        col.markdown(
            f'<div class="board-col-head">{text}</div>', unsafe_allow_html=True
        )

      for row_idx, row in group_df.iterrows():
        match_id = str(row.get("match_id", f"row_{row_idx}")).strip()
        match_num = clean_match_number(match_id)
        match_row_key = f"{match_id}_{row_idx}"
        time_str = str(row.get("time", "")).strip()
        home_team = clean_choice_display(row.get("home_team", ""))
        away_team = clean_choice_display(row.get("away_team", ""))
        handicap = clean_price_tag(row.get("handicap", ""))
        total_line = clean_price_tag(row.get("total_line", ""))
        result_str = str(row.get("result", "")).strip()

        home_odds = row.get("home_odds", "")
        away_odds = row.get("away_odds", "")
        over_odds = row.get("over_odds", "")
        under_odds = row.get("under_odds", "")

        home_code = str(row.get("home_code", "")).strip()
        away_code = str(row.get("away_code", "")).strip()
        over_code = str(row.get("over_code", "")).strip()
        under_code = str(row.get("under_code", "")).strip()

        deadline_dt = parse_deadline(time_str)
        is_closed = deadline_dt is not None and datetime.now() >= deadline_dt

        picked_in_row = st.session_state.selected_picks_by_match.get(
            match_row_key
        )
        picked_slot = picked_in_row.get("slot") if picked_in_row else None

        r_cols = st.columns([1.4, 2.2, 1.1, 2.3, 1.6, 1.6, 1.0])

        time_display = f"{time_str} (ปิดรับ)" if is_closed else time_str
        r_cols[0].caption(time_display)

        home_picked = picked_slot == "home"
        home_circle = "◉" if home_picked else "○"
        home_btn_text = format_middle_circle(home_odds, home_circle, home_team)
        home_bet_label = format_bet_label(home_odds, home_team)
        render_pick_cell(
            r_cols[1],
            home_picked,
            home_btn_text,
            key=f"btn_{match_row_key}_home",
            is_disabled=is_closed or not home_team,
            on_click_fn=lambda mid=match_id, mnum=match_num, mtitle=f"{home_team} พบ {away_team}", lbl=home_bet_label, cde=home_code, odd=parse_odds_float(
                home_odds
            ), rkey=match_row_key: toggle_match_pick(
                rkey,
                "home",
                {
                    "match_id": mid,
                    "match_num": mnum,
                    "match_title": mtitle,
                    "label": lbl,
                    "code": cde,
                    "odds": odd,
                },
            ),
        )

        r_cols[2].caption(handicap if handicap else "-")

        away_picked = picked_slot == "away"
        away_circle = "◉" if away_picked else "○"
        away_btn_text = format_middle_circle(away_odds, away_circle, away_team)
        away_bet_label = format_bet_label(away_odds, away_team)
        render_pick_cell(
            r_cols[3],
            away_picked,
            away_btn_text,
            key=f"btn_{match_row_key}_away",
            is_disabled=is_closed or not away_team,
            on_click_fn=lambda mid=match_id, mnum=match_num, mtitle=f"{home_team} พบ {away_team}", lbl=away_bet_label, cde=away_code, odd=parse_odds_float(
                away_odds
            ), rkey=match_row_key: toggle_match_pick(
                rkey,
                "away",
                {
                    "match_id": mid,
                    "match_num": mnum,
                    "match_title": mtitle,
                    "label": lbl,
                    "code": cde,
                    "odds": odd,
                },
            ),
        )

        over_body = f"สูง {total_line}".strip() if total_line else "สูง"
        over_picked = picked_slot == "over"
        over_circle = "◉" if over_picked else "○"
        over_btn_text = format_middle_circle(over_odds, over_circle, over_body)
        over_bet_label = format_bet_label(over_odds, over_body)
        render_pick_cell(
            r_cols[4],
            over_picked,
            over_btn_text,
            key=f"btn_{match_row_key}_over",
            is_disabled=is_closed or not (total_line or over_code or over_odds),
            on_click_fn=lambda mid=match_id, mnum=match_num, mtitle=f"{home_team} พบ {away_team}", lbl=over_bet_label, cde=over_code, odd=parse_odds_float(
                over_odds
            ), rkey=match_row_key: toggle_match_pick(
                rkey,
                "over",
                {
                    "match_id": mid,
                    "match_num": mnum,
                    "match_title": mtitle,
                    "label": lbl,
                    "code": cde,
                    "odds": odd,
                },
            ),
        )

        under_body = f"ต่ำ {total_line}".strip() if total_line else "ต่ำ"
        under_picked = picked_slot == "under"
        under_circle = "◉" if under_picked else "○"
        under_btn_text = format_middle_circle(
            under_odds, under_circle, under_body
        )
        under_bet_label = format_bet_label(under_odds, under_body)
        render_pick_cell(
            r_cols[5],
            under_picked,
            under_btn_text,
            key=f"btn_{match_row_key}_under",
            is_disabled=is_closed
            or not (total_line or under_code or under_odds),
            on_click_fn=lambda mid=match_id, mnum=match_num, mtitle=f"{home_team} พบ {away_team}", lbl=under_bet_label, cde=under_code, odd=parse_odds_float(
                under_odds
            ), rkey=match_row_key: toggle_match_pick(
                rkey,
                "under",
                {
                    "match_id": mid,
                    "match_num": mnum,
                    "match_title": mtitle,
                    "label": lbl,
                    "code": cde,
                    "odds": odd,
                },
            ),
        )

        r_cols[6].caption(result_str if result_str else "-")

  st.divider()
  st.markdown("##### ยืนยันการแทงและเครดิตของฉัน")

  m1, m2, m3 = st.columns(3)
  m1.metric("เครดิตตั้งต้นของฉัน", f"{int(round(base_credits_current)):,} เครดิต")
  m2.metric("เครดิตที่ใช้ไปแล้ว", f"{int(round(used_by_me)):,} เครดิต")
  m3.metric("เครดิตคงเหลือ", f"{remaining_credits:,} เครดิต")

  selected_items = list(st.session_state.selected_picks_by_match.values())
  if not selected_items:
    st.info(
        "กดเลือกจุด `○` ในคู่ที่ต้องการ (1 คู่เลือกได้ 1 ฝั่ง: เลือก 1 คู่ ="
        " แทงเดี่ยว, เลือกหลายคู่ = แทงชุด) แล้วกรอกเครดิตด้านล่างครับ"
    )
  else:
    bet_type_text = (
        "แทงเดี่ยว (1 คู่)"
        if len(selected_items) == 1
        else f"แทงชุด ({len(selected_items)} คู่)"
    )
    st.success(f"เลือกไว้ {len(selected_items)} คู่ — **{bet_type_text}**:")

    combined_odds = 1.0
    receipt_lines = []
    for item in selected_items:
      num_display = item.get("match_num") or clean_match_number(
          item["match_id"]
      )
      item_odds = float(item.get("odds", 1.0))
      combined_odds *= item_odds
      line_str = f"{num_display} ({item['match_title']}): {item['label']}"
      receipt_lines.append(line_str)
      st.write(
          f"- **{num_display}** ({item['match_title']}): **{item['label']}**"
      )

    stake_amount = st.number_input(
        "จำนวนเครดิตที่ลง",
        min_value=1,
        max_value=max(1, remaining_credits),
        key="stake_credit_value",
        step=1,
        disabled=remaining_credits <= 0,
    )

    estimated_return = float(stake_amount) * combined_odds
    half_win_est = float(stake_amount) * (1.0 + 0.5 * (combined_odds - 1.0))
    half_loss_est = float(stake_amount) * 0.5

    if len(selected_items) == 1:
      st.caption(
          f"ลง **{int(stake_amount):,}** เครดิต | ตัวคูณ **{combined_odds:.2f}** "
          f"-> ได้เต็ม: **{estimated_return:,.2f}** | ได้ครึ่ง:"
          f" **{half_win_est:,.2f}** | เสียครึ่ง: **{half_loss_est:,.2f}**"
      )
    else:
      st.caption(
          f"ลงชุด **{int(stake_amount):,}** เครดิต ({len(selected_items)} คู่) "
          f"| ตัวคูณรวม **{combined_odds:.2f}** -> หากเข้าหมด:"
          f" **{estimated_return:,.2f}** (ตัวอย่างหากได้ครึ่งตัวคูณ:"
          f" **{half_win_est:,.2f}** | หากเสียครึ่งตัวคูณ:"
          f" **{half_loss_est:,.2f}**)"
      )

    col_s1, col_s2 = st.columns([1, 4])
    submitted = col_s1.button(
        "ยืนยันการแทง", type="primary", disabled=remaining_credits <= 0
    )
    cleared = col_s2.button("ล้างตัวเลือกทั้งหมด")

    if cleared:
      st.session_state.selected_picks_by_match = {}
      st.rerun()

    if submitted:
      if int(stake_amount) > remaining_credits:
        st.error(
            f"เครดิตคงเหลือไม่พอครับ (ลง {int(stake_amount):,} แต่เหลือ"
            f" {remaining_credits:,})"
        )
      else:
        timestamp_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        bet_mode_label = (
            "SINGLE"
            if len(selected_items) == 1
            else f"COMBO_{len(selected_items)}"
        )
        rows_to_insert = [
            [
                timestamp_str,
                active_player_name,
                item["match_id"],
                f"[{bet_mode_label}] {item['label']}",
                item["code"],
                int(stake_amount),
            ]
            for item in selected_items
        ]
        append_bets_rows_safe(rows_to_insert)
        st.session_state.selected_picks_by_match = {}
        st.session_state.data_cache_buster += 1
        st.session_state.bet_receipt_popup = {
            "player_name": active_player_name,
            "bet_type": bet_type_text,
            "stake": int(stake_amount),
            "estimated_return": estimated_return,
            "items": receipt_lines,
        }
        st.rerun()

  st.divider()
  st.markdown(f"##### รายการที่ฉันแทงไปแล้ว ({active_player_name})")
  df_my_slips, _ = build_grouped_bet_history(
      df_bets, df_matches, filter_player=active_player_name
  )
  if df_my_slips.empty:
    st.info("คุณยังไม่มีรายการที่แทงไปครับ")
  else:
    render_slips_dataframe(df_my_slips)

except Exception as e:
  st.error(f"เกิดข้อผิดพลาด: {e}")