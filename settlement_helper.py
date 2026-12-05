import re


def extract_slip_id_from_choice(choice_text: str) -> str:
    """ดึงรหัสสลิป เช่น SLIP_48C4FF56 ออกจากข้อความในคอลัมน์ choice"""
    if not choice_text:
        return ""
    m = re.search(r"\[(SLIP_[^\]]+)\]", str(choice_text))
    return m.group(1).strip() if m else ""


def resolve_slip_outcome(
    any_full_loss: bool,
    any_pending: bool,
    any_half_win: bool,
    any_half_loss: bool,
    slip_stake: float,
    actual_mult: float,
):
    """
    คืนค่า: (slip_result_text, actual_payout_text, actual_payout_num, is_settled)
    กติกาหลัก: ถ้ามีคู่แพ้เต็ม (any_full_loss = True) ให้ตัดบิลเป็น 'แพ้' ทันที
    ไม่ต้องรอคู่ที่เหลือในบิลชุด
    """
    if any_full_loss:
        return "แพ้", "0.00", 0.0, True

    if any_pending:
        return "รอผลครบ", "-", 0.0, False

    actual_payout_num = round(float(slip_stake) * float(actual_mult), 2)
    actual_payout_text = f"{actual_payout_num:,.2f}"

    if any_half_loss and any_half_win:
        slip_result_text = "ได้ครึ่ง / เสียครึ่ง"
    elif any_half_loss:
        slip_result_text = "เสียครึ่ง"
    elif any_half_win:
        slip_result_text = "ชนะครึ่ง"
    elif actual_payout_num > float(slip_stake) + 1e-6:
        slip_result_text = "ชนะ"
    elif abs(actual_payout_num - float(slip_stake)) <= 1e-6:
        slip_result_text = "เสมอ / คืนทุน"
    else:
        slip_result_text = "เสียครึ่ง"

    return slip_result_text, actual_payout_text, actual_payout_num, True


def build_slip_backup_status_map(df_bets, evaluate_fn, match_lookup, strip_fn):
    """
    สร้าง dict เก็บสถานะสรุปของแต่ละ slip_group เพื่อนำไปเขียนลงคอลัมน์ settled_result
    เป็นข้อมูลแบ็กอัปสำรองใน Google Sheets
    """
    if df_bets is None or df_bets.empty:
        return {}

    status_by_group = {}
    for g_key, grp in df_bets.groupby("slip_group", sort=False):
        any_full_loss = False
        any_pending = False
        any_half_win = False
        any_half_loss = False
        actual_mult = 1.0

        stakes_list = [float(x) for x in grp["stake_num"].tolist()]
        non_zero_stakes = [x for x in stakes_list if x > 0]
        slip_stake = float(non_zero_stakes[0]) if non_zero_stakes else 0.0

        for _, item in grp.iterrows():
            mid = str(item.get("match_id_str", "")).strip()
            clean_choice = str(item.get("choice_str", "")).strip()
            saved_title = str(item.get("saved_title_str", "")).strip()
            saved_res = str(item.get("saved_res_str", "")).strip()

            m_row = match_lookup.get(mid)
            board_title = ""
            board_res = ""
            if m_row is not None:
                ht = strip_fn(m_row.get("home_team", ""))
                at = strip_fn(m_row.get("away_team", ""))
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

            st_code, _, _, leg_mult = evaluate_fn(effective_res, clean_choice)
            if st_code == "PENDING":
                any_pending = True
            else:
                if st_code == "L":
                    any_full_loss = True
                if st_code == "HW":
                    any_half_win = True
                if st_code == "HL":
                    any_half_loss = True
                actual_mult *= leg_mult

        slip_text, _, _, _ = resolve_slip_outcome(
            any_full_loss=any_full_loss,
            any_pending=any_pending,
            any_half_win=any_half_win,
            any_half_loss=any_half_loss,
            slip_stake=slip_stake,
            actual_mult=actual_mult,
        )
        status_by_group[g_key] = slip_text

    return status_by_group
