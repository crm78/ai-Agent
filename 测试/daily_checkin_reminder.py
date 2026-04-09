import json
import os
from datetime import date
from pathlib import Path
from typing import Any, Dict, List

import requests

# 你的脚本在“测试”目录，所以 parent.parent 回到项目根目录
PROJECT_ROOT = Path(__file__).resolve().parent.parent
USER_DATA_DIR = PROJECT_ROOT / "user_data"
REMINDER_LOG_PATH = USER_DATA_DIR / "reminder_log.json"
REMINDER_TARGETS_PATH = USER_DATA_DIR / "reminder_targets.json"


def load_json(path: Path, default_value: Any) -> Any:
    if not path.exists():
        return default_value
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_user_doc(thread_id: str) -> Dict[str, Any]:
    path = USER_DATA_DIR / f"{thread_id}.json"
    return load_json(path, {})


def should_remind_today(thread_id: str) -> bool:
    """
    True  = 今天需要提醒（今天没有打卡）
    False = 今天不需要提醒（今天已打卡）
    """
    doc = load_user_doc(thread_id)
    check_ins: List[Dict[str, Any]] = doc.get("check_ins") or []
    today = date.today().isoformat()

    for item in check_ins:
        if item.get("date") == today:
            return False
    return True


def load_reminder_log() -> Dict[str, str]:
    """
    reminder_log.json 结构示例:
    {
      "test-001": "2026-04-06"
    }
    """
    data = load_json(REMINDER_LOG_PATH, {})
    if isinstance(data, dict):
        return data
    return {}


def already_sent_today(thread_id: str) -> bool:
    log = load_reminder_log()
    today = date.today().isoformat()
    return log.get(thread_id) == today


def mark_sent_today(thread_id: str) -> None:
    log = load_reminder_log()
    today = date.today().isoformat()
    log[thread_id] = today
    save_json(REMINDER_LOG_PATH, log)


def load_reminder_targets() -> List[Dict[str, Any]]:
    data = load_json(REMINDER_TARGETS_PATH, [])
    if isinstance(data, list):
        return data
    return []


def get_phone_for_thread(thread_id: str) -> str:
    for item in load_reminder_targets():
        if not isinstance(item, dict):
            continue
        if item.get("thread_id") != thread_id:
            continue
        if not item.get("enabled", True):
            return ""
        phone = item.get("phone")
        return str(phone).strip() if phone else ""
    return ""


def send_sms_spug(phone: str, text: str) -> bool:
    """
    使用 Spug 短信接口发送消息。
    环境变量：
    - SPUG_SMS_URL: 短信接口 URL
    - SPUG_TOKEN: Bearer Token
    返回 True 表示发送成功。
    """
    spug_sms_url = os.getenv("SPUG_SMS_URL", "").strip()
    spug_token = os.getenv("SPUG_TOKEN", "").strip()

    if not spug_sms_url:
        print("[SMS] 未配置 SPUG_SMS_URL。")
        return False
    if not spug_token:
        print("[SMS] 未配置 SPUG_TOKEN。")
        return False

    headers = {
        "Authorization": f"Bearer {spug_token}",
        "Content-Type": "application/json",
    }
    payload = {
        "phone": phone,
        "content": text,
    }

    try:
        resp = requests.post(spug_sms_url, json=payload, headers=headers, timeout=10)
        if resp.status_code != 200:
            print(f"[SMS] HTTP失败: {resp.status_code}, body={resp.text}")
            return False

        data = resp.json() if resp.text else {}
        ok = data.get("code") == 0 or data.get("success") is True
        if not ok:
            print(f"[SMS] 业务失败: {data}")
        return ok
    except Exception as e:
        print(f"[SMS] 异常: {e}")
        return False


def run_once(thread_id: str) -> None:
    need_remind = should_remind_today(thread_id)
    if not need_remind:
        print(f"[{thread_id}] 今天已打卡，不发送提醒。")
        return

    if already_sent_today(thread_id):
        print(f"[{thread_id}] 今天已发送过提醒，不重复发送。")
        return

    phone = get_phone_for_thread(thread_id)
    if not phone:
        print(f"[{thread_id}] 未找到可用手机号（或已禁用提醒），跳过发送。")
        return

    sms_text = "今天还没完成减肥打卡，花1分钟记录一下吧，坚持比完美更重要。"
    ok = send_sms_spug(phone, sms_text)
    if ok:
        mark_sent_today(thread_id)
        print(f"[{thread_id}] 发送成功，已记录今日发送日志。")
    else:
        print(f"[{thread_id}] 发送失败，不写入发送日志。")


if __name__ == "__main__":
    test_thread_id = "test-001"
    run_once(test_thread_id)