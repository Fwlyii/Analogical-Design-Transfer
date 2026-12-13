from prepare import *
from poster import paint
import kit as g
import argparse,importlib
p=argparse.ArgumentParser()
p.add_argument('topics',nargs='*')
p.add_argument('--modes',default='base,edit')
a=p.parse_args()
for k in a.topics or read(D/'tasks.json'):
    for mode in a.modes.split(','):
        size,samples={'proof':(660,3),'base':(1440,10),'edit':(960,5)}[mode]
        data=g.start(k,'base',size,samples)
        if mode=='edit':
            data.update(values=g.task['edit'],title='模拟换数',source='仅作换数测试 · 模拟数据',sub='保留主体样式，重新计算数据与依赖部件')
        importlib.import_module(k+'_scene').draw(data)
        g.finish(k,mode)
        assert not paint(k,mode)
