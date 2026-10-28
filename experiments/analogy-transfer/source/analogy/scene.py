"""Layered SVG compiler: free scene art plus exact data-bound record layers.

Model text is parsed as inert SVG/expressions, never executed as Python or shell.
"""
import ast,copy,csv,html,math,os,re,subprocess,xml.etree.ElementTree as ET
from pathlib import Path
from model import ROOT,write,digest
from geometry import layer_bounds

NS='http://www.w3.org/2000/svg'
ET.register_namespace('',NS)
TAGS={'g','rect','path','circle','ellipse','line','polyline','polygon','text','tspan','defs','clipPath','linearGradient','radialGradient','stop','marker'}
ATTRS={'id','x','y','x1','x2','y1','y2','cx','cy','r','rx','ry','width','height','d','points','fill','stroke','stroke-width','stroke-linecap','stroke-linejoin','stroke-dasharray','opacity','fill-opacity','stroke-opacity','transform','font-size','font-family','font-weight','text-anchor','dominant-baseline','dx','dy','clip-path','offset','stop-color','stop-opacity','gradientUnits','gradientTransform','marker-start','marker-end','markerWidth','markerHeight','refX','refY','orient','viewBox','preserveAspectRatio','fill-rule','clip-rule'}
ATTRS.update({'letter-spacing','word-spacing','font-style','font-variant','text-decoration','paint-order','markerUnits','stroke-miterlimit','stroke-dashoffset','alignment-baseline','baseline-shift','vector-effect','clipPathUnits','{http://www.w3.org/XML/1998/namespace}space'})
STYLE_ATTRS=ATTRS-{'id','d','points','transform','viewBox','preserveAspectRatio','markerUnits','gradientUnits','gradientTransform','clipPathUnits'}
def node(tag,attrs=None,text=None):
    e=ET.Element('{'+NS+'}'+tag,{k:str(v) for k,v in (attrs or {}).items()})
    e.text=text;return e
def fragment(svg):
    if len(svg)>40000 or '<!' in svg or '<?' in svg:raise ValueError('Invalid/oversized SVG fragment')
    e=ET.fromstring(svg)
    if e.tag.split('}')[-1]!='g':raise ValueError('SVG fragment root must be g')
    ids=set()
    for a in e.iter():
        tag=a.tag.split('}')[-1]
        if tag not in TAGS:raise ValueError('Unsupported SVG element '+tag)
        a.tag='{'+NS+'}'+tag
        if 'style' in a.attrib:
            for declaration in a.attrib.pop('style').split(';'):
                if not declaration.strip():continue
                if ':' not in declaration:raise ValueError('Malformed inline SVG style')
                key,value=[s.strip() for s in declaration.split(':',1)]
                if key not in STYLE_ATTRS or any(s in value.lower() for s in ['!important','expression(','@import']):raise ValueError('Unsupported inline SVG style '+key)
                a.set(key,value)
        for k,v in a.attrib.items():
            if k not in ATTRS:raise ValueError('Unsupported SVG attribute '+k)
            if any(x in v.lower() for x in ['javascript:','data:','http:','https:','file:']):raise ValueError('External resource forbidden')
            if 'url(' in v and not re.fullmatch(r'url\(#[A-Za-z0-9_-]+\)',v):raise ValueError('Only local paint references allowed')
        if a.get('id'):
            if a.get('id') in ids:raise ValueError('Duplicate component id')
            ids.add(a.get('id'))
    if len(list(e.iter()))>600:raise ValueError('Too many SVG elements')
    return e
def namespace_ids(root,prefix):
    ids={e.get('id'):prefix+e.get('id') for e in root.iter() if e.get('id')}
    for e in root.iter():
        if e.get('id'):e.set('id',ids[e.get('id')])
        for k,v in list(e.attrib.items()):
            for old,new in ids.items():v=v.replace('url(#'+old+')','url(#'+new+')')
            e.set(k,v)
