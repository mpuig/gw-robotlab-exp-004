"""EXP-004 maze pilot. Run separately in each pinned environment, reference first."""
import argparse
import hashlib
import importlib.metadata as metadata
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

import mujoco as mj
import numpy as np
import torch
from robot_lab import evaluation as ev, report
from robot_lab.random_maze import FLOOR, WALL, HOLE, build_xml

HERE = Path(__file__).resolve().parent
HISTORY = ev.ROOT / 'runs/exp000-v1'
REF, TARGET = '3.17.0', '4.2.0'
MASK = int(mj.mjtState.mjSTATE_INTEGRATION)
FLAGS = {k: int(v) for k, v in mj.mjtState.__members__.items()
         if k.startswith('mjSTATE_') and int(v).bit_count() == 1 and MASK & int(v)}
require = report.require


def digest(a):
    return hashlib.sha256(a.tobytes()).hexdigest()


def same(a, b, label):
    require(a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes(), label)


def load(path):
    with np.load(path, allow_pickle=False) as f:
        return dict(f)


def save(path, obj):
    with path.open('x') as f:
        json.dump(obj, f, indent=2, allow_nan=False)
        f.write('\n')


def archive(out):
    # Smoke audit alone checks only six historic action/pose hashes, not the entire slice.
    ev.verify()
    fresh = out / 'original'
    require((out / 'archive.log').read_text().rstrip().endswith('Report verified.'), 'original audit')
    rows = report.audit(fresh, smoke=True)
    require(len(rows) == 16 and {r['seed'] for r in rows} == {'1000', '10000'}, 'selection')
    names = set(map(report.filename, rows))
    require((HISTORY / 'freeze.json').read_bytes() == (fresh / 'freeze.json').read_bytes(), 'freeze')
    for path in [ev.ROOT / 'evidence/results.csv', HISTORY / 'results.csv']:
        require([r for r in report.read(path) if report.filename(r) in names] == rows, path)
    inputs = [ev.ROOT / name for name in ('scenarios/freeze.json', 'evidence/results.csv',
              'evidence/pilot/traces.json', 'src/robot_lab/report.py', 'src/robot_lab/cli.py')]
    inputs += [HISTORY / 'results.csv', HISTORY / 'freeze.json']
    for name in sorted(names):
        path = HISTORY / 'episodes' / name
        inputs.append(path)
        prior, current = load(path), load(fresh / 'episodes' / name)
        require(prior.keys() == current.keys(), name)
        for k in prior:
            same(prior[k], current[k], (name, k))
    return rows, {str(p.relative_to(ev.ROOT)): ev.sha(p) for p in inputs}


def provenance(inputs):
    lib = Path(mj.__file__).parent
    files = list(lib.glob('libmujoco*.dylib')) + list(lib.glob('_functions*.so')) + list(lib.glob('_structs*.so'))
    require(len(files) >= 3, 'native binaries')
    return dict(python=sys.version, executable_sha256=ev.sha(Path(sys.executable)),
                system=platform.platform(), machine=platform.machine(),
                cpu=subprocess.check_output(['sysctl','-n','machdep.cpu.brand_string'],text=True).strip(),
                uv=subprocess.check_output(['uv','--version'],text=True).strip(),
                package=mj.__version__, native=mj.mj_versionString(), native_id=mj.mj_version(),
                builds={p.name: ev.sha(p) for p in sorted(files)},
                packages=dict(sorted((d.name, d.version) for d in metadata.distributions())),
                environment={k:os.environ[k] for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS',
                    'OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS','PYTHONHASHSEED','PYTHONDONTWRITEBYTECODE')},
                torch_threads=[torch.get_num_threads(),torch.get_num_interop_threads()],
                torch_dtype=str(torch.get_default_dtype()), inputs=inputs,
                scripts={n:ev.sha(HERE/n) for n in ['pilot.py','env.sh','archive.sh','common.txt',REF+'.txt',TARGET+'.txt']})


