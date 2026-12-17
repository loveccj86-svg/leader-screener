"""시황 일기 대화 원문을 잠가서 docs/diary/raw/날짜.json 으로 저장

python -m screener.diary_raw 2026-12-17 "원문파일.md" ["둘째파일.md" ...]
- docs/diary/lock.json 의 공개키로 잠그므로 비밀번호가 필요 없고, 여기서는 다시 열 수도 없다
- 저장소는 공개다. 잠그지 않은 원문을 저장소 폴더에 두거나 커밋하지 않는다
필요: pip install cryptography
"""
import base64
import json
import os
import re
import sys
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ROOT = Path(__file__).resolve().parent.parent


def lock_text(text, lock):
    b64 = lambda b: base64.b64encode(b).decode()  # noqa: E731
    pub = serialization.load_der_public_key(base64.b64decode(lock["pub"]))
    key, iv = AESGCM.generate_key(256), os.urandom(12)
    oaep = padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)
    return {"v": 1, "k": b64(pub.encrypt(key, oaep)), "iv": b64(iv), "ct": b64(AESGCM(key).encrypt(iv, text.encode("utf-8"), None))}


def main(argv):
    if len(argv) < 2 or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", argv[0]):
        print(__doc__)
        return 2
    files = [Path(f).resolve() for f in argv[1:]]
    if any(ROOT in f.parents for f in files):
        print("원문 파일이 공개 저장소 폴더 안에 있어요. 밖으로 옮긴 뒤 다시 실행하세요.")
        return 2
    d = ROOT / "docs" / "diary"
    lock = json.loads((d / "lock.json").read_text(encoding="utf-8"))
    text = "\n\n――――――――\n\n".join(f.read_text(encoding="utf-8-sig").strip() for f in files)
    (d / "raw").mkdir(exist_ok=True)
    (d / "raw" / f"{argv[0]}.json").write_text(json.dumps(lock_text(text, lock)) + "\n", encoding="utf-8")
    print(f"{argv[0]} 원문을 잠가서 저장했어요 ({len(text):,}자)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