def expression(source,values):
    if len(source)>500:raise ValueError('Layout expression too long')
    functions={'sin':math.sin,'cos':math.cos,'sqrt':math.sqrt,'abs':abs,'min':min,'max':max,'round':round}
    def calc(t):
        if isinstance(t,ast.Constant) and isinstance(t.value,(int,float)):return t.value
        if isinstance(t,ast.Name) and t.id in values:return values[t.id]
        if isinstance(t,ast.UnaryOp) and isinstance(t.op,(ast.UAdd,ast.USub)):
            return calc(t.operand)*(1 if isinstance(t.op,ast.UAdd) else -1)
        if isinstance(t,ast.BinOp):
            a,b=calc(t.left),calc(t.right)
            if isinstance(t.op,ast.Add):return a+b
            if isinstance(t.op,ast.Sub):return a-b
            if isinstance(t.op,ast.Mult):return a*b
            if isinstance(t.op,ast.Div):return a/b
            if isinstance(t.op,ast.FloorDiv):return a//b
            if isinstance(t.op,ast.Mod):return a%b
        if isinstance(t,ast.Call) and isinstance(t.func,ast.Name) and t.func.id in functions and not t.keywords:
            return functions[t.func.id](*[calc(a) for a in t.args])
        raise ValueError('Unsupported layout expression')
    result=float(calc(ast.parse(source,mode='eval').body))
    if not math.isfinite(result) or abs(result)>100000:raise ValueError('Invalid layout coordinate')
    return result
def dataset(spec):
    with (ROOT/spec['csv']).open(encoding='utf-8',newline='') as f:rows=list(csv.DictReader(f))
    for row in rows:
        for k,v in row.items():
            if k in {'id',spec.get('parent_field',''),'chemistry'}:continue
            try:row[k]=float(v)
            except (ValueError,TypeError):pass
    return rows
def profile(spec,rows):
    return dict(id=spec['id'],task=spec['task'],relation=spec['relation'],units=spec['units'],primary_fields=spec['primary_fields'],
        metadata={k:v for k,v in spec.items() if k.endswith('_field')},records=rows,
        data_note='Synthetic development data' if spec.get('synthetic') else 'Observed data; source metadata retained')
