"""Discord 拼圖測試：產生示範拼圖（4 個海克斯、2 個＋1 個認不出來），存到 scratch 給人看。
    .venv/Scripts/python.exe tools/rp_preview.py
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from prism import rp_image  # noqa: E402
from prism.data import DATASET  # noqa: E402
from prism.discord_rpc import build_activity, with_collage  # noqa: E402
from prism.hub import Hub  # noqa: E402

OUT = Path(os.environ.get("TMPDIR", "."))


def main():
    DATASET.load()
    v = Hub().demo_view()
    act = with_collage(build_activity(v), v, "https://example.ts.net:10000")
    print(json.dumps(act, ensure_ascii=False, indent=1))
    picks = v["augments"]["picks"]
    (OUT / "rp_4.png").write_bytes(rp_image.compose(picks))
    (OUT / "rp_2.png").write_bytes(rp_image.compose([picks[0], {"id": None, "name": "？"}]))
    print(OUT / "rp_4.png")


if __name__ == "__main__":
    main()
