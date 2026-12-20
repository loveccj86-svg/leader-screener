"""백테스트 장부에 카드 1장 넣기.

    python tools/add_backtest.py card.json 보고서.md 차트1.html [차트2.html ...]

검사 → docs/backtests/reports/ 로 복사 → backtests.json 갱신 → 커밋. 푸시는 물어본다.
하나라도 걸리면 아무 파일도 바꾸지 않고 멈춘다.
"""
import base64
import json
import re
import shutil
import subprocess
import sys
import zlib
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "docs" / "backtests"
MAX_BYTES = 100 * 1000 * 1000
REQUIRED = ("id", "date", "title", "idea", "source", "markets", "verdict", "key", "conclusion", "sketch")
VERDICTS = ("use", "cond", "no", "ref")
INTUITION = ("맞음", "반반", "틀림", None)

# 공개 저장소라 넣으면 안 되는 것
RULES = [
    ("키·토큰", r"sk-ant-|AKIA[0-9A-Z]{12}|gh[pousr]_[A-Za-z0-9]{20}|github_pat_|AIza[\w-]{30}|bot\d{6,}:[\w-]{20}"
              r"|(?<!\d)\d{8,10}:[A-Za-z0-9_-]{35}|BEGIN [A-Z ]*PRIVATE KEY|RB_API_TOKEN|chat_id"),
    ("계좌번호", r"(?<![\d-])\d{8}-\d{2}(?![\d-])|계좌번호\s*[:=]?\s*\d"),
    ("서버·배포 주소", r"sslip\.io|/rbapi|\b[\w-]+\.(?:vercel\.app|netlify\.app|workers\.dev|pages\.dev|trycloudflare\.com"
                  r"|ngrok(?:-free)?\.(?:io|app)|duckdns\.org)"
                  r"|(?<![\d.])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![\d.])"),
    ("claude.ai·artifact 주소", r"claude\.ai|claude\.site|artifact\s*:\s*(?!\(별도 보관\))\S"),
    ("이메일", r"(?<![\w.+-])[\w.+-]{1,40}@[\w-]+\.[A-Za-z]{2,}"),
    ("회사 업무", r"_업무(?:\.md|\b)"),
    ("유료 강의", r"핸드레이크|유료 ?강의|강의 ?자료|강의록|수강생"),
]
BLOB = re.compile(r"[A-Za-z0-9+/]{200,}={0,2}")


def unpack(blob):
    """차트 html 안에 압축해 둔 데이터를 푼다. 못 풀면 None."""
    raw = base64.b64decode(blob + "=" * (-len(blob) % 4))
    for wbits in (31, 15, -15):
        try:
            return zlib.decompress(raw, wbits).decode("utf-8", "replace")
        except zlib.error:
            pass
    return None


def scan(name, text):
    """걸린 줄을 '파일:줄 [종류] 앞뒤 글' 목록으로 돌려준다."""
    parts = [(name, BLOB.sub("", text))]
    for blob in BLOB.findall(text):
        inner = unpack(blob)
        if inner is None:
            print(f"경고: {name} 안에 풀 수 없는 데이터 덩어리가 있어 그 부분은 검사하지 못했습니다")
        else:
            parts.append((name + " (압축 데이터)", inner))
    out = []
    for where, body in parts:
        for no, line in enumerate(body.splitlines(), 1):
            for kind, pat in RULES:
                for m in re.finditer(pat, line):
                    out.append(f"{where}:{no} [{kind}] …{line[max(0, m.start() - 30):m.end() + 30].strip()}…")
    return out


def sketch_names():
    body = (DIR / "index.html").read_text(encoding="utf-8").split("const SK={", 1)[1].split("\n};", 1)[0]
    return set(re.findall(r"^(\w+):\{", body, re.M))


def check_card(c):
    if not isinstance(c, dict):
        return ["card.json 은 카드 1장({...})이어야 합니다"]
    err = [f"필수 칸 없음: {k}" for k in REQUIRED if not c.get(k)]
    try:
        date.fromisoformat(str(c.get("date")))
        if len(str(c["date"])) != 10:
            raise ValueError
    except ValueError:
        err.append(f"date 는 YYYY-MM-DD: {c.get('date')}")
    if c.get("verdict") not in VERDICTS:
        err.append(f"verdict 는 {'/'.join(VERDICTS)}: {c.get('verdict')}")
    if c.get("intuition") not in INTUITION:
        err.append(f"intuition 은 맞음/반반/틀림/null: {c.get('intuition')}")
    if c.get("markets") and not isinstance(c["markets"], list):
        err.append("markets 는 목록([...])이어야 합니다")
    key = c.get("key")
    if key and not (isinstance(key, dict) and all(key.get(k) for k in ("label", "value", "note"))):
        err.append("key 에는 label·value·note 가 모두 있어야 합니다")
    sk = c.get("sketch")
    if isinstance(sk, str):
        if sk and sk not in sketch_names():
            err.append(f"sketch 이름이 index.html 의 SK 에 없음: {sk}")
    elif sk and not (isinstance(sk, dict) and (sk.get("p") or sk.get("bars"))):
        err.append("sketch 객체에는 p 또는 bars 가 있어야 합니다")
    return err


