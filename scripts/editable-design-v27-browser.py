import json
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright

target = Path(sys.argv[1]).resolve()
brief = json.loads(Path(sys.argv[2]).read_text())
with sync_playwright() as runtime:
    browser = runtime.chromium.launch(executable_path='/opt/google/chrome/chrome', headless=True)
    context = browser.new_context(viewport={'width': 1024, 'height': 1024}, device_scale_factor=1, java_script_enabled=False)
    context.route('**/*', lambda route: route.abort() if route.request.url.startswith(('http:', 'https:')) else route.continue_())
    page = context.new_page()
    page.goto(target.as_uri(), wait_until='load')
    page.screenshot(path=str(target.parent / 'render.png'))
    result = page.evaluate('''() => {
      const root=document.querySelector('[data-canvas-width]');
      const images=[...document.images].map(image=>{const rect=image.getBoundingClientRect();return {category:image.dataset.category||null, loaded:image.complete&&image.naturalWidth>0, x:rect.x,y:rect.y,width:rect.width,height:rect.height,source_prefix:image.src.slice(0,30)};});
      const layers=[...document.querySelectorAll('[data-layer-id]')].map(element=>{const rect=element.getBoundingClientRect();return {id:element.dataset.layerId,x:rect.x,y:rect.y,width:rect.width,height:rect.height};});
      return {root:!!root, text:document.body.innerText, images,layers,scroll:[document.documentElement.scrollWidth,document.documentElement.scrollHeight]};
    }''')
    result['observed_dom_counts'] = {label: sum(image['category'] == label and image['loaded'] for image in result['images']) for label in brief['labels']}
    result['expected_counts'] = dict(zip(brief['labels'], brief['values']))
    result['missing_text'] = [text for text in [brief['title'], brief['subtitle'], brief['legend'], *brief['labels']] if text not in result['text']]
    result['out_of_bounds'] = [layer['id'] for layer in result['layers'] if layer['x'] < -0.5 or layer['y'] < -0.5 or layer['x']+layer['width'] > 1024.5 or layer['y']+layer['height'] > 1024.5]
    result['pass'] = bool(result['root'] and not result['missing_text'] and not result['out_of_bounds'] and result['observed_dom_counts'] == result['expected_counts'] and all(image['loaded'] for image in result['images']))
    result['limitation'] = 'DOM checks do not prove visible quantity or aesthetic quality; inspect final PNG'
    (target.parent / 'browser-audit.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
    browser.close()
print(json.dumps({'pass':result['pass'],'counts':result['observed_dom_counts'],'missing':result['missing_text'],'out_of_bounds':result['out_of_bounds']}))
