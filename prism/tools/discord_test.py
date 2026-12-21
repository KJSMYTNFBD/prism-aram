"""Discord 狀態測試（不開主程式時用）：送出「4 個海克斯都讀到」的假對局狀態，維持一段時間後清掉。
    .venv/Scripts/python.exe tools/discord_test.py [秒數]
主程式開著時，改用設定選單裡的「傳送測試狀態到 Discord」即可（兩邊同時連會互相覆蓋）。"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from prism.data import DATASET  # noqa: E402
from prism.discord_rpc import build_activity  # noqa: E402
from prism.hub import Hub  # noqa: E402
from prism.settings import SETTINGS_STORE  # noqa: E402


def main() -> None:
    hold = int(sys.argv[1]) if len(sys.argv) > 1 else 180
    DATASET.load()
    h = Hub()
    try:
        import requests
        h._ddragon = requests.get("https://ddragon.leagueoflegends.com/api/versions.json", timeout=10).json()[0]
    except Exception:
        pass
    act = build_activity(h.demo_view())
    print(json.dumps(act, ensure_ascii=False, indent=1), flush=True)

    from pypresence import Presence
    rpc = Presence(SETTINGS_STORE.get("discordClientId"))
    rpc.connect()
    rpc.update(**act)
    print(f"已送出，維持 {hold} 秒", flush=True)
    time.sleep(hold)
    rpc.clear()
    rpc.close()
    print("已清除", flush=True)


if __name__ == "__main__":
    main()
