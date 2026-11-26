from __future__ import annotations


def report(stage: str, index: int, total: int, scene_id: str, title: str, message: str) -> None:
    print(f"[{stage} {index}/{total}] {scene_id} {title} — {message}", flush=True)
