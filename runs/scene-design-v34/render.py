import argparse,importlib
import kit as g
from prepare import D,read
p=argparse.ArgumentParser()
p.add_argument('topics',nargs='*')
p.add_argument('--modes',default='base,edit')
p.add_argument('--size',type=int)
p.add_argument('--samples',type=int)
a=p.parse_args()
for topic in a.topics or read(D/'tasks.json'):
    for mode in a.modes.split(','):
        assert mode in ['base','edit','proof']
        size,samples={'base':(1440,10),'edit':(840,4),'proof':(660,3)}[mode]
        item=g.start(topic,mode,a.size or size,a.samples or samples)
        importlib.import_module(topic+'_scene').draw(item)
        g.finish(topic,mode)
