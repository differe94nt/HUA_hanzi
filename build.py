#!/usr/bin/env python3
"""把 content/config.js 嵌進 src/tasks.html，產生兩個可以直接使用的網站。

    python3 build.py          # 產生 dist/part1.html 與 dist/part2.html
    python3 build.py --check  # 只檢查產出是否已是最新

產出：
  dist/part1.html   網站 1：階段 1–3（人工字形分析、引導 AI、試玩比較）＋教師端
  dist/part2.html   網站 2：階段 4–5（回饋修正、學到的一件事情）＋教師端
  dist/editor.html  HTML 編輯器：打開、修改、預覽、下載學生的遊戲
兩個網站用同一份原始碼，只差 window.HZ_PART。
"""
import re, sys, pathlib, subprocess, shutil, json

ROOT = pathlib.Path(__file__).resolve().parent
CONFIG = ROOT / 'content' / 'config.js'
SRC = ROOT / 'src' / 'tasks.html'
CONFIG_TAG = '<script src="../content/config.js"></script>'
TITLE_TAG = '<title>部件拼拼看任務單</title>'
PARTS = {1: 'dist/part1.html', 2: 'dist/part2.html'}
EDITOR_SRC = ROOT / 'src' / 'editor.html'
EDITOR_DIST = 'dist/editor.html'

def check_config(config: str):
    """有 node 的話，檢查設定檔：語法、每個主題都有部首、每一組都分到主題、prompt 範本的代號都認得。"""
    node = shutil.which('node')
    if not node:
        return
    js = ('global.window={};' + config + ';const c=window.HZ_CONFIG;'
          'const out={groups:c.totalGroups,themes:(c.themes||[]).map(t=>({id:t.id,rad:t.rad||"",groups:t.groups||[]})),'
          'tpl:((c.promptStep1||"")+(c.promptStep2||"")).match(/\\{\\w+\\}/g)||[]};'
          'console.log(JSON.stringify(out))')
    r = subprocess.run([node, '-e', js], capture_output=True, text=True)
    if r.returncode:
        sys.exit('content/config.js 有語法錯誤：\n' + r.stderr)
    info = json.loads(r.stdout)
    ids = [t['id'] for t in info['themes']]
    if len(ids) != len(set(ids)):
        sys.exit('themes 裡有重複的 id')
    for t in info['themes']:
        if not t['rad'].strip():
            sys.exit(f"主題 {t['id']} 沒有寫部首（rad）")
    unknown = sorted(set(info['tpl']) - {'{level}', '{theme}', '{goals}', '{data}', '{rules}', '{games}', '{extra}', '{levels}'})
    if unknown:
        sys.exit('promptStep1／promptStep2 裡有不認得的代號：' + '、'.join(unknown))
    covered = [g for t in info['themes'] for g in t['groups']]
    dup = sorted({g for g in covered if covered.count(g) > 1})
    if dup:
        print('注意：這些組別分到不只一個主題，會用第一個：', dup)
    missing = [g for g in range(1, info['groups'] + 1) if g not in covered]
    if missing:
        print('注意：這些組別沒有分到主題，會依組號輪流分配：', missing)

def build() -> dict:
    config = CONFIG.read_text(encoding='utf-8').strip('\n')
    check_config(config)
    html = SRC.read_text(encoding='utf-8')
    for tag in (CONFIG_TAG, TITLE_TAG):
        if tag not in html:
            sys.exit(f'src/tasks.html 裡沒有 {tag}')
    out = {}
    for part, dist in PARTS.items():
        inline = f'<script>window.HZ_PART={part};</script>\n<script>\n{config}\n</script>'
        page = html.replace(CONFIG_TAG, inline, 1)
        page = page.replace(TITLE_TAG, f'<title>部件拼拼看任務單 · 網站 {part}</title>', 1)
        out[dist] = page
    # HTML 編輯器（學生下載 HTML 後繼續修改用）：只需要設定檔裡的設計者資訊
    ed = EDITOR_SRC.read_text(encoding='utf-8')
    if CONFIG_TAG not in ed:
        sys.exit(f'src/editor.html 裡沒有 {CONFIG_TAG}')
    out[EDITOR_DIST] = ed.replace(CONFIG_TAG, f'<script>\n{config}\n</script>', 1)
    return out

def syntax_check(path: pathlib.Path):
    """有 node 的話，把每個 <script> 區塊抓出來檢查語法。"""
    node = shutil.which('node')
    if not node:
        return
    html = path.read_text(encoding='utf-8')
    for i, js in enumerate(re.findall(r'<script>(.*?)</script>', html, re.S)):
        tmp = path.with_suffix(f'.check{i}.js')
        tmp.write_text(js, encoding='utf-8')
        try:
            subprocess.run([node, '--check', str(tmp)], check=True)
        finally:
            tmp.unlink()

def main():
    out = build()
    if '--check' in sys.argv:
        stale = [p for p, s in out.items() if not (ROOT / p).exists() or (ROOT / p).read_text(encoding='utf-8') != s]
        if stale:
            sys.exit('這些檔案不是最新的，請執行 python3 build.py：\n  ' + '\n  '.join(stale))
        print('產出都是最新的。')
        return
    for p, s in out.items():
        path = ROOT / p
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(s, encoding='utf-8')
        syntax_check(path)
        print(f'寫入 {p}  ({len(s.encode("utf-8"))//1024} KB)')

if __name__ == '__main__':
    main()
