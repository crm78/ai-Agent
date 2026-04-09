# app/user_db.py
import aiosqlite
import json
from datetime import date
from typing import Dict, Any, List

DB_PATH = "./user_data.db"

async def init_db():
    """初始化数据库表"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('''
            CREATE TABLE IF NOT EXISTS user_profile (
                thread_id TEXT PRIMARY KEY,
                profile TEXT,
                meals TEXT,
                check_ins TEXT
            )
        ''')
        await db.commit()

async def load_document(thread_id: str) -> Dict[str, Any]:
    """加载用户文档"""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            'SELECT profile, meals, check_ins FROM user_profile WHERE thread_id = ?',
            (thread_id,)
        )
        row = await cursor.fetchone()
        if not row:
            return {"profile": {}, "meals": [], "check_ins": []}
        profile = json.loads(row[0]) if row[0] else {}
        meals = json.loads(row[1]) if row[1] else []
        check_ins = json.loads(row[2]) if row[2] else []
        return {"profile": profile, "meals": meals, "check_ins": check_ins}

async def save_document(thread_id: str, doc: Dict[str, Any]):
    """保存用户文档"""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('''
            INSERT OR REPLACE INTO user_profile (thread_id, profile, meals, check_ins)
            VALUES (?, ?, ?, ?)
        ''', (
            thread_id,
            json.dumps(doc["profile"], ensure_ascii=False),
            json.dumps(doc["meals"], ensure_ascii=False),
            json.dumps(doc["check_ins"], ensure_ascii=False)
        ))
        await db.commit()

def today_str() -> str:
    return date.today().isoformat()