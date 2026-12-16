"""「チェックに出す」と「下書きで保存」を同時に押しても1件しかできないこと（安河内さん 2026-12-17 B0211/B0212）。"""
import os, subprocess, sys, time
sys.path.insert(0, '/data/m2labo/choreia-budget/tools')
from playwright.sync_api import sync_playwright
import manual_rig as R, demo_data as D
ROOT = '/data/m2labo/choreia-budget'
p = subprocess.Popen(['node', 'tools/gas-mock.js', '8787'], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.5); D.seed()
try:
    with sync_playwright() as pw:
        t = R.Take(pw, R.FakeDrive(D.CONFIG, D.PEOPLE), D.SATO, '', R.CACHE/'video', R.CACHE/'shots', 'dbl')
        t.goto(); t.click('#btn-signin'); t.page.locator('#appmain').wait_for(state='visible', timeout=30000); t.idle(2000)
        pg = t.page; t.tab('apply')
        before = pg.evaluate("DB['購入'].length")
        pg.fill('#f-name', '二度押し試験'); pg.fill('#f-gross', '1100')
        pg.evaluate("submitEntry(true); submitEntry(true); document.getElementById('btn-submit').disabled")
        print('保存中のもう片方のボタン disabled:', pg.evaluate("document.getElementById('btn-submit').disabled"))
        t.idle(8000)
        pg.evaluate("loadAll()"); t.idle(3000)
        after = pg.evaluate("DB['購入'].filter(function(r){return r['品名']==='二度押し試験'}).length")
        print('できた件数:', after, '/ 保存後のボタン disabled:', pg.evaluate("[document.getElementById('btn-submit').disabled, document.getElementById('btn-draft').disabled]"))
        t.close()
finally:
    p.terminate(); p.wait()
