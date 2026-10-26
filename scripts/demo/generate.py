import os,sys,json,subprocess
from pathlib import Path
import httpx2,pyoxigraph
S=Path(os.environ.get('DMW_DEMO_ROOT', r'C:\Users\Johannes\Documents\DMW\.local\demo\ready'))
R=Path(r'C:\Users\Johannes\Documents\DMW\.local\wt\demo-rehearsal')
dataset,number=sys.argv[1:3]
c=httpx2.Client(base_url='http://127.0.0.1:8086',timeout=240)
s=c.post('/api/accounts/sessions',json={'email':'cora.curator@example.invalid','password':'correct horse battery staple','transport':'bearer'}).json()
c.headers['Authorization']='Bearer '+s['session_token']
v=c.get(f'/api/datasets/{dataset}/versions/{number}').json()
p=c.get(f'/api/datasets/{dataset}/versions/{number}/package');p.raise_for_status()
(S/f'release-{number}.nq').write_bytes(p.content)
quads=list(pyoxigraph.parse(p.content,format=pyoxigraph.RdfFormat.N_QUADS))
models=sorted({q.graph_name.value for q in quads if q.predicate.value=='http://www.w3.org/1999/02/22-rdf-syntax-ns#type' and str(q.object) in ['<http://www.w3.org/2002/07/owl#Class>','<http://www.w3.org/2002/07/owl#DatatypeProperty>','<http://www.w3.org/2002/07/owl#ObjectProperty>']})
fixture='urn:dmw:m39:FIXTURE:shapes'
for t in pyoxigraph.parse((S/'FIXTURE-rg-shapes.ttl').read_bytes(),format=pyoxigraph.RdfFormat.TURTLE):
 quads.append(pyoxigraph.Quad(t.subject,t.predicate,t.object,pyoxigraph.NamedNode(fixture)))
(S/'generator-input.nq').write_bytes(pyoxigraph.serialize(quads,format=pyoxigraph.RdfFormat.N_QUADS))
(S/'labels.toml').write_text('label_predicates = ["http://www.w3.org/2000/01/rdf-schema#label", "https://hisqu.de/fco#surfaceForm", "https://hisqu.de/fco#variantNameForThePerson"]\n')
cmd=['uv','run','--no-sync','--directory',str(R/'tools/researchspace-config'),'python','-m','dmw_researchspace.generate','--release',str(S/'generator-input.nq'),'--config',str(S/'labels.toml'),'--publication',v['iri'],'--shapes-graph',fixture,'--dmw-origin','http://localhost:5173','--output',str(R/'.local/researchspace')]
for m in models:cmd+=['--model-graph',m]
subprocess.run(cmd,cwd=R,check=True)
subprocess.run(['uv','run','--no-sync','--directory',str(R/'tools/researchspace-config'),'python','-m','dmw_researchspace.install',str(R/'.local/researchspace')],cwd=R,check=True)
(S/'generator-receipt.json').write_text(json.dumps({'publication':v['iri'],'model_graphs':models,'fixture_shapes_graph':fixture},indent=2))
