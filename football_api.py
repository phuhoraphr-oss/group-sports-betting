import re
import requests
import pandas as pd

APIFOOTBALL_BASE_URL = "https://apiv3.apifootball.com/"

FINISHED_STATUSES = {"FT", "AET", "PEN", "FINISHED"}
CLUB_PREFIX_SUFFIX_RE = re.compile(
    r"\b(fc|sc|sv|fk|if|bk|sk|ik|afc|cf|ud|cd|sd|ac|as|us|rc|ca|nk)\b",
    flags=re.IGNORECASE,
)

# แปลชื่อทีมภาษาไทยให้เป็นชื่อมาตรฐานอังกฤษก่อนเทียบกับข้อมูลจาก API
THAI_TEAM_TO_EN = {
    "เอฟซี ออสส์": "top oss",
    "ออสส์": "top oss",
    "อัลเมเร่ ซิตี้": "almere city",
    "อัลเมเร ซิตี้": "almere city",
    "ยูเวนตุส": "juventus",
    "ซัสซูโอโล่": "sassuolo",
    "ซาสซูโอโล่": "sassuolo",
    "บริสตอล ซิตี้": "bristol city",
    "สวอนซี": "swansea city",
    "สวอนซี ซิตี้": "swansea city",
    "ไฟร์บวร์ก": "freiburg",
    "ฮอฟเฟนไฮม์": "hoffenheim",
    "นาโปลี": "napoli",
    "เลชเช่": "lecce",
    "โมนาโก": "as monaco",
    "อาแอส โมนาโก": "as monaco",
    "อองแชร์": "angers",
    "ปารีส แซงต์ แชร์กแมง": "paris saint germain",
    "เลอม็อง": "le mans",
    "ปอร์โต้": "fc porto",
    "ซานตาคลารา": "santa clara",
    "เฟเยนูร์ด": "feyenoord",
    "วิลเล่ม ทเว": "willem ii",
    "อาร์ฮุส": "aarhus",
    "แรนเดอร์ส": "randers",
    "เบนฟิก้า": "benfica",
    "นาซิอองนาล": "nacional",
    "โบโลญญ่า": "bologna",
    "โรม่า": "roma",
    "คลับบรูซ": "club brugge",
    "เบเวอเรน": "waasland beveren",
    "อาแจ็กซ์": "ajax",
    "เอฟซี อูเทร็คท์": "utrecht",
    "อูเทร็คท์": "utrecht",
    "นอร์ดเจลแลนด์": "nordsjaelland",
    "ลิงบี้": "lyngby",
    "เชลซี": "chelsea",
    "ลิเวอร์พูล": "liverpool",
    "แอสตัน วิลล่า": "aston villa",
    "คริสตัล พาเลซ": "crystal palace",
    "บอร์นมัธ": "bournemouth",
    "ฮัลล์ ซิตี้": "hull city",
    "ไบเออร์ 04 เลเวอร์คูเซ่น": "bayer leverkusen",
    "เลเวอร์คูเซ่น": "bayer leverkusen",
    "โบรุสเซีย มึนเช่นกลัดบัค": "borussia monchengladbach",
    "มึนเช่นกลัดบัค": "borussia monchengladbach",
    "อาร์เบ ไลป์ซิก": "rb leipzig",
    "ไลป์ซิก": "rb leipzig",
    "ไมนซ์ 05": "mainz 05",
    "ไมนซ์": "mainz 05",
    "มอนซ่า 1912": "monza",
    "มอนซ่า": "monza",
    "โทริน่า": "torino",
    "โฟรซิโนเน่": "frosinone",
    "อินเตอร์ มิลาน": "inter",
}

TEAM_ALIASES = {
    "top oss": ["fc oss", "oss"],
    "almere city": ["almere city fc"],
    "juventus": ["juventus fc"],
    "sassuolo": ["us sassuolo", "sassuolo calcio"],
    "bristol city": ["bristol city fc"],
    "swansea city": ["swansea", "swansea city afc"],
    "freiburg": ["sc freiburg"],
    "hoffenheim": ["tsg hoffenheim", "1899 hoffenheim", "tsg 1899 hoffenheim"],
    "napoli": ["ssc napoli"],
    "lecce": ["us lecce"],
    "as monaco": ["monaco", "as monaco fc"],
    "angers": ["angers sco"],
    "paris saint germain": ["psg", "paris sg"],
    "le mans": ["le mans fc"],
    "fc porto": ["porto"],
    "santa clara": ["cd santa clara"],
    "feyenoord": ["feyenoord rotterdam"],
    "willem ii": ["willem ii tilburg"],
    "aarhus": ["agf", "agf aarhus"],
    "randers": ["randers fc"],
    "benfica": ["sl benfica"],
    "nacional": ["cd nacional"],
    "bologna": ["bologna fc"],
    "roma": ["as roma"],
    "club brugge": ["club brugge kv", "brugge"],
    "ajax": ["afc ajax"],
    "utrecht": ["fc utrecht"],
    "nordsjaelland": ["fc nordsjaelland"],
    "lyngby": ["lyngby bk"],
    "bayer leverkusen": ["leverkusen"],
    "borussia monchengladbach": ["monchengladbach", "gladbach"],
    "rb leipzig": ["leipzig", "rasenballsport leipzig"],
    "mainz 05": ["mainz", "fsv mainz 05"],
    "monza": ["ac monza"],
    "frosinone": ["frosinone calcio"],
    "inter": ["inter milan", "internazionale"],
    "manchester united": ["man utd", "man united"],
    "manchester city": ["man city"],
    "tottenham hotspur": ["tottenham", "spurs"],
    "newcastle united": ["newcastle", "newcastle utd"],
    "west ham united": ["west ham"],
    "wolverhampton wanderers": ["wolves", "wolverhampton"],
    "brighton hove albion": [
        "brighton",
        "brighton and hove albion",
        "brighton & hove albion",
    ],
    "nottingham forest": ["nottm forest", "nott'm forest", "nottingham"],
    "crystal palace": ["palace"],
    "leicester city": ["leicester"],
    "ipswich town": ["ipswich"],
    "bournemouth": ["afc bournemouth"],
    "brentford": ["brentford fc"],
    "fulham": ["fulham fc"],
    "everton": ["everton fc"],
    "aston villa": ["villa"],
    "arsenal": ["arsenal fc"],
    "chelsea": ["chelsea fc"],
    "liverpool": ["liverpool fc"],
    "sunderland": ["sunderland afc"],
    "burnley": ["burnley fc"],
    "leeds united": ["leeds", "leeds utd"],
    "sheffield united": ["sheffield utd"],
    "southampton": ["southampton fc"],
}


