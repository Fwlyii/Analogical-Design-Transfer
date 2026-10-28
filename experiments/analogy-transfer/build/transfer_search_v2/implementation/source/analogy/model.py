"""Bounded, resumable, tool-disabled Codex inference. Never reads credentials."""
import fcntl,hashlib,json,os,re,signal,statistics,subprocess,threading,time
from datetime import datetime,timedelta,timezone
from pathlib import Path
import jsonschema
from schema import SCHEMAS

ROOT=Path(__file__).resolve().parents[2]
FROZEN_RUNS={'mechanism_transfer','transfer_search'}
RUN_ID=os.environ.get('ANALOGY_RUN','transfer_search_v2')
if not re.fullmatch(r'[a-z][a-z0-9_]*',RUN_ID):raise ValueError('Invalid experiment run id')
OUT=ROOT/'build'/RUN_ID
CN=timezone(timedelta(hours=8))
STOP=threading.Event()
def now(): return datetime.now(CN).isoformat(timespec='seconds')
def read(path): return json.loads(Path(path).read_text(encoding='utf-8'))
def write(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(path)
def digest(data): return hashlib.sha256(data).hexdigest()

class Halt(Exception): pass
class Model:
    def __init__(self,max_hours=24,call_cap=960):
        if RUN_ID in FROZEN_RUNS:raise RuntimeError('Original experiment is frozen. Use transfer_search_v2 for corrected execution.')
        OUT.mkdir(parents=True,exist_ok=True)
        self.lock=(OUT/'queue.lock').open('a')
        fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        self.started=time.monotonic();self.max_hours=max_hours;self.cap=call_cap;self.child=None
        self.mutex=threading.RLock();self.calls=0;self.consecutive_failures=0
        self.completed={};self.timings=[];self.current_job=None
        cfg=Path(os.environ.get('CODEX_HOME',str(Path.home()/'.codex')))/'config.toml'
        content=cfg.read_text(encoding='utf-8') if cfg.exists() else ''
        self.config={}
        for key in ['model','model_reasoning_effort']:
            m=re.search(r'^'+key+r'\s*=\s*"([^"]+)"',content,re.M)
            self.config[key]=m.group(1) if m else 'CLI default'
        self.config['cli_version']=subprocess.check_output(['codex','--version'],text=True).strip()
        auth=subprocess.run(['codex','login','status'],capture_output=True,text=True,timeout=20)
        if auth.returncode: raise RuntimeError('Codex login is not available')
        self.state={'status':'running','started_at':now(),'planned_model_jobs':810,
            'planned_units':72,'finished_units':0,'phase':'preparing','config':self.config,
            'call_cap':call_cap,'max_hours':max_hours,'pid':os.getpid(),
            'scope':'Development pilot; model screening is not independent human evidence',
            'auth_mode':'existing Codex login; no token extraction',
            'hard_deadline':(datetime.now(CN)+timedelta(hours=max_hours)).isoformat(timespec='seconds')}
        for name,schema in SCHEMAS.items(): write(OUT/'schemas'/f'{name}.json',schema)
        for meta in (OUT/'jobs').glob('*/meta.json'):
            data=read(meta)
            if data.get('status')=='succeeded':
                self.completed[data['job_id']]=data
                if data.get('elapsed_s'):self.timings.append(data['elapsed_s'])
        self.save()
        threading.Thread(target=self.heartbeat,daemon=True).start()
    def event(self,event,**fields):
        row=dict(time=now(),event=event,**fields)
        with (OUT/'events.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(row,ensure_ascii=False)+'\n')
        print(json.dumps(row,ensure_ascii=False),flush=True)
    def save(self,**fields):
        with self.mutex:
            self.state.update(fields)
            avg=statistics.mean(self.timings[-40:]) if self.timings else 0
            eta=None
            # Source extraction is much faster than scene generation. Do not
            # extrapolate an entire design run from those first cached/light jobs.
            if self.state['finished_units']>=6:
                units=self.state['planned_units']
                counts={'card':6,'retrieval':units//6,'plan':2*units,'scene':4*units,'review':4*units,'audit':units}
                remaining_seconds=0
                for kind,total in counts.items():
                    jobs=[m for m in self.completed.values() if m['kind']==kind]
                    durations=[m['elapsed_s'] for m in jobs if m.get('elapsed_s',0)>0]
                    remaining=max(0,total-len(jobs))
                    if remaining and not durations:break
                    remaining_seconds+=remaining*(statistics.mean(durations[-20:]) if durations else 0)
                else:eta=datetime.now(CN)+timedelta(seconds=remaining_seconds)
            if self.state['status'] in {'completed','completed_with_failures'}:eta=datetime.now(CN)
            if self.state['status'] in {'stopped_with_checkpoint','failed'}:eta=None
            self.state.update(updated_at=now(),completed_model_jobs=len(self.completed),
                model_calls_this_launch=self.calls,current_job=self.current_job,
                mean_recent_call_seconds=round(avg,2),estimated_finish=eta.isoformat(timespec='seconds') if eta else None,
                eta_basis='Pending six complete units; then separate mean durations by job type. Upper remaining job counts include skipped reviews; retries and stop limits may prevent full completion.')
            write(OUT/'status.json',self.state)
    def heartbeat(self):
        while not STOP.wait(20):self.save(heartbeat_at=now())
    def budget(self):
        if STOP.is_set() or (OUT/'STOP').exists():raise Halt('Stop requested; checkpoint saved')
        if self.calls>=self.cap:raise Halt('Model-call cap reached; checkpoint saved')
        if time.monotonic()-self.started>=self.max_hours*3600:raise Halt('Wall-clock limit reached; checkpoint saved')
    def invoke(self,jid,kind,prompt,images=(),metadata=None):
        self.budget();folder=OUT/'jobs'/jid;folder.mkdir(parents=True,exist_ok=True)
        schema=SCHEMAS[kind]
        signature=digest((json.dumps(schema,sort_keys=True)+json.dumps(self.config,sort_keys=True)+prompt).encode()+b''.join(Path(x).read_bytes() for x in images))
        result=folder/'result.json';meta_path=folder/'meta.json'
        if meta_path.exists():
            previous=read(meta_path)
            if previous.get('input_sha256')!=signature:
                raise RuntimeError('Input changed for immutable job '+jid+'; use a deliberate new job ID')
            if previous.get('status')=='succeeded' and result.exists():
                data=read(result);jsonschema.validate(data,schema);return data
        # Only target-free source analyses may be reused. Designs and visual
        # judgments from the old compiler are never reused as corrected outcomes.
        if kind=='card':
            old=ROOT/'build/mechanism_transfer/jobs'/jid
            if (old/'meta.json').exists() and (old/'result.json').exists():
                previous=read(old/'meta.json')
                if previous.get('status')=='succeeded' and previous.get('input_sha256')==signature:
                    data=read(old/'result.json');jsonschema.validate(data,schema)
                    cached=dict(previous,elapsed_s=0,usage={},reused_from=str(old.relative_to(ROOT)),reused_at=now(),online_model_calls=0)
                    write(result,data);write(meta_path,cached)
                    self.completed[jid]=cached;self.save(last_completed=jid)
                    self.event('source_card_reused',job=jid);return data
        (folder/'prompt.txt').write_text(prompt,encoding='utf-8')
        initial=dict(job_id=jid,kind=kind,input_sha256=signature,config=self.config,
            images=[str(Path(x).relative_to(ROOT)) for x in images],metadata=metadata or {})
        command=['codex','exec','--skip-git-repo-check','--ephemeral','--sandbox','read-only',
            '--disable','apps','--disable','shell_tool','--disable','multi_agent',
            '-c','web_search="disabled"','--json','--color','never','-C',str(OUT/'inference'),
            '--output-schema',str(OUT/'schemas'/f'{kind}.json'),'--output-last-message',str(result)]
        for img in images:command+=['--image',str(img)]
        command+=['-']
        (OUT/'inference').mkdir(exist_ok=True)
        past=list(folder.glob('attempt-*.json'))
        for attempt in range(len(past)+1,len(past)+3):
            self.budget();self.calls+=1;self.current_job=jid;self.save(phase=kind)
            if result.exists():result.unlink()
            write(meta_path,dict(initial,status='running',attempt=attempt,started_at=now()))
            self.event('model_started',job=jid,kind=kind,attempt=attempt)
            started=time.monotonic();usage={};error=None
            events=folder/f'events-{attempt}.jsonl';stderr=folder/f'stderr-{attempt}.log'
            with events.open('w',encoding='utf-8') as log,stderr.open('w',encoding='utf-8') as err:
                self.child=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=log,stderr=err,
                    text=True,encoding='utf-8',start_new_session=True)
                try:
                    remaining=self.max_hours*3600-(time.monotonic()-self.started)
                    self.child.communicate(prompt,timeout=min(720,max(1,remaining)))
                    if self.child.returncode:raise RuntimeError('Codex exit '+str(self.child.returncode))
                    data=read(result);jsonschema.validate(data,schema)
                except subprocess.TimeoutExpired:
                    os.killpg(self.child.pid,signal.SIGTERM)
                    try:self.child.wait(timeout=10)
                    except subprocess.TimeoutExpired:os.killpg(self.child.pid,signal.SIGKILL);self.child.wait()
                    error='model-call timeout'
                except Exception as exc:error=type(exc).__name__+': '+str(exc)[:300]
                finally:self.child=None
            for line in events.read_text(encoding='utf-8').splitlines():
                try:
                    event=json.loads(line)
                    if event.get('usage'):usage=event['usage']
                except ValueError:pass
            elapsed=round(time.monotonic()-started,3)
            attempt_data=dict(initial,attempt=attempt,elapsed_s=elapsed,usage=usage,
                status='failed' if error else 'succeeded',error=error,finished_at=now())
            write(folder/f'attempt-{attempt}.json',attempt_data);write(meta_path,attempt_data)
            if not error:
                self.completed[jid]=attempt_data;self.timings.append(elapsed);self.consecutive_failures=0
                self.current_job=None;self.save(last_completed=jid);self.event('model_succeeded',job=jid,elapsed_s=elapsed)
                return data
            self.event('model_failed',job=jid,error=error)
            diagnostic=(stderr.read_text(encoding='utf-8')+events.read_text(encoding='utf-8'))[-20000:].lower()
            if any(x in diagnostic for x in ['usage limit','quota exceeded','insufficient_quota','not logged in']):
                raise Halt('Model account quota/authentication unavailable; checkpoint saved')
            delay=60 if any(x in diagnostic for x in ['rate limit','429']) else 5
            if STOP.wait(delay):raise Halt('Stop requested')
        self.consecutive_failures+=1
        if self.consecutive_failures>=3:raise Halt('Three consecutive inference jobs failed; checkpoint saved')
        raise RuntimeError('Inference failed: '+jid)
