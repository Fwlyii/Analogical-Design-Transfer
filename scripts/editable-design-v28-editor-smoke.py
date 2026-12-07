import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'runs/editable-design-v28'


def main():
    results = []
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(executable_path='/opt/google/chrome/chrome', headless=True)
        for folder in sorted(path.parent for path in OUT.glob('*/selection.json')):
            selected = json.loads((folder / 'selection.json').read_text())['selected']
            target = folder / selected / 'output/editor.html'
            if not target.exists():
                target = folder / 'editor-adapter/editor.html'
            if not target.exists():
                results.append({'task': folder.name, 'pass': False, 'reason': 'missing_editor'})
                continue
            context = browser.new_context(viewport={'width': 1500, 'height': 1250}, accept_downloads=True)
            context.route('**/*', lambda route: route.abort() if route.request.url.startswith(('http:', 'https:')) else route.continue_())
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            result = {'task': folder.name}
            try:
                page.goto(target.as_uri(), wait_until='load')
                page.wait_for_function('document.documentElement.dataset.hfReady === "1"', timeout=20000)
                text = page.locator('[data-layer-type="text"]').first
                text.dblclick()
                slot = page.locator('[contenteditable]').first
                result['double_click_text_edit'] = slot.count() > 0
                slot.fill('V28 EDIT CHECK')
                page.keyboard.press('Enter')
                result['text_update'] = 'V28 EDIT CHECK' in text.inner_text()
                image = page.locator('img[data-category]').first
                before = image.bounding_box()
                page.mouse.move(before['x'] + before['width']/2, before['y'] + before['height']/2)
                page.mouse.down()
                page.mouse.move(before['x'] + before['width']/2 + 18, before['y'] + before['height']/2 + 12, steps=8)
                page.mouse.up()
                after = image.bounding_box()
                result['layer_move'] = abs(after['x']-before['x']) > 3 or abs(after['y']-before['y']) > 3
                with page.expect_download(timeout=15000) as download:
                    page.keyboard.press('Control+s')
                exported = Path(download.value.path()).read_text()
                result['export_has_changed_text'] = 'V28 EDIT CHECK' in exported
                result['export_bytes'] = len(exported.encode())
                result['page_errors'] = errors
                result['pass'] = all(result.get(key) for key in ['double_click_text_edit', 'text_update', 'layer_move', 'export_has_changed_text']) and not errors
            except Exception as error:
                result.update(pass_=False, error=str(error)[:1000], page_errors=errors)
                result['pass'] = False
            context.close()
            results.append(result)
        browser.close()
    (OUT / 'editor-smoke.json').write_text(json.dumps(results, ensure_ascii=False, indent=2))
    print(json.dumps(results, ensure_ascii=False))


if __name__ == '__main__':
    main()
