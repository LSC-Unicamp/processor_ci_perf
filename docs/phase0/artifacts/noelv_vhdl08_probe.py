from pathlib import Path
import json, hashlib, subprocess, time, shutil, sys
base=Path('/home/gabcro/Code/Processor_CI/RV-Bench')
config=base/'config/cores/NOEL-V.json'
root=base/'work/NOEL-V/src'
scratch=Path('/tmp/perf-p0-vhdl-run')
files=json.loads(config.read_text())['files']
libdirs={n:scratch/n for n in ('grlib','techmap','gaisler')}
for p in libdirs.values():p.mkdir(exist_ok=True)
paths=['-P'+str(p) for p in libdirs.values()]
run={'config_sha256':hashlib.sha256(config.read_bytes()).hexdigest(),'source_root':str(root),'ghdl':subprocess.check_output(['/usr/bin/ghdl','--version'],text=True).splitlines()[0],'files':[],'steps':[]}
for i,e in enumerate(files):
 p=root/e['file'];b=p.read_bytes();run['files'].append({'path':e['file'],'library':e['library'],'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
with (scratch/'run.log').open('w') as log:
 for i,e in enumerate(files):
  argv=['/usr/bin/ghdl','-a','--std=08','-fsynopsys','--work='+e['library'],'--workdir='+str(libdirs[e['library']]),*paths,str(root/e['file'])]
  t=time.monotonic();p=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
  record={'step':'analyze','index':i,'argv':argv,'exit_code':p.returncode,'elapsed_s':round(time.monotonic()-t,3)};run['steps'].append(record)
  log.write(f'=== {i} {e["library"]} {e["file"]} rc={p.returncode} ===\n'+p.stdout);log.flush()
  if p.returncode:
   run['status']='failed_analysis';break
 else:
  argv=['/usr/bin/ghdl','-e','--std=08','-fsynopsys','--work=gaisler','--workdir='+str(libdirs['gaisler']),*paths,'noelvcpu']
  t=time.monotonic();p=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
  run['steps'].append({'step':'elaborate','argv':argv,'exit_code':p.returncode,'elapsed_s':round(time.monotonic()-t,3)})
  log.write(f'=== elaborate rc={p.returncode} ===\n'+p.stdout);log.flush()
  run['status']='elaborated' if p.returncode==0 else 'failed_elaboration'
(scratch/'run.json').write_text(json.dumps(run,indent=2)+'\n')
print(run['status'],len(run['steps']),'last_exit',run['steps'][-1]['exit_code'],flush=True)
sys.exit(run['steps'][-1]['exit_code'])