def plain(p):
    """드라이브 PC 앱이 붙이는 ' (1)' 을 뗀 이름."""
    return re.sub(r" \(\d+\)(?=\.\w+$)", "", p.name)


def git(*a):
    return subprocess.run(["git", "-C", str(ROOT), *a], check=True)


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    card_path, files = Path(argv[0]), [Path(a) for a in argv[1:]]
    err = [f"파일 없음: {p}" for p in [card_path, *files] if not p.is_file()]
    if err:
        print("\n".join(err))
        return 1
    card_text = card_path.read_text(encoding="utf-8-sig")
    try:
        card = json.loads(card_text)
    except json.JSONDecodeError as e:
        print(f"card.json 형식 오류: {e}")
        return 1

    err = check_card(card)
    reports = [p for p in files if p.suffix.lower() == ".md"]
    charts = [p for p in files if p.suffix.lower() == ".html"]
    err += [f".md 나 .html 이 아님: {p.name}" for p in files if p not in reports and p not in charts]
    if not reports:
        err.append("보고서(.md)가 없습니다")
    names = [plain(p) for p in files]
    err += [f"이름이 겹치는 파일: {n}" for n in sorted({n for n in names if names.count(n) > 1})]
    err += [f"100MB 넘음: {p.name}" for p in files if p.stat().st_size > MAX_BYTES]
    if err:
        print("\n".join(err))
        return 1

    hits = scan("card.json", json.dumps(card, ensure_ascii=False, indent=1))
    for p in files:
        hits += scan(p.name, p.read_text(encoding="utf-8", errors="replace"))
    if hits:
        print('보안 검사에 걸려 멈췄습니다. 주소·키는 "(별도 보관)"으로 바꾸고 다시 실행하세요.')
        print("\n".join(hits))
        return 1

    if card["id"] not in [plain(p)[:-3] for p in reports]:
        print(f"참고: id({card['id']})가 보고서 파일 이름과 다릅니다")
    book = DIR / "backtests.json"
    cards = json.loads(book.read_text(encoding="utf-8"))
    replaced = any(c["id"] == card["id"] for c in cards)
    (DIR / "reports").mkdir(exist_ok=True)
    for p in files:
        dst = DIR / "reports" / plain(p)
        if p.resolve() != dst.resolve():
            shutil.copyfile(p, dst)
    card["files"] = {
        "report": [plain(p) for p in reports],
        "charts": [{"name": plain(p), "mb": round(p.stat().st_size / 1e6, 1)} for p in charts],
    }
    cards = [card] + [c for c in cards if c["id"] != card["id"]]
    cards.sort(key=lambda c: c["date"], reverse=True)
    book.write_text(json.dumps(cards, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{'교체' if replaced else '추가'}: {card['title']} (카드 {len(cards)}장)")

    git("add", "docs/backtests")
    if subprocess.run(["git", "-C", str(ROOT), "diff", "--cached", "--quiet", "--", "docs/backtests"]).returncode == 0:
        print("바뀐 내용이 없어 커밋하지 않았습니다")
        return 0
    git("commit", "-q", "-m", f"백테스트 장부: {card['title']}", "--", "docs/backtests")
    branch = subprocess.run(["git", "-C", str(ROOT), "branch", "--show-current"],
                            capture_output=True, text=True, encoding="utf-8").stdout.strip()
    note = " ← main 이라 바로 공개됩니다" if branch == "main" else ""
    try:
        answer = input(f"커밋 완료. {branch} 브랜치를 푸시할까요?{note} [y/N] ")
    except EOFError:  # 물어볼 화면이 없으면 푸시하지 않는다
        answer = ""
        print()
    if answer.strip().lower() == "y":
        git("push", "origin", "HEAD")
    else:
        print(f"푸시는 하지 않았습니다 (나중에: git push origin {branch})")
    return 0


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