def model_info(m, board):
    attrs = '''geom_contype geom_conaffinity geom_pos geom_quat geom_size geom_type geom_bodyid
        geom_friction geom_condim geom_priority geom_solref geom_solimp geom_solmix geom_gap geom_margin
        jnt_type jnt_axis jnt_range jnt_qposadr jnt_dofadr dof_damping actuator_trnid actuator_trntype
        actuator_ctrlrange actuator_gainprm actuator_biasprm body_mass body_inertia'''.split()
    options = {k: np.asarray(getattr(m.opt,k)).tolist() for k in dir(m.opt) if not k.startswith('_')}
    enums = {k: cls(getattr(m.opt,k)).name for k, cls in [('integrator',mj.mjtIntegrator),
             ('solver',mj.mjtSolver),('cone',mj.mjtCone),('jacobian',mj.mjtJacobian)]}
    xml = (ev.ROOT/'assets/maze.xml').read_bytes() if board == 'fixed' else build_xml().encode()
    return dict(xml_sha256=hashlib.sha256(xml).hexdigest(),
                joints=[m.joint(i).name for i in range(m.njnt)],
                actuators=[m.actuator(i).name for i in range(m.nu)],
                bodies=[m.body(i).name for i in range(m.nbody)], masses=m.body_mass.tolist(),
                friction=np.unique(m.geom_friction,axis=0).tolist(), options=options, enums=enums,
                arrays={k:digest(getattr(m,k)) for k in attrs if hasattr(m,k)},
                mask=MASK, size=mj.mj_stateSize(m,MASK),
                fields={k:[v,mj.mj_stateSize(m,v)] for k,v in FLAGS.items()})


def state(m,d,flag=MASK):
    a = np.empty(mj.mj_stateSize(m,flag))
    mj.mj_getState(m,d,a,flag)
    return a


def reset_check(env, goal, obs, row):
    m,d = env.model,env.data
    require(ev.scenario_hash(env)==row['initial_sha256'], 'initial fingerprint')
    require(m.opt.timestep==0.002 and d.qpos.dtype==np.float64 and obs.dtype==np.float32, 'precision/schedule')
    require(mj.mj_stateSize(m,MASK)==54 and sum(FLAGS.values())==MASK, 'state schema')
    if hasattr(env,'grid'):
        for ids,kind in [(env.wall_ids,WALL),(env.floor_ids,FLOOR),(env.hole_ids,HOLE)]:
            require(np.all(m.geom_contype[ids.reshape(*env.grid.shape,-1)] == (env.grid==kind)[...,None]), 'switches')
        require(np.array_equal(m.geom_contype,m.geom_conaffinity), 'affinity')
    scratch = mj.MjData(m)
    full = state(m,d)
    same(full,np.concatenate([state(m,d,v) for v in FLAGS.values()]),'field order')
    mj.mj_setState(m,scratch,full,MASK)
    same(full,state(m,scratch),'native restore')
    reset = dict(scenario=ev.scenario_hash(env), affinity=digest(m.geom_conaffinity),
                 sites=digest(m.site_pos),goal=goal.tolist(),cell=list(map(int,env.cell)),
                 obs=digest(obs),tilt=env.tilt.tolist(),xpos=digest(d.xpos),xmat=digest(d.xmat),
                 fields={k:digest(state(m,d,v)) for k,v in FLAGS.items() if mj.mj_stateSize(m,v)})
    return scratch, reset


def observation(obs):
    if isinstance(obs,dict):
        return np.concatenate([obs['vec'],obs['grid'].ravel()])
    return obs.copy()


def predict(env, row, obs):
    name=row['model']
    if name=='zero':
        return np.zeros(2)
    if name=='expert':
        return (ev.maze_env if row['board']=='fixed' else ev.maze_rand_env).expert_action(env)
    return ev.policy(name).predict(obs,deterministic=True)[0]


