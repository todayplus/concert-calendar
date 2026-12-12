"""크롬·웨일 확장앱 빌드 — 웹앱을 그대로 담아 MV3 확장앱(zip)으로 만든다.

    python3 extension/build.py      (저장소 루트에서)

결과: extension/unpacked/ (압축해제 로드용), extension/dist/*.zip (배포·스토어 업로드용)
"""

CFG = {
    "slug": "concert-calendar",
    "version": "1.0.0",
    "name": "지역별 콘서트 캘린더",
    "short_name": "콘서트",
    "desc": "공연예술통합전산망(KOPIS) 데이터로 지역·장르별 콘서트를 공연일과 예매 오픈일 기준 달력으로 봅니다.",
    "mode": "tab",
    "live": "https://todayplus.github.io/concert-calendar/",
    "page": "index.html",
    "copy": [
        "data"
    ],
    "icon": "extension/shared/app-icon.png",
    "replace": [
        {
            "file": "index.html",
            "old": "fetch('data/concerts.json?v=' + Date.now())",
            "new": "fetch(EXT_LIVE + 'data/concerts.json?v=' + Date.now()).then(r => { if (!r.ok) throw 0; return r; }).catch(() => fetch('data/concerts.json'))"
        },
        {
            "file": "index.html",
            "old": "<button onclick=\"dayModal.close()\">닫기</button>",
            "new": "<button data-ext-close>닫기</button>"
        },
        {
            "file": "index.html",
            "old": "<button onclick=\"modal.close()\">닫기</button>",
            "new": "<button data-ext-close>닫기</button>"
        }
    ]
}


# ---------------------------------------------------------------------------
# 아래는 공통 빌드 코드입니다. 앱마다 위쪽 설정(CFG)만 다릅니다.
# ---------------------------------------------------------------------------
import json, re, shutil, sys, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent          # extension/
APP = HERE.parent                               # 웹앱 저장소 루트
OUT = HERE / 'unpacked'                         # 압축해제 로드용 폴더(빌드 산출물)
DIST = HERE / 'dist'                            # 배포용 zip
SHARED = HERE / 'shared'                        # 확장앱 전용 파일(ext.js 등)


def fail(msg):
    print('빌드 실패:', msg)
    sys.exit(1)


def apply_replacements(name, text):
    for item in CFG.get('replace', []):
        if item['file'] != name:
            continue
        n = text.count(item['old'])
        if n == 0:
            fail(f"{name}: 바꿀 문자열을 찾지 못했습니다 → {item['old'][:60]!r} (웹앱 코드가 바뀌었는지 확인)")
        text = text.replace(item['old'], item['new'])
    return text


def extract_inline_scripts(html):
    """인라인 <script>를 js/inline-N.js 파일로 뺀다(확장앱은 인라인 스크립트를 실행하지 않음)."""
    files = {}
    def repl(m):
        attrs, body = m.group(1) or '', m.group(2)
        if re.search(r'\bsrc\s*=', attrs):
            return m.group(0)
        t = re.search(r'type\s*=\s*["\']([^"\']+)', attrs)
        if t and t.group(1).lower() not in ('text/javascript', 'module', 'application/javascript'):
            return m.group(0)                      # JSON 데이터 등은 그대로 둔다
        name = f'js/inline-{len(files) + 1}.js'
        files[name] = body.strip('\n') + '\n'
        typ = ' type="module"' if t and t.group(1).lower() == 'module' else ''
        return f'<script{typ} src="{name}"></script>'
    html = re.sub(r'<script(\s[^>]*)?>(.*?)</script>', repl, html, flags=re.S)
    return html, files


def check_no_inline_handlers(name, text):
    hits = re.findall(r'\son(?:click|change|input|submit|load|error|keydown|keyup)\s*=\s*["\']', text)
    if hits:
        fail(f'{name}: onclick 같은 인라인 이벤트 속성이 남아 있습니다({len(hits)}곳). CFG["replace"]로 바꿔 주세요.')


def build_page(html):
    html = apply_replacements(CFG['page'], html)
    for pat in [r'\s*<link[^>]+rel=["\']manifest["\'][^>]*>',
                r'\s*<link[^>]+rel=["\']apple-touch-icon["\'][^>]*>',
                r'\s*<link[^>]+rel=["\']icon["\'][^>]*>',
                r'\s*<meta[^>]+name=["\'](?:apple-mobile-web-app-[a-z-]+|mobile-web-app-capable)["\'][^>]*>',
                r'\s*<script[^>]+cloudflareinsights[^>]*>\s*</script>']:
        html = re.sub(pat, '', html, flags=re.I)
    html, scripts = extract_inline_scripts(html)
    head_add = ('\n<link rel="icon" href="icons/icon-32.png" type="image/png">'
                '\n<link rel="stylesheet" href="ext.css">'
                '\n<script src="ext-pre.js"></script>')
    html = re.sub(r'(<meta charset=[^>]*>)', lambda m: m.group(1) + head_add, html, count=1, flags=re.I)
    if 'ext-pre.js' not in html:
        fail('<meta charset>를 찾지 못했습니다')
    html = html.replace('</body>', '<script src="ext.js"></script>\n</body>', 1)
    check_no_inline_handlers(CFG['page'], re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.S))
    for n, body in scripts.items():
        check_no_inline_handlers(n, body)
    return html, scripts


