from pathlib import Path
import json, hashlib, subprocess, time, shutil, sys
base=Path('/home/gabcro/Code/Processor_CI/RV-Bench')
config=base/'config/cores/NOEL-V.json'
root=base/'work/NOEL-V/src'
scratch=Path('/tmp/perf-p0-vhdl93-libs')
files=json.loads(config.read_text())['files']
mem_kib=int(next(line.split()[1] for line in Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemAvailable:')))
tmp_kib=shutil.disk_usage('/tmp').free//1024
preflight={'mem_available_kib':mem_kib,'tmp_free_kib':tmp_kib,'mem_threshold_kib':12*1024*1024,'tmp_threshold_kib':4*1024*1024}
run={'config_sha256':hashlib.sha256(config.read_bytes()).hexdigest(),'source_root':str(root),'ghdl':subprocess.check_output(['/usr/bin/ghdl','--version'],text=True).splitlines()[0],'preflight':preflight,'files':[],'steps':[]}
for entry in files:
 p=root/entry['file'];b=p.read_bytes();run['files'].append({'path':entry['file'],'authored_library':entry['library'],'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
if mem_kib<preflight['mem_threshold_kib'] or tmp_kib<preflight['tmp_threshold_kib']:
 run['status']='deferred_resource_gate';(scratch/'run93libs.json').write_text(json.dumps(run,indent=2)+'\n');print(run['status'],mem_kib,tmp_kib,flush=True);sys.exit(3)
libs={name:scratch/name for name in ('grlib','techmap','gaisler')}
for p in libs.values():p.mkdir(exist_ok=True)
paths=['-P'+str(p) for p in libs.values()]
with (scratch/'run93libs.log').open('w') as log:
 for i,entry in enumerate(files):
  argv=['/usr/bin/ghdl','-a','--std=93c','-Wno-hide','--work='+entry['library'],'--workdir='+str(libs[entry['library']]),*paths,str(root/entry['file'])]
  t=time.monotonic();p=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
  run['steps'].append({'step':'analyze','index':i,'argv':argv,'exit_code':p.returncode,'elapsed_s':round(time.monotonic()-t,3)})
  log.write(f'=== {i} {entry["library"]} {entry["file"]} rc={p.returncode} ===\n'+p.stdout);log.flush()
  if p.returncode:
   run['status']='failed_analysis';break
 else:
  argv=['/usr/bin/ghdl','-e','--std=93c','-Wno-hide','--work=gaisler','--workdir='+str(libs['gaisler']),*paths,'noelvcpu']
  t=time.monotonic();p=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
  run['steps'].append({'step':'elaborate','argv':argv,'exit_code':p.returncode,'elapsed_s':round(time.monotonic()-t,3)})
  log.write(f'=== elaborate rc={p.returncode} ===\n'+p.stdout);log.flush()
  run['status']='elaborated' if p.returncode==0 else 'failed_elaboration'
(scratch/'run93libs.json').write_text(json.dumps(run,indent=2)+'\n')
print(run['status'],len(run['steps']),run['steps'][-1]['exit_code'],flush=True)
sys.exit(run['steps'][-1]['exit_code'])