def _clean_id_str(val) -> str:
  if val is None or pd.isna(val):
    return ""
  s = str(val).strip()
  if not s or s.lower() in {"nan", "none", "nat"}:
    return ""
  if s.endswith(".0"):
    s = s[:-2]
  return s.strip()


def canonical_team_name(name: str) -> str:
  raw_orig = " ".join(str(name or "").replace("*", " ").split()).strip()
  if not raw_orig:
    return ""
  if raw_orig in THAI_TEAM_TO_EN:
    raw = THAI_TEAM_TO_EN[raw_orig]
  else:
    raw = raw_orig.lower()

  raw = raw.replace("&", " ")
  raw = re.sub(r"[^\w\s\u0E00-\u0E7F-]", " ", raw)
  cleaned = " ".join(raw.split()).strip()
  if not cleaned:
    return ""

  if cleaned in TEAM_ALIASES:
    return cleaned
  for canon, aliases in TEAM_ALIASES.items():
    if cleaned == canon or cleaned in aliases:
      return canon

  stripped = CLUB_PREFIX_SUFFIX_RE.sub(" ", cleaned)
  stripped = " ".join(stripped.split()).strip()
  if stripped in TEAM_ALIASES:
    return stripped
  for canon, aliases in TEAM_ALIASES.items():
    if stripped == canon or stripped in aliases:
      return canon
  return stripped or cleaned


def fetch_apifootball_events(
    api_key: str,
    from_date: str,
    to_date: str,
    timeout: int = 20,
):
  if not api_key:
    return []
  params = {
      "action": "get_events",
      "from": from_date,
      "to": to_date,
      "APIkey": api_key,
  }
  resp = requests.get(APIFOOTBALL_BASE_URL, params=params, timeout=timeout)
  resp.raise_for_status()
  data = resp.json()
  return data if isinstance(data, list) else []


def _extract_finished_score(ev: dict) -> str:
  status = str(ev.get("match_status", "")).strip().upper()
  is_live = str(ev.get("match_live", "")).strip() == "1"
  if is_live and status not in FINISHED_STATUSES:
    return ""
  if status and status not in FINISHED_STATUSES:
    return ""

  h_goal = str(ev.get("match_hometeam_ft_score", "")).strip()
  a_goal = str(ev.get("match_awayteam_ft_score", "")).strip()
  if h_goal == "" or a_goal == "":
    h_goal = str(ev.get("match_hometeam_score", "")).strip()
    a_goal = str(ev.get("match_awayteam_score", "")).strip()

  if h_goal.isdigit() and a_goal.isdigit():
    return f"{h_goal}-{a_goal}"
  return ""


def sync_football_scores_to_matches(
    df_matches: pd.DataFrame,
    api_key: str,
    from_date: str,
    to_date: str,
):
  if df_matches is None or df_matches.empty:
    return df_matches, 0

  events = fetch_apifootball_events(
      api_key=api_key,
      from_date=from_date,
      to_date=to_date,
  )
  if not events:
    return df_matches.copy(), 0

  by_match_id = {}
  by_pair = {}
  for ev in events:
    res_str = _extract_finished_score(ev)
    if not res_str:
      continue
    ev_id = _clean_id_str(ev.get("match_id", ""))
    h_canon = canonical_team_name(ev.get("match_hometeam_name", ""))
    a_canon = canonical_team_name(ev.get("match_awayteam_name", ""))
    if ev_id and ev_id not in by_match_id:
      by_match_id[ev_id] = res_str
    if h_canon and a_canon and (h_canon, a_canon) not in by_pair:
      by_pair[(h_canon, a_canon)] = res_str

  out_df = df_matches.copy()
  for col in out_df.columns:
    if pd.api.types.is_integer_dtype(out_df[col]):
      out_df[col] = out_df[col].astype("object")

  if "result" not in out_df.columns:
    out_df["result"] = ""
  out_df["result"] = out_df["result"].astype("object")

  if "match_id" in out_df.columns:
    out_df["match_id"] = out_df["match_id"].apply(_clean_id_str).astype("object")

  updated_count = 0
  for idx, row in out_df.iterrows():
    cur_res = str(row.get("result", "")).strip()
    if cur_res and cur_res != "-":
      continue

    mid = _clean_id_str(row.get("match_id", ""))
    h_canon = canonical_team_name(row.get("home_team", ""))
    a_canon = canonical_team_name(row.get("away_team", ""))

    matched_res = ""
    if mid and mid in by_match_id:
      matched_res = by_match_id[mid]
    elif h_canon and a_canon and (h_canon, a_canon) in by_pair:
      matched_res = by_pair[(h_canon, a_canon)]

    if matched_res:
      out_df.at[idx, "result"] = matched_res
      updated_count += 1

  return out_df, updated_count
