"""仅在当前用户目录保存设置和历史。"""

import sqlite3, json
from pathlib import Path

DEFAULT = dict(
    digits=8,
    copy=14,
    style="自动",
    trim=True,
    dark=False,
    hotkey="Ctrl+Alt+O",
    opacity=97,
    last={},
    favorites=[],
    order=[],
)


class Store:
    def __init__(self, path: Path):
        path.mkdir(exist_ok=True, parents=True)
        self.file = path / "settings.json"
        self.cfg = json.loads(json.dumps(DEFAULT))
        try:
            self.cfg.update(json.loads(self.file.read_text("utf8")))
        except (OSError, ValueError):
            pass
        self.db = sqlite3.connect(path / "history.sqlite")
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS calc (id INTEGER PRIMARY KEY, stamp TEXT, title TEXT, body TEXT)"
        )

    def save(self) -> None:
        """原子写入 JSON 配置。"""
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(self.cfg, ensure_ascii=False, allow_nan=False, indent=2), "utf8"
        )
        tmp.replace(self.file)

    def add(self, title: str, snapshot: dict) -> None:
        """保存一次已确认的计算，相邻相同记录去重。"""
        body = json.dumps(snapshot, ensure_ascii=False, sort_keys=True, allow_nan=False)
        with self.db:
            if self.db.execute(
                "SELECT body FROM calc ORDER BY id DESC LIMIT 1"
            ).fetchone() != (body,):
                self.db.execute(
                    "INSERT INTO calc(stamp,title,body) VALUES(datetime('now','localtime'),?,?)",
                    (title, body),
                )

    def search(self, query: str = "") -> list:
        """按模块、时间、数值、单位查询。"""
        return [
            (i, t, n, json.loads(b))
            for i, t, n, b in self.db.execute(
                "SELECT * FROM calc WHERE instr(lower(stamp||title||body),lower(?))>0 ORDER BY id DESC",
                (query,),
            )
        ]

    def delete(self, index: int | None) -> None:
        """按主键删除。传入 None 清空。"""
        with self.db:
            self.db.execute("DELETE FROM calc WHERE ? IS NULL OR id=?", (index, index))
