# -*- coding: utf-8 -*-
"""唐詩小耳朵：批次生成 MP3（使用免費的 edge-tts，台灣女聲「曉臻」）
用法：
  pip install edge-tts
  python generate_audio.py              # 生成 poems.txt 裡所有缺少的音檔（已存在的會略過）
  python generate_audio.py --only 49    # 只生成第49首
  python generate_audio.py --only 1-5,49
  python generate_audio.py --force      # 全部重新生成
  python generate_audio.py --dry        # 只列出會生成哪些檔案，不真的生成
"""
import argparse, asyncio, os, re, sys

def parse_only(s):
    out = set()
    for tok in re.split(r"[\s,，、.]+", s or ""):
        if not tok: continue
        m = re.match(r"^(\d+)-(\d+)$", tok)
        if m: out.update(range(int(m[1]), int(m[2]) + 1))
        elif tok.isdigit(): out.add(int(tok))
    return out

def load(path):
    poems = []
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#"): continue
        q = line.split("|")
        if len(q) < 5 or not q[0].isdigit(): continue
        lines = q[4].split(",")
        fix = q[5].split(",") if len(q) > 5 and q[5].strip() else []
        poems.append(dict(n=int(q[0]), t=q[1], d=q[2], a=q[3], x=lines, fix=fix))
    return poems

def jobs(p):
    n = p["n"]; i = f"{n:03d}"
    title = re.sub(r"[（(]([^）)]*)[）)]", r"，\1", p["t"])
    dyn = "唐朝" if p["d"] == "唐" else "宋朝"
    yield f"{i}_n.mp3", str(n)
    yield f"{i}_t.mp3", title + "。"
    yield f"{i}_w.mp3", f"{dyn}，{p['a']}。"
    for k, line in enumerate(p["x"], 1):
        txt = p["fix"][k - 1] if k - 1 < len(p["fix"]) and p["fix"][k - 1].strip() else line
        yield f"{i}_{k}.mp3", txt + ("。" if k % 2 == 0 else "，")

async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--voice", default="zh-TW-HsiaoChenNeural")  # 女聲：曉臻；另一支女聲：zh-TW-HsiaoYuNeural
    ap.add_argument("--rate", default="-20%")  # 網頁預設語速 0.8，對應 -20%
    ap.add_argument("--out", default="audio")
    a = ap.parse_args()
    only = parse_only(a.only)
    base = os.path.dirname(os.path.abspath(__file__))
    poems = [p for p in load(os.path.join(base, "poems.txt")) if not only or p["n"] in only]
    os.makedirs(os.path.join(base, a.out), exist_ok=True)
    todo = []
    for p in poems:
        for name, text in jobs(p):
            path = os.path.join(base, a.out, name)
            if a.force or not os.path.exists(path): todo.append((path, text))
    print(f"共 {len(todo)} 個音檔需要生成")
    if a.dry:
        for path, text in todo[:20]: print(os.path.basename(path), text)
        return
    import edge_tts
    sem = asyncio.Semaphore(4); fail = []
    async def one(path, text):
        async with sem:
            for t in range(4):
                try:
                    await edge_tts.Communicate(text, a.voice, rate=a.rate).save(path)
                    print("OK ", os.path.basename(path)); return
                except Exception as e:
                    await asyncio.sleep(2 * (t + 1))
            fail.append(path); print("失敗", os.path.basename(path))
            if os.path.exists(path): os.remove(path)
    await asyncio.gather(*(one(p, t) for p, t in todo))
    print("完成。失敗：", len(fail), "個" + ("，請再執行一次本程式（會自動補缺的）" if fail else ""))

if __name__ == "__main__":
    asyncio.run(main())
