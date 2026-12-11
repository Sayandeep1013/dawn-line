"""
Step 3 of the pipeline: PNG -> KTX2 (Basis Universal), the format Andrew Woan's site uses.
KTX2 stays compressed on the GPU, so it loads and uploads faster than PNG.
Runs basisu one file at a time with at most 2 threads.
usage: python -I compress.py <basisu.exe> <pipeline/out> <site/assets>
"""
import json, os, shutil, subprocess, sys, time

BASISU, SRC, DST = sys.argv[1:4]
TEX = os.path.join(DST, 'tex'); os.makedirs(TEX, exist_ok=True)
man = json.load(open(os.path.join(SRC, 'manifest.json')))
jobs = []
for a, info in man['atlases'].items():
    for v in ('ab' if info['boil'] else 'a'):
        hq = a in ('train', 'village', 'sky')        # the hero atlases: UASTC keeps the paint crisp (no ETC1S smear)
        jobs.append((f'atlas_{a}_{v}.png', ['-mip_clamp'] + (['-uastc', '-uastc_level', '2', '-uastc_rdo_l', '1.0'] if hq else [])))
jobs += [('ground.png', []), ('rails.png', [])]
total = 0
for png, extra in jobs:
    t = time.time()
    cmd = [BASISU, os.path.join(SRC, png), '-ktx2', '-mipmap', '-q', '255', '-comp_level', '2',
           '-max_threads', '2', '-output_path', TEX] + extra
    r = subprocess.run(cmd, capture_output=True, text=True)
    out = os.path.join(TEX, png[:-4] + '.ktx2')
    if r.returncode or not os.path.exists(out): print(r.stdout[-800:], r.stderr[-800:]); sys.exit('basisu failed on ' + png)
    total += os.path.getsize(out)
    print(f'{png:28s} -> {os.path.getsize(out) // 1024:5d} KB  ({time.time() - t:.1f}s)', flush=True)
shutil.copy(os.path.join(SRC, 'grain.png'), os.path.join(DST, 'grain.png'))
for f in ('minimap.png', 'mm_train.png'): shutil.copy(os.path.join(SRC, f), os.path.join(DST, f))     # page images, not textures
man_small = {'atlases': man['atlases']}
json.dump(man_small, open(os.path.join(DST, 'atlases.json'), 'w'))
print(f'total textures: {total // 1024} KB')
