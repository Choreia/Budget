"""v58 の通し試験：請求書・レシートの読み取り（名波さん 2026-12-08）。
gas-mock は Gemini の API を呼ばずに決まった答えを返す（OCR_REAL_KEY を渡したときだけ本物へ）。
見るもの：書き込み役が古い版・鍵なしならボタンが出ない／経理だけが設定画面から鍵を入れられ、使えない鍵は弾く／空の欄だけ埋まり、違う値は上書きを選べる／
写真は JPEG に縮めて、PDF はそのまま送る。flash-lite は考える量 MINIMAL。gas-mock はこの試験が自分で起動・停止する（8787 番を空けておくこと）。"""
import os, subprocess, sys, time
sys.path.insert(0, '/data/m2labo/choreia-budget/tools')
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw, ImageFont
import manual_rig as R, demo_data as D

ROOT = '/data/m2labo/choreia-budget'
OUT = R.CACHE / 'ocr'; OUT.mkdir(parents=True, exist_ok=True)
FONT = '/home/ubuntu/.local/share/fonts/oxi-candidates/NotoSansJP[wght].ttf'

def sample(path, lines):
    im = Image.new('RGB', (620, 60 + 44 * len(lines)), 'white'); d = ImageDraw.Draw(im)
    for i, t in enumerate(lines): d.text((30, 30 + 44 * i), t, font=ImageFont.truetype(FONT, 26), fill='black')
    im.save(path)
sample(OUT / 'receipt.jpg', ['ホームセンター みなみ', '登録番号 T5120001003456', '合計 ¥4,324'])
sample(OUT / 'invoice.pdf', ['請求書', '株式会社サンプルクラウド', 'ご請求金額 ¥66,000'])
OLD = OUT / 'Code_v5.gs'
subprocess.run('git show cb6b163:apps-script/Code.gs > ' + str(OLD), shell=True, cwd=ROOT, check=True)

def mock(code=None):
    env = dict(os.environ, **({'CODE_GS': str(code)} if code else {}))
    p = subprocess.Popen(['node', 'tools/gas-mock.js', '8787'], cwd=ROOT, env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.5); D.seed(); return p

def login(pw, who, files=True):
    t = R.Take(pw, R.FakeDrive(D.CONFIG, D.PEOPLE), who, '', R.CACHE/'video', R.CACHE/'shots', 'ocr')
    t.goto(); t.click('#btn-signin'); t.page.locator('#appmain').wait_for(state='visible', timeout=30000); t.idle(2000)
    if files:
        t.tab('apply'); t.page.set_input_files('#f-files', [str(OUT / 'receipt.jpg'), str(OUT / 'invoice.pdf')]); t.idle(500)
    return t

with sync_playwright() as pw:
    p = mock(OLD)
    try:
        t = login(pw, D.SATO); print('古い書き込み役(v5) : 読み取るボタン', t.page.locator('[data-ocr]').count(), '個'); t.close()
    finally:
        p.terminate(); p.wait()
    p = mock()
    try:
        t = login(pw, D.SATO); print('鍵なし             : 読み取るボタン', t.page.locator('[data-ocr]').count(), '個')
        print('一般ユーザが鍵を入れる :', R.gas_call('ocrkey', D.SATO, key='good').get('error'))
        t.close()
        # 経理が設定画面から鍵を入れる
        t = login(pw, D.KEIRI, files=False); pg = t.page; t.tab('settings'); t.idle(500)
        print('設定画面(鍵なし)   :', pg.locator('#ocr-key').count(), '欄 /', 'あり' if '鍵がありません' in pg.inner_text('#settings') else 'なし')
        pg.fill('#ocr-key', 'bad'); pg.click('#btn-ocr-key'); t.idle(1500)
        print('使えない鍵         :', pg.locator('#toast').inner_text())
        pg.fill('#ocr-key', 'AQ.dummy-good-Tjww'); pg.click('#btn-ocr-key'); t.idle(2500)
        print('使える鍵           :', pg.locator('#toast').inner_text(), '/', pg.inner_text('#settings').split('読み取り（Gemini）')[1].split('鍵を入れると')[0].strip())
        props = R.gas_local('/__dump')['props']
        print('書き込み役に入った :', 'GEMINI_API_KEY' in props, '/ 設定ファイルに鍵:', 'Tjww' in str(t.drive.config) if hasattr(t, 'drive') else '-')
        t.close()
        t = login(pw, D.SATO); pg = t.page
        print('鍵あり             : 読み取るボタン', pg.locator('[data-ocr]').count(), '個')
        pg.fill('#f-vendor', 'ちがう店')
        pg.locator('[data-ocr]').first.click(); pg.locator('#ocrbox .ocrres').wait_for(timeout=15000)
        print('埋めた欄           :', {k: pg.input_value(k) for k in ('#f-name', '#f-invoice', '#f-gross', '#f-net')})
        print('入っていた購入先   :', pg.input_value('#f-vendor'), '（変えない）')
        print('証憑の種類         :', pg.locator('#filebox select').first.input_value())
        pg.click('#btn-ocr-over'); t.idle(300)
        print('上書きを選んだ後   :', pg.input_value('#f-vendor'))
        pg.locator('[data-ocr]').nth(1).click(); pg.locator('#ocrbox .ocrres').wait_for(timeout=15000); t.idle(300)
        print('送った形           :', R.gas_local('/__dump')['ocr'])
        t.close()
    finally:
        p.terminate(); p.wait()