def rollout(row, mode, tape, models, prior_reset, ref_ctrl):
    board=row['board']
    env=ev.environment(board,row['model'],row['start']=='random')
    m,d=env.model,env.data
    if board not in models:
        models[board]=model_info(m,board)
    obs,_=env.reset(seed=int(row['seed']))
    goal=getattr(env,'goal_xy',ev.maze_env.GOAL_XY)
    same(tape['target'],goal,'nominal goal')
    scratch,reset=reset_check(env,goal,observation(obs),row)
    if prior_reset is not None:
        require(prior_reset==reset, 'reset mismatch')
    trace={k:[] for k in ('time','qpos','qvel','xpos','obs','cell','actions','ctrl','ncon')}
    outcome=None
    while True:
        i=env.steps
        require(i==len(trace['actions']) and abs(d.time-i*.02)<1e-8, 'clock')
        require(not d.warning.number.any() and np.isfinite(state(m,d)).all() and np.isfinite(d.qacc).all(), 'physics')
        require(len(d.contact)==d.ncon and np.isfinite(d.contact.dist).all(), 'contacts')
        if d.ncon:
            require(m.geom_contype[d.contact.geom].all(), 'disabled contact')
        for k,v in dict(time=d.time,qpos=d.qpos,qvel=d.qvel,xpos=d.xpos[env.ball],
                        obs=observation(obs),cell=env.cell,ncon=d.ncon).items():
            require(np.isfinite(v).all(), k)
            trace[k].append(np.copy(v))
        if outcome:
            break
        if mode=='fixed' and i==len(tape['actions']):
            outcome='censored'
            break
        a=tape['actions'][i] if mode=='fixed' else predict(env,row,obs)
        require(a.shape==(2,) and np.isfinite(a).all(), 'action')
        expected=np.clip(env.tilt + np.clip(a,-1,1)*.02,-.25,.25)
        if mode=='fixed' and ref_ctrl is not None:
            same(expected,ref_ctrl[i],'fixed controls')
        obs,reward,term,trunc,info=env.step(a)
        same(d.ctrl,expected,'applied tilt')
        trace['actions'].append(a.copy())
        trace['ctrl'].append(d.ctrl.copy())
        if i==0:
            # Check the bindings on an independent native copy, not the live environment.
            scratch.ctrl[:]=expected
            mj.mj_step(m,scratch,nstep=10)
            same(state(m,d),state(m,scratch),'batched state')
            same(d.xpos,scratch.xpos,'batched xpos')
            require(not scratch.warning.number.any(),'batched warning')
        dist=np.linalg.norm(d.xpos[env.ball,:2]-goal)
        won=dist<.04
        fell=d.xpos[env.ball,2] < (ev.maze_rand_env.TRAY_Z-.1 if board=='generated' else .2)
        require(np.isfinite(reward) and info['success']==won and term==(won or fell) and trunc==(i+1==1500),'score')
        outcome='goal' if won else 'fall' if fell else 'timeout' if trunc else None
    data={k:np.asarray(v) for k,v in trace.items()}
    q=data['qpos']
    metrics=dict(outcome=outcome, commands=i, seconds=d.time, margin_mm=1000*(.04-dist),
                 travel_m=np.linalg.norm(np.diff(q[:,2:4],axis=0),axis=1).sum(),
                 peak_axis_deg=np.degrees(np.abs(q[:,:2]).max()), clock_max_s=np.max(abs(data['time']-np.arange(i+1)*.02)))
    if mj.__version__==REF:
        for k in ['actions','qpos']:
            same(data[k],tape[k],k)
        require(i==int(row['steps']) and d.time==float(tape['seconds']) and outcome==row['outcome'] and
                round(1000*dist,3)==float(row['final_xy_mm']) and round(metrics['travel_m'],6)==float(row['travel_m'])
                and round(metrics['peak_axis_deg'],4)==float(row['max_axis_deg']), 'archive metrics')
    return data,reset,metrics


def run(out,version):
    require(version==mj.__version__==mj.mj_versionString() and platform.python_version()=='3.12.8','runtime')
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    rows,inputs=archive(out)
    runtime=provenance(inputs)
    prior=None
    if version==TARGET:
        prior=json.loads((out/REF/'verified.json').read_text())
        baseline=prior['runtime']
        for k in runtime.keys()-{'package','native','native_id','builds','packages'}:
            require(runtime[k]==baseline[k],k)
        def common(packages):
            return {k:v for k,v in packages.items() if not k.lower().startswith('mujoco')}
        require(common(runtime['packages'])==common(baseline['packages']),'dependencies')
    folder=out/version
    folder.mkdir()
    models,resets,episodes={},{},{}
    def fail(message):
        raise RuntimeError(message)
    mj.set_mju_user_warning(fail)
    for row in rows:
        name=report.filename(row)
        tape=load(out/'original/episodes'/name)
        if prior:
            resets[name]=prior['resets'][name]
            ref=out/REF/'fixed'/name
            require(ev.sha(ref)==prior['episodes']['fixed/'+name]['sha256'],ref)
            ref_ctrl=load(ref)['ctrl']
        else:
            ref_ctrl=None
        for mode in ['native','fixed']:
            path=folder/mode/name
            path.parent.mkdir(exist_ok=True)
            data,reset,metrics=rollout(row,mode,tape,models,resets.get(name),ref_ctrl)
            resets[name]=reset
            if mode=='native':
                live=data
                if not prior:
                    ref_ctrl=data['ctrl']
            elif not prior:
                for k in live:
                    same(live[k],data[k],(name,k))
            np.savez_compressed(path,**data)
            episodes[mode+'/'+name]=dict(**metrics,sha256=ev.sha(path))
        print(version,name,flush=True)
    require(len(episodes)==32,'coverage')
    save(folder/'verified.json',dict(runtime=runtime,models=models,resets=resets,episodes=episodes))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('version',choices=[REF,TARGET])
    args=parser.parse_args()
    run(args.out,args.version)
