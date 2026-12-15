"""Browser integration checks. Run with Playwright and Chromium installed."""
import io
import wave
from pathlib import Path
import sys
import zipfile
from playwright.sync_api import sync_playwright, expect
sys.path.insert(0, str(Path('obs/studio').resolve()))
from board_server import BoardServer, URL

with zipfile.ZipFile(next(Path('downloads').glob('*Studio-Timing.zip'))) as bundle:
    html = bundle.read(next(p for p in bundle.namelist() if p.endswith('/OBS Chess Board.html')))
with BoardServer(html), sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',headless=True)
    editor=browser.new_page(permissions=['clipboard-read','clipboard-write'])
    editor.set_default_timeout(3000)
    errors=[]
    editor.on('pageerror',lambda error:errors.append(str(error)))
    editor.add_init_script('''window.sounds=[];
      const start=OscillatorNode.prototype.start;
      OscillatorNode.prototype.start=function(...args) {
        window.sounds.push(this.frequency.value); return start.apply(this,args);
      };''')
    editor.route("https://**",lambda route:route.abort())
    editor.goto(URL)
    def click(label):
        editor.get_by_role('button',name=label,exact=True).click()
    def step(key='ArrowRight'):
        editor.keyboard.press(key)
        return editor.evaluate('sounds.length')
    click('Open capture view')
    reader=browser.new_page(viewport={'width':960,'height':960})
    reader.goto(URL+'/#capture=studio')
    badge=reader.locator('[data-badge]')
    expect(reader.locator('.capture-stage')).to_have_attribute('data-connection-state','connected')
    marks=reader.locator('.last-from,.last-to')
    expect(marks).to_have_count(0)
    step()
    expect(reader.locator('.tile.last-from:nth-child(50)')).to_have_count(1)
    expect(reader.locator('.tile.last-to:nth-child(18)')).to_have_count(1)
    expect(badge).to_have_attribute('data-badge','!!')
    import json, urllib.request
    with urllib.request.urlopen(URL+'/state') as response:
        nodes=json.load(response)['project']['nodes']
    key=next(n for n in nodes if n['san']=='Rb6')
    lines={n['san']:next(m['san'] for m in nodes if m['parent']==n['id'])
           for n in nodes if n['parent']==key['id']}
    print(lines)
    assert lines==dict.fromkeys(['Rc8','Rd8','Re8','Rf8','Rh8'],'Qxb7#') | {
        'Rg8':'Qxg8#','a5':'Ra6#','a6':'Rxa6#','axb6':'Qa2#'}
    click('Last move on')
    expect(marks).to_have_count(0)
    click('Last move off')
    expect(marks).to_have_count(2)
    step('ArrowLeft')
    expect(marks).to_have_count(0)
    stage=reader.locator('.capture-stage')
    def timing(label,value):
        field=editor.get_by_label(label,exact=True)
        field.fill(str(value))
        field.press('Enter')
    timing('Rb6 travel seconds',.7)
    editor.get_by_role('button',name='To all',exact=True).first.click()
    timing('a6 after seconds',.35)
    timing('Rxa6# before seconds',.15)
    timeline=editor.evaluate("obsChessBoard.getTimeline()")
    assert [(m['san'],m['end']-m['start']) for m in timeline['moves']]==[('Rb6',800),('a6',1100),('Rxa6#',900)],timeline
    click('← → Instant')
    def animate(key,square):
        step(key)
        expect(stage).to_have_attribute('data-playing','true',timeout=1500)
        expect(stage).to_have_attribute('data-playing','false',timeout=2000)
        expect(reader.locator('[data-piece="'+square+'"]')).to_have_count(1)
    animate('ArrowRight','b6')
    animate('ArrowRight','a6')
    animate('ArrowRight','a6')
    expect(reader.locator('[data-piece="b6"]')).to_have_count(0)
    animate('ArrowLeft','b6')
    expect(reader.locator('[data-piece="a6"]')).to_have_count(1)
    step('Shift+ArrowLeft')
    expect(reader.locator('[data-piece="a7"]')).to_have_count(1)
    click('← → Animated')
    editor.on('dialog',lambda d:d.accept())
    click('Qc3 puzzle')
    editor.evaluate('sounds.length=0')
    assert step('ArrowLeft')==0
    assert step()==3
    expect(badge).to_have_attribute('data-badge','!!')
    click('Badges on')
    expect(badge).to_have_count(0)
    click('Badges off')
    click('?')
    expect(badge).to_have_attribute('data-badge','?')
    click('!!')
    expect(badge).to_have_attribute('data-badge','!!')
    assert step()==9
    expect(badge).to_have_count(0)
    assert step()==15
    assert step()==15
    assert step('ArrowLeft')==21
    click('Sound on')
    assert step('ArrowLeft')==21
    click('Sound off')
    editor.get_by_label('Sound preset').select_option('Chess.com')
    editor.locator('summary').filter(has_text='Customize move sounds').click()
    editor.get_by_label('Capture sound',exact=True).select_option('Silent')
    click('Copy PGN')
    pgn=editor.evaluate('navigator.clipboard.readText()')
    print(pgn)
    assert '1. Qc3!! Qxc3 2. Rxb1#' in pgn
    assert step()==24
    with io.BytesIO() as sample:
        with wave.open(sample,'wb') as wav:
            wav.setparams((1,2,8000,0,'NONE','not compressed'))
            wav.writeframes(bytes(1600))
        editor.get_by_label('Check clip').set_input_files(
            dict(name="test.wav",mimeType="audio/wav",buffer=sample.getvalue()))
    expect(editor.get_by_label('Check sound',exact=True)).to_have_value('File')
    other=browser.new_page()
    other.goto(URL)
    other.get_by_role('button',name='Paste FEN or PGN').click()
    other.locator('dialog textarea').fill(pgn.replace('Qc3!!','Qc3'))
    other.get_by_role('button',name='Load position or game').click()
    expect(other.locator('.move-ply').filter(has_text='Qc3!!')).to_have_count(1)
    other.get_by_role('button',name='Open capture view').click()
    other.keyboard.press('ArrowRight')
    expect(badge).to_have_attribute('data-badge','!!')
    editor.close()
    reader.reload()
    expect(badge).to_have_attribute('data-badge','!!')
    assert not errors,errors
    browser.close()
print('Passed move audio, mute, presets, badges, copy, and sacrifice import')
