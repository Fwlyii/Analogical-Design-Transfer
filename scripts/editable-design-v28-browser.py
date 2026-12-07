import json
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright


def audit(target, brief):
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(executable_path='/opt/google/chrome/chrome', headless=True)
        context = browser.new_context(viewport={'width': 1024, 'height': 1024}, device_scale_factor=1, java_script_enabled=False)
        context.route('**/*', lambda route: route.abort() if route.request.url.startswith(('http:', 'https:')) else route.continue_())
        page = context.new_page()
        page.goto(target.as_uri(), wait_until='load')
        page.screenshot(path=str(target.parent / 'render.png'))
        result = page.evaluate('''() => {
          const box = element => {const rect=element.getBoundingClientRect(); return {x:rect.x,y:rect.y,width:rect.width,height:rect.height};};
          const images=[...document.images].map(image=>{
            const rect=image.getBoundingClientRect();
            let opacity=1, hidden=false;
            for(let ancestor=image; ancestor; ancestor=ancestor.parentElement){
              const style=getComputedStyle(ancestor);
              opacity*=Number(style.opacity);
              hidden ||= style.display==='none' || style.visibility==='hidden';
            }
            let exposed=0;
            for(const horizontal of [.25,.5,.75]) for(const vertical of [.25,.5,.75]) {
              const top=document.elementFromPoint(rect.x+rect.width*horizontal,rect.y+rect.height*vertical);
              if(top===image) exposed++;
            }
            const visible=!hidden && opacity>.05 && rect.width>=16 && rect.height>=16 && exposed>0;
            return {category:image.dataset.category||null,loaded:image.complete&&image.naturalWidth>0,visible,opacity,exposed,...box(image)};
          });
          const layers=[...document.querySelectorAll('[data-layer-id]')].map(element=>({id:element.dataset.layerId,type:element.dataset.layerType||null,...box(element)}));
          return {root:!!document.querySelector('[data-canvas-width="1024"][data-canvas-height="1024"]'),text:document.body.innerText,images,layers,scroll:[document.documentElement.scrollWidth,document.documentElement.scrollHeight]};
        }''')
        browser.close()
    result['observed_dom_counts'] = {label: sum(image['category'] == label and image['loaded'] and image['visible'] for image in result['images']) for label in brief['labels']}
    result['expected_counts'] = dict(zip(brief['labels'], brief['values']))
    result['missing_text'] = [text for text in [brief['title'], brief['subtitle'], brief['legend'], *brief['labels']] if text.casefold() not in result['text'].casefold()]
    result['out_of_bounds'] = [layer['id'] for layer in result['layers'] if layer['x'] < -.5 or layer['y'] < -.5 or layer['x'] + layer['width'] > 1024.5 or layer['y'] + layer['height'] > 1024.5]
    identifiers = [layer['id'] for layer in result['layers']]
    result['unique_layer_ids'] = len(identifiers) == len(set(identifiers))
    result['pass'] = bool(result['root'] and result['unique_layer_ids'] and not result['missing_text'] and not result['out_of_bounds'] and result['observed_dom_counts'] == result['expected_counts'] and all(image['loaded'] and image['visible'] for image in result['images']))
    result['limitation'] = 'DOM visibility sampling cannot prove complete visible subjects, alpha content, correct numeric labels or aesthetics; final-image observation is separate.'
    (target.parent / 'browser-audit.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


if __name__ == '__main__':
    result = audit(Path(sys.argv[1]).resolve(), json.loads(Path(sys.argv[2]).read_text()))
    print(json.dumps({'pass': result['pass'], 'counts': result['observed_dom_counts'], 'out_of_bounds': result['out_of_bounds']}))
