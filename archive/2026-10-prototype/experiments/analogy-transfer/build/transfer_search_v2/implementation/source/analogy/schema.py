"""Strict inference contracts for the mechanism-transfer development experiment."""
S={'type':'string'}
N={'type':'number'}
B={'type':'boolean'}
I={'type':'integer'}
def obj(**props): return {'type':'object','properties':props,'required':list(props),'additionalProperties':False}
def arr(item=S): return {'type':'array','items':item}
def pair(item): return {'type':'array','items':item,'minItems':2,'maxItems':2}
def enum(*items): return {'type':'string','enum':list(items)}
REQUIREMENTS=obj(capacity=B,time=B,hierarchy=B,nonnegative=B,additive=B)
MECHANISM=obj(id=S,name=S,abstraction=enum('specific_operation','generalized_operation'),evidence=arr(),roles=arr(),relations=arr(),operation=S,purpose=S,invariants=arr(),freedoms=arr(),conditions=arr(),requirements=REQUIREMENTS,uncertainties=arr())
CARD=obj(observations=arr(),mechanisms=pair(MECHANISM),distinctive_expression=arr(),uncertainties=arr())
OPTION=obj(source_id=S,mechanism_id=S,decision=enum('transfer','partial','reject','data_first'),carrier=S,family=S,composition=S,mapping=arr(),encoding_plan=arr(),rationale=S,conflicts=arr())
PLAN=obj(options=pair(OPTION),selection_explanation=S)
BIND=obj(field=S,second_field=S,unit=S,element_id=S,channel=enum('width','height','fill_height','area','signed_width','signed_height','color','interval'),domain_mode=enum('auto','fixed'),domain_min=N,domain_max=N,extent=N,palette=arr())
LAYER=obj(id=S,selector=enum('all','leaves','parents'),x=S,y=S,template_svg={'type':'string','maxLength':4500},bindings=arr(BIND),connect_parent=B)
SCENE=obj(title=S,subtitle=S,carrier=S,family=S,description=S,background=S,art_svg={'type':'string','maxLength':8000},layers=arr(LAYER),notes=arr())
REVIEW=obj(observed_mechanism=S,matched_mechanism_ids=arr(),readability=enum('clear','partial','poor','unassessed'),aesthetics=enum('coherent','mixed','weak','unassessed'),task_fit=enum('appropriate','partial','poor','unassessed'),mechanism_visible=enum('clear','partial','absent','not_applicable','unassessed'),data_adaptation=enum('consistent','problems','unassessed'),problems=arr(),repair_route=enum('none','render','layout','carrier','mechanism'),instructions=arr(),verdict=enum('keep','revise','reject','unassessed'))
AUDIT=obj(inheritance=enum('clear','partial','absent','not_applicable','uncertain'),expression_reuse=enum('low_visible_overlap','some_overlap','concerning','not_applicable','uncertain'),source_specific_details=arr(),new_expression=arr(),problems=arr(),judgment_limits=S)
RETRIEVAL=obj(ranking=arr(obj(source_id=S,mechanism_id=S,fit=enum('compatible','partial','incompatible'),reason=S)),uncertainties=arr())
SCHEMAS={'card':CARD,'plan':PLAN,'scene':SCENE,'review':REVIEW,'audit':AUDIT,'retrieval':RETRIEVAL}
