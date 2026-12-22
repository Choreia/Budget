"""請求書が手元に来ないときの理由と、入っている書類の種類の直しの動作確認。
先に `node tools/gas-mock.js 8787` を起動しておく。本番には触れない。"""
import sys, tempfile
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, str(Path(__file__).resolve().parent))
from playwright.sync_api import sync_playwright
import manual_rig as R, demo_data as D

D.seed()
ok = True
def check(label, cond, got=''):
    global ok; ok = ok and bool(cond)
    print('OK' if cond else 'NG', label, '' if cond else got)
def rows():
    d = R.gas_local('/__dump')['book']['購入']; h = d[0]
    return [dict(zip(h, r + ['']*(len(h)-len(r)))) for r in d[1:]]
def one(**kw): return [r for r in rows() if all(r[k] == v for k, v in kw.items())][-1]

class Chromium:                      # 撮影用の Linux のパスではなく、入っている Chrome を使う
    def __init__(self, c): self.c = c
    def launch(self, **kw): kw.pop('executable_path', None); return Browser(self.c.launch(channel='chrome', **kw))
class Browser:                       # 録画はしない（ffmpeg が要らないように）
    def __init__(self, b): self.b = b
    def new_context(self, **kw):
        kw.pop('record_video_dir', None); kw.pop('record_video_size', None); return self.b.new_context(**kw)
    def close(self): self.b.close()
class PW:
    def __init__(self, pw): self.chromium = Chromium(pw.chromium)

tmp = Path(tempfile.mkdtemp())
pdf = tmp/'IMG_1.pdf'; pdf.write_bytes(b'%PDF-1.4 test')
def login(pw, drive, who):
    t = R.Take(PW(pw), drive, who, '', tmp/'v', tmp/'s', 'noinv'); t.answers += [True]*10
    t.errors = []; t.page.on('pageerror', lambda e: t.errors.append(str(e)))
    t.goto(); t.click('#btn-signin'); t.page.locator('#appmain').wait_for(state='visible', timeout=30000); t.idle(2000)
    return t
def fill(t, name, pay):
    t.page.fill('#f-name', name); t.page.fill('#f-why', 'x'); t.page.fill('#f-gross', '1320'); t.page.fill('#f-net', '1200')
    t.page.locator('#ch-dept button').first.click(); t.page.locator('#ch-item button').first.click()
    t.page.select_option('#f-pay', pay)
def row(t, name): return t.page.locator('#my-list tr', has_text=name).first

with sync_playwright() as pw:
    drive = R.FakeDrive(D.CONFIG, D.PEOPLE)
    t = login(pw, drive, D.SATO)
    # 1) 立替では出さない・カードでは出る
    t.page.select_option('#f-pay', '立替'); check('立替では欄を出さない', not t.page.locator('#noev-box').is_visible())
    fill(t, '届かないテスト', 'M2クレカ'); check('カードでは欄を出す', t.page.locator('#noev-box').is_visible())
    # 2) その他は理由が空だと出せない
    t.page.select_option('#f-noev', 'その他'); t.page.click('#btn-submit'); t.idle(500)
    check('その他で理由が空なら止まる', '届かない理由' in t.page.locator('#form-err').inner_text(), t.page.locator('#form-err').inner_text())
    # 3) 理由を選んで出すと赤が消える
    t.page.select_option('#f-noev', '経理に直接届く'); t.page.click('#btn-submit'); t.idle(4000)
    a = one(品名='届かないテスト'); check('備考に残る', a['備考'] == '【請求書なし】経理に直接届く', a['備考'])
    txt = row(t, '届かないテスト').inner_text()
    check('一覧に「がまだです」が出ない', 'がまだです' not in txt and '手元に来ない' in txt, txt)
    check('上の赤い帯に番号が出ない', a['id'] not in t.page.locator('#my-alert').inner_text())
    check('欄が元に戻る', t.page.input_value('#f-noev') == '')
    t.shot('list')
    # 4) 直すと理由が戻る。ファイルを足すと理由は消える
    row(t, '届かないテスト').locator('[data-edit]').click(); t.idle(1200)
    check('直すと理由が入っている', t.page.input_value('#f-noev') == '経理に直接届く')
    t.shot('form', '#noev-box')
    t.page.locator('#f-files').set_input_files(str(pdf)); t.page.locator('#filebox select').select_option('見積書')
    t.page.click('#btn-submit'); t.idle(4000)
    a = one(品名='届かないテスト'); check('見積書だけなら理由は残る', a['見積書'] == 'TRUE' and '経理に直接届く' in a['備考'], a['備考'])
    # 5) 入っている書類の種類を直す（見積書→請求書）
    row(t, '届かないテスト').locator('[data-edit]').click(); t.idle(2000)
    check('入っている種類が出る', t.page.locator('[data-evt="見積書"]').is_checked())
    t.shot('types', '#existing-ev')
    t.page.locator('[data-evt="見積書"]').uncheck(); t.page.locator('[data-evt="請求書"]').check()
    t.page.click('#btn-submit'); t.idle(4000)
    a = one(品名='届かないテスト')
    check('種類が変わり理由は消える', a['請求書'] == 'TRUE' and a['見積書'] == '' and a['備考'] == '', (a['請求書'], a['見積書'], a['備考']))
    # 6) 理由なしなら今までどおり赤
    fill(t, '普通のテスト', 'M2クレカ'); t.page.click('#btn-submit'); t.idle(4000)
    check('理由なしは今までどおり赤', '請求書がまだです' in row(t, '普通のテスト').inner_text())
    # 7) その他の自由記入
    fill(t, 'その他テスト', 'M2クレカ'); t.page.select_option('#f-noev', 'その他'); t.page.fill('#f-noev-text', 'アプリ決済のみ')
    t.page.click('#btn-submit'); t.idle(4000)
    b = one(品名='その他テスト'); check('自由記入が残る', b['備考'] == '【請求書なし】アプリ決済のみ', b['備考'])
    row(t, 'その他テスト').locator('[data-edit]').click(); t.idle(1000)
    check('自由記入が戻る', t.page.input_value('#f-noev-text') == 'アプリ決済のみ')
    t.page.click('#btn-lang'); t.idle(800)
    check('英語にしても入力が残る', t.page.input_value('#f-noev-text') == 'アプリ決済のみ' and 'invoice' in t.page.locator('#noev-box').inner_text(), t.page.locator('#noev-box').inner_text())
    check('画面のエラーなし', not t.errors, t.errors); t.ctx.close(); t.browser.close()
    # 8) 承認者・経理には見える
    m = login(pw, drive, D.SHONIN); m.tab('approve')
    check('承認者に理由が見える', 'アプリ決済のみ' in m.page.locator('#approve-list').inner_text()); check('画面のエラーなし（承認者）', not m.errors, m.errors); m.ctx.close(); m.browser.close()
    k = login(pw, drive, D.KEIRI); k.tab('gaps')
    check('経理の「抜けているもの」に残る', '請求書は記入者に届かない' in k.page.locator('body').inner_text()); check('画面のエラーなし（経理）', not k.errors, k.errors); k.ctx.close(); k.browser.close()
print('全部OK' if ok else '失敗あり', '| 画像:', tmp/'s'); sys.exit(0 if ok else 1)