def make_icons(dst):
    from PIL import Image
    src = Image.open(APP / CFG['icon']).convert('RGBA')
    (dst / 'icons').mkdir(parents=True, exist_ok=True)
    for s in (16, 32, 48, 128):
        src.resize((s, s), Image.LANCZOS).save(dst / 'icons' / f'icon-{s}.png')


def manifest():
    icons = {str(s): f'icons/icon-{s}.png' for s in (16, 32, 48, 128)}
    m = {
        'manifest_version': 3,
        'name': CFG['name'],
        'short_name': CFG['short_name'],
        'version': CFG['version'],
        'description': CFG['desc'],
        'icons': icons,
        'action': {'default_title': CFG['name'], 'default_icon': {k: icons[k] for k in ('16', '32', '48')}},
        'homepage_url': CFG['live'],
    }
    if CFG['mode'] == 'popup':
        m['action']['default_popup'] = 'popup.html'
    else:
        m['background'] = {'service_worker': 'background.js'}
    if len(m['description']) > 132:
        fail('설명(desc)은 132자 이하여야 합니다(크롬 웹스토어 기준)')
    return m


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    # 1) 웹앱 파일 복사(필요한 것만)
    for rel in CFG['copy']:
        src = APP / rel
        if not src.exists():
            fail(f'{rel} 파일이 없습니다')
        dst = OUT / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dst)
        elif rel.endswith('.js'):
            text = apply_replacements(rel, src.read_text(encoding='utf-8'))
            check_no_inline_handlers(rel, text)
            dst.write_text(text, encoding='utf-8')
        else:
            shutil.copy(src, dst)
    # 2) 화면(index.html, popup.html)
    html, scripts = build_page((APP / CFG['page']).read_text(encoding='utf-8'))
    for name, body in scripts.items():
        (OUT / name).parent.mkdir(parents=True, exist_ok=True)
        (OUT / name).write_text(body, encoding='utf-8')
    modes = [('tab', 'index.html')] + ([('popup', 'popup.html')] if CFG['mode'] == 'popup' else [])
    for mode, fname in modes:
        page = re.sub(r'<html([^>]*)>', lambda m: f'<html{m.group(1)} data-mode="{mode}">', html, count=1)
        (OUT / fname).write_text(page, encoding='utf-8')
    # 3) 확장앱 전용 파일
    (OUT / 'ext-pre.js').write_text(
        f"// 확장앱에서 웹앱 주소가 필요할 때(공유 링크 등) 쓰는 실제 주소\nvar EXT_LIVE = {json.dumps(CFG['live'])};\n",
        encoding='utf-8')
    shutil.copy(SHARED / 'ext.js', OUT / 'ext.js')
    (OUT / 'ext.css').write_text((SHARED / 'ext.css').read_text(encoding='utf-8') + CFG.get('css', ''), encoding='utf-8')
    if CFG['mode'] == 'tab':
        shutil.copy(SHARED / 'background.js', OUT / 'background.js')
    make_icons(OUT)
    (OUT / 'manifest.json').write_text(json.dumps(manifest(), ensure_ascii=False, indent=2), encoding='utf-8')
    # 4) zip
    DIST.mkdir(exist_ok=True)
    for old in DIST.glob('*.zip'):
        old.unlink()
    zpath = DIST / f"{CFG['slug']}-chrome-whale-v{CFG['version']}.zip"
    with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(OUT.rglob('*')):
            if f.is_file():
                z.write(f, f.relative_to(OUT).as_posix())
    # 홈페이지(todayplus.github.io)는 버전 번호가 없는 고정 이름 zip을 내려받게 한다 — 버전을 올려도 링크가 끊기지 않음
    shutil.copyfile(zpath, DIST / f"{CFG['slug']}-chrome-whale.zip")
    print(f'완료: {zpath.relative_to(APP)} ({zpath.stat().st_size // 1024} KB), 파일 {sum(1 for f in OUT.rglob("*") if f.is_file())}개')


if __name__ == '__main__':
    build()