def changed(rows,spec,kind):
    result=copy.deepcopy(rows)
    if kind in {'internal_values','heldout_values'}:
        for i,row in enumerate(result):
            for field in spec['primary_fields']:
                if isinstance(row[field],(int,float)):
                    # Nonuniform internal changes; withheld values alter rankings.
                    base=row[field] if kind=='internal_values' else rows[len(rows)-1-i][field]
                    factor=[0.7,1.35,0.9,1.15][i%4] if kind=='internal_values' else 1.73
                    row[field]=round(base*factor,3)
    elif kind in {'internal_cardinality','heldout_cardinality'}:
        if spec['relation'] in {'flat','signed','multivariate','interval'}:
            for j in range(1 if kind=='internal_cardinality' else 3):
                extra=copy.deepcopy(rows[j%len(rows)]);extra['id']='Added'+str(j+1);result.append(extra)
        elif spec['relation']=='hierarchy':
            parent_field=spec['parent_field'];parents={r.get(parent_field) for r in rows}
            leaf=next(r for r in reversed(rows) if r['id'] not in parents)
            for j in range(1 if kind=='internal_cardinality' else 3):
                extra=copy.deepcopy(leaf);extra['id']='Added'+str(j+1);result.append(extra)
        else:
            # Missing observations preserve their true order indices; no fake months.
            remove={1} if kind=='internal_cardinality' else {0,len(result)//2}
            result=[r for i,r in enumerate(result) if i not in remove]
    if spec['relation']=='hierarchy':
        parent_field=spec['parent_field'];by_id={r['id']:r for r in result}
        children={key:[r for r in result if r.get(parent_field)==key] for key in by_id}
        def recompute(row,field,seen):
            if row['id'] in seen:raise ValueError('Cyclic hierarchy probe')
            if children[row['id']]:row[field]=round(sum(recompute(c,field,seen|{row['id']}) for c in children[row['id']]),3)
            return row[field]
        for row in result:
            if not row.get(parent_field):
                for field in spec['primary_fields']:
                    if isinstance(row[field],(int,float)):recompute(row,field,set())
    return result
def annotation_context(rows):
    context={'n':len(rows),'pi':math.pi}
    for field in rows[0]:
        vals=[r[field] for r in rows if isinstance(r.get(field),(int,float))]
        if len(vals)!=len(rows):continue
        lo,hi=min(vals),max(vals)
        context.update({'min_'+field:lo,'max_'+field:hi,'sum_'+field:sum(vals),
            'imin_'+field:vals.index(lo),'imax_'+field:vals.index(hi),
            'argmin_'+field:rows[vals.index(lo)]['id'],'argmax_'+field:rows[vals.index(hi)]['id']})
    return context
def expand_tokens(source,context):
    def replace(match):
        token=match.group(1).strip()
        value=expression(token[1:].strip(),context) if token.startswith('=') else context[token]
        return html.escape(str(round(value,6) if isinstance(value,float) else value))
    return re.sub(r'\{\{([^{}]+)\}\}',replace,source)
def error_category(error):
    if any(s in error for s in ['Unsupported SVG','Unsupported inline SVG','SVG fragment','SVG attribute','XML','ParseError']):return 'render_contract'
    if any(s in error for s in ['outside','Layout','coordinate','layout']):return 'layout'
    if any(s in error for s in ['Unit','Domain','coverage','channel','interval','hierarchy','Magnitude','field','extent','Fill','numeric','bound','scale']):return 'data_encoding'
    return 'execution'
def render(scene,spec,rows,folder,presentation='clean',validation='geometry'):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    for name in ['scene.png','scene.svg']:
        path=folder/name
        if path.exists():path.unlink()
    errors=[];warnings=[];ledger=[];edges=[];coverage=set();group_ids=[]
    result={'rendered':False,'execution_pass':False,'errors':errors,'warnings':warnings,
        'compiler_sha256':digest(Path(__file__).read_bytes()),'scope':'Bindings, coverage, domains and declared topology; not complete perceptual correctness'}
    try:
        if len(scene['layers'])>5 or not scene['layers']:raise ValueError('Use 1..5 data layers')
        if not re.fullmatch(r'#[0-9A-Fa-f]{6}',scene['background']):raise ValueError('Background must be hex color')
        svg=node('svg',{'width':1600,'height':1150,'viewBox':'0 0 1600 1150'})
        svg.append(node('rect',{'width':1600,'height':1150,'fill':scene['background']}))
        rgb=[int(scene['background'][i:i+2],16)/255 for i in (1,3,5)]
        linear=[v/12.92 if v<=0.04045 else ((v+0.055)/1.055)**2.4 for v in rgb]
        luminance=sum(v*w for v,w in zip(linear,[0.2126,0.7152,0.0722]))
        foreground='#243746' if presentation=='legacy' else ('#ffffff' if luminance<0.179 else '#18252b')
        def text(x,y,body,size=18,color=None):
            color=color or foreground
            svg.append(node('text',{'x':x,'y':y,'font-size':size,'font-family':'Noto Sans CJK SC, sans-serif','fill':color},str(body)))
        context=annotation_context(rows)
        title=scene['title'] if presentation=='legacy' else expand_tokens(scene['title'],context)
        subtitle=scene['subtitle'] if presentation=='legacy' else expand_tokens(scene['subtitle'],context)
        text(70,65,title,34);text(70,103,subtitle[:150],18)
        art=fragment(expand_tokens(scene['art_svg'],context));namespace_ids(art,'art_');svg.append(art)
        lookup={str(r['id']):r for r in rows};parents={str(r.get(spec.get('parent_field',''),'') or '') for r in rows}
        def depth(r):
            seen=set();level=0
            while r.get(spec.get('parent_field','')):
                p=str(r[spec['parent_field']])
                if p in seen or p not in lookup:raise ValueError('Invalid hierarchy')
                seen.add(p);level+=1;r=lookup[p]
            return level
        legend=[]
        for li,layer in enumerate(scene['layers']):
            selected=[r for r in rows if layer['selector']=='all' or (layer['selector']=='leaves' and str(r['id']) not in parents) or (layer['selector']=='parents' and str(r['id']) in parents)]
            positions={};groups=[]
            if not selected:errors.append('Empty layer '+layer['id']);continue
            env=dict(context,n=len(selected))
            for field in rows[0]:
                vals=[r[field] for r in rows if isinstance(r.get(field),(int,float))]
                if len(vals)==len(rows):env.update({'max_'+field:max(vals),'min_'+field:min(vals),'sum_'+field:sum(vals)})
            for i,row in enumerate(selected):
                vals=dict(env,i=i,depth=depth(row),**{k:v for k,v in row.items() if isinstance(v,(int,float))})
                x,y=expression(layer['x'],vals),expression(layer['y'],vals)
                if validation=='legacy' and (not 20<=x<=1500 or not 130<=y<=940):errors.append('Layer origin outside plot area: '+str(row['id']))
                positions[str(row['id'])]=(x,y)
                # Templates and layer coordinates share the same per-record
                # context, including index, selected count and hierarchy depth.
                rendered_text=expand_tokens(layer['template_svg'],dict(vals,**row))
                group=fragment(rendered_text);components={e.get('id'):e for e in group.iter() if e.get('id')}
                ancestor={child:parent for parent in group.iter() for child in parent}
                for bind in layer['bindings']:
                    field=bind['field'];ch=bind['channel'];el=components.get(bind['element_id'])
                    if field not in row or el is None:raise ValueError('Unknown field/component '+field+'/'+bind['element_id'])
                    expected_unit=spec['units'].get(field)
                    if expected_unit is None and ch=='color' and isinstance(row[field],str):
                        if bind['unit'] not in {'identifier','category'}:errors.append('Unit mismatch: '+field)
                    elif bind['unit']!=expected_unit:errors.append('Unit mismatch: '+field)
                    a=el
                    while a is not None:
                        if a.get('transform'):raise ValueError('Data-bound component or ancestor must not transform')
                        a=ancestor.get(a)
                    extent=float(bind['extent'])
                    if ch!='color' and not 0<extent<=900:raise ValueError('Encoding extent must be 0..900')
                    if not math.isfinite(extent):raise ValueError('Encoding extent must be finite')
                    allvals=[r[field] for r in rows];value=row[field];tag=el.tag.split('}')[-1]
                    dmin,dmax=bind['domain_min'],bind['domain_max']
                    if ch=='color' and isinstance(value,str):
                        cats=sorted(set(allvals));pal=bind['palette']
                        if len(pal)<len(cats):raise ValueError('Insufficient categorical colors')
                        el.set('fill',pal[cats.index(value)]);dmin,dmax=0,len(cats)
                    else:
                        if not all(isinstance(v,(int,float)) for v in allvals):raise ValueError('Non-numeric channel '+field)
                        if ch=='interval':
                            other=bind['second_field']
                            if other not in row or spec['units'].get(other)!=bind['unit']:raise ValueError('Invalid interval endpoint')
                            values=allvals+[r[other] for r in rows]
                            if bind['domain_mode']=='auto':dmin,dmax=min(values),max(values)
                        elif bind['domain_mode']=='auto':
                            dmin= min(0,min(allvals)) if ch.startswith('signed') or ch=='color' else 0
                            dmax=max(0,max(allvals))
                        if not math.isfinite(dmin) or not math.isfinite(dmax):raise ValueError('Nonfinite domain')
                        if dmax==dmin:dmax=dmin+1
                        if dmax<dmin:raise ValueError('Non-increasing domain')
                        if value<dmin-1e-8 or value>dmax+1e-8:errors.append('Domain clips '+field)
                        if ch in {'width','height','fill_height','area'}:
                            if min(allvals)<0 or dmin!=0:raise ValueError('Magnitude channel requires nonnegative values and zero baseline')
                            amount=extent*value/dmax
                            if ch=='area':
                                if tag!='circle':raise ValueError('Area channel requires circle')
                                el.set('r',str(extent*math.sqrt(value/dmax)))
                            else:
                                if tag!='rect':raise ValueError('Length/fill channel requires rect')
                                if ch=='fill_height':
                                    bottom=float(el.get('y',0))+float(el.get('height',0))
                                    if extent>float(el.get('height',0))+1e-8:raise ValueError('Fill exceeds container height')
                                    el.set('y',str(bottom-amount));el.set('height',str(amount))
                                else:el.set(ch,str(amount))
                        elif ch.startswith('signed'):
                            if tag!='rect':raise ValueError('Signed encoding requires rect')
                            amount=extent*abs(value)/max(abs(dmin),abs(dmax),1e-9)
                            if ch=='signed_width':
                                origin=float(el.get('x',0));el.set('x',str(origin-amount if value<0 else origin));el.set('width',str(amount))
                            else:
                                origin=float(el.get('y',0));el.set('y',str(origin-amount if value>=0 else origin));el.set('height',str(amount))
                        elif ch=='interval':
                            if tag!='rect':raise ValueError('Interval encoding requires rect')
                            end=row[bind['second_field']]
                            if end<value or end>dmax:errors.append('Invalid/clipped interval')
                            origin=float(el.get('x',0));el.set('x',str(origin+extent*(value-dmin)/(dmax-dmin)));el.set('width',str(extent*(end-value)/(dmax-dmin)))
                            coverage.add((str(row['id']),bind['second_field']))
                        elif ch=='color':
                            pal=bind['palette']
                            if len(pal)<3:raise ValueError('Numeric palette needs 3+ colors')
                            index=min(len(pal)-1,max(0,int((value-dmin)/(dmax-dmin)*len(pal))))
                            el.set('fill',pal[index])
                    coverage.add((str(row['id']),field))
                    ledger.append(dict(row=row['id'],layer=layer['id'],field=field,value=value,channel=ch,unit=bind['unit'],domain=[dmin,dmax],extent=extent,actual_attributes=dict(el.attrib)))
                    if i==0:legend.append(field+' ['+bind['unit']+']: '+ch+'; domain '+str(round(dmin,3))+' .. '+str(round(dmax,3)))
                namespace_ids(group,f'L{li}R{i}_')
                gid=f'data_layer_{li}_record_{i}';group_ids.append(gid)
                wrap=node('g',{'id':gid,'transform':f'translate({x},{y})'});wrap.append(group);groups.append(wrap)
            if layer['connect_parent']:
                if spec['relation']!='hierarchy':raise ValueError('Parent edges require hierarchy metadata')
                for row in selected:
                    parent=str(row.get(spec['parent_field'],'') or '')
                    if not parent:continue
                    if parent not in positions:errors.append('Missing parent position');continue
                    a,b=positions[parent],positions[str(row['id'])]
                    svg.append(node('line',{'x1':a[0],'y1':a[1],'x2':b[0],'y2':b[1],'stroke':'#7b8e93','stroke-width':2}))
                    edges.append([parent,str(row['id'])])
            for group in groups:svg.append(group)
        required=list(spec['primary_fields'])
        if spec['relation']=='interval':required += [spec['start_field'],spec['end_field']]
        for row in rows:
            for f in required:
                if (str(row['id']),f) not in coverage:errors.append('Missing quantitative coverage: '+str(row['id'])+'/'+f)
        if spec['relation']=='hierarchy':
            expected={(str(r[spec['parent_field']]),str(r['id'])) for r in rows if r.get(spec['parent_field'])}
            if set(map(tuple,edges))!=expected:errors.append('Declared hierarchy edges differ from dataset')
        if presentation=='legacy':
            for i,line in enumerate(dict.fromkeys(legend)):text(70,1010+i*21,line,14)
            text(70,1130,'Synthetic development data | Encodings executed from data; aesthetic and source judgments require review',13)
        else:
            human_legends=list(dict.fromkeys(b['field']+' ('+b['unit']+')' for b in ledger))
            text(70,1030,' · '.join(human_legends),15)
            text(70,1125,'Synthetic development data' if spec.get('synthetic') else 'Source data; units as labeled',13)
        path=folder/'scene.svg';ET.ElementTree(svg).write(path,encoding='utf-8',xml_declaration=True)
        config=folder/'fonts.conf'
        config.write_text('<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><include ignore_missing="yes">/etc/fonts/fonts.conf</include><dir>'+str(ROOT/'assets/fonts')+'</dir></fontconfig>',encoding='utf-8')
        subprocess.run(['rsvg-convert','-o',str(folder/'scene.png'),str(path)],check=True,timeout=60,capture_output=True,env=dict(os.environ,FONTCONFIG_FILE=str(config)))
        result['rendered']=True
        if validation=='geometry':
            bounds=layer_bounds(path.read_bytes(),group_ids);result['layer_bounds']=bounds
            for box in bounds:
                if box['width']<=0 and box['height']<=0:continue
                if box['x']<-1 or box['y']<-1 or box['x']+box['width']>1601 or box['y']+box['height']>1151:
                    errors.append('Data layer painted bounds outside canvas: '+box['id'])
                elif box['y']<120 or box['y']+box['height']>990:
                    warnings.append('Data layer may overlap title or footer: '+box['id'])
        result.update(rendered=True,execution_pass=not errors,encoded_cells=len(coverage),edge_count=len(edges))
    except Exception as exc:errors.append(type(exc).__name__+': '+str(exc)[:400])
    result['error_categories']=sorted(set(error_category(e) for e in errors))
    result['geometry_limits']='Painted bounds are conservative and do not subtract clip paths or establish readability/occlusion.'
    write(folder/'checks.json',result);write(folder/'execution.json',dict(records=rows,bindings=ledger,edges=edges))
    return result

GRAMMAR='''Return only the scene JSON. Create a polished editorial visualization with a clear NEW thematic imagery and integrated whole-scene composition. All conditions use this identical renderer.
Canvas 1600x1150. Engine places title at (70,65), subtitle at (70,103), legends at y=1010+. Keep content in x=50..1500,y=150..950. background is #RRGGBB. art_svg is a root <g> containing freely composed ORIGINAL scene decorations, spatial organization, connective thematic artwork and concise labels in absolute canvas coordinates. You control the overall scene, not merely a repeated icon. Do not draw data numbers or quantitative shapes in art_svg: all quantities must use layers. Do not copy source SVG or distinctive expression. Use readable English labels for compactness.
layers (1..5) are data-driven groups. selector all/leaves/parents; generally use all to ensure coverage. x and y are safe arithmetic expressions over i (0-based index), n (selected records), depth (actual hierarchy depth), numeric row fields, min_FIELD/max_FIELD/sum_FIELD, pi, sin/cos/sqrt/abs/min/max/round. Operators +,-,*,/,//,% only. No strings, conditionals, attributes, indexing or Python code. Examples x="140+(i%3)*460", y="230+(i//3)*250"; a genuinely cyclic composition may use sin/cos. i-based positions are recomputed on data changes.
template_svg is <g> with custom vector artwork for each record, usually local geometry about 0..200, and text placeholders {{id}}, {{FIELD}} for exact values/labels. Text placeholders are engine-filled from real rows. Root/group must not have transforms if containing a bound component. Use transforms only in separate decorative art. Do not hardcode dataset numbers. Use unique IDs for bound primitives. Allowed SVG: g,rect,path,circle,ellipse,line,polyline,polygon,text,tspan,defs,clipPath,linearGradient,radialGradient,stop,marker. No image/use/style/script/foreignObject, external URLs, XML declarations, entities. Attributes are standard safe geometry/paint/font attributes; font-family Noto Sans CJK SC or sans-serif. Local url(#id) paints allowed. Bound components and their ancestors cannot have transforms (the engine positions the layer).
Each binding includes field,second_field (empty unless interval), exact metadata unit, element_id, channel, domain_mode (auto recommended), domain_min/domain_max (0/1 when auto), extent (maximum geometric length/radius in pixels, 0..900), palette (hex colors; empty except color). width/height act on rect from its x/y; fill_height acts on rect preserving bottom and requires extent <= original height; area acts on circle radius sqrt(value/max)*extent; signed_width/signed_height act on rect anchored at explicit zero x/y, growing either side; draw the zero baseline visibly. Numeric magnitude needs zero baseline, nonnegative data. signed magnitude is NOT liquid volume. color uses categorical colors or binned numeric palette (3+). interval acts on a rect: x encodes start, width encodes end-start on shared time axis; second_field is end. Area is proportional to value, never radius. Domains auto-adapt but remain shared across rows. Every primary field on EVERY row needs executable binding. Interval tasks additionally require start/end binding; hierarchy tasks require connect_parent=true on an all-record layer. No fictional hierarchy or capacity percentages. A secondary metric requires a separate bound component and explicit legend; no double-use of a component property.
The engine generates legends and exact binding ledger, not automatic record labels: put {{id}} and concise {{FIELD}} labels in your template. Ensure enough room for labels and positive/negative extremes. art_svg should visually integrate the design into a new scene while leaving data readable. No opaque ornament over bound components. notes may explain limitations but cannot substitute for a visible mechanism. The compiler does not repair or invent your design.'''
GRAMMAR+='''
Compatibility contract: letter-spacing, word-spacing, font-style, paint-order and markerUnits are supported. Safe inline style declarations are normalized to supported SVG attributes. Scripts and external resources remain forbidden. Color channels do not use geometric extent; set it to 0 if unused. Categorical identifier fields without unit metadata may use unit="identifier". Painted data-layer bounds, including your local offsets, are checked; a layer origin at zero is legal when its visible contents remain on canvas.
Data-change contract: all exact values, extrema labels and data-dependent annotations must update. Both art_svg and template_svg accept {{max_FIELD}}, {{min_FIELD}}, {{argmax_FIELD}}, {{argmin_FIELD}}, {{imax_FIELD}}, {{imin_FIELD}}, {{sum_FIELD}}, and {{n}}; template_svg also accepts row fields. {{= arithmetic_expression}} safely evaluates the same arithmetic grammar using these numeric statistics, allowing data-driven guide positions. Use placeholders rather than hardcoded observed numbers or named extrema. Values may change nonuniformly and records may be added/removed. Do not place a fixed 0..100 axis around an auto domain. Either bind axis ticks/positions using statistics, or omit that axis and rely on a clearly labeled shared scale and bound exact values. A fixed domain must explicitly reject out-of-range data; it is not an adaptive design. Cyclic positions must use actual supplied order, not i/n when missing months would relabel time. Hierarchy probes preserve aggregate parent sums. No technical compiler, encoding-property or evaluation-disclaimer text in the artwork; the report carries implementation details.
Keep SVG concise: art_svg at most 8000 characters, each template at most 4500 characters. Favor visible structure and data integration over numerous decorative labels. Source-specific mechanisms must be visible through organization or interaction of parts; generic bars inside an attractive frame provide weak inheritance.'''
