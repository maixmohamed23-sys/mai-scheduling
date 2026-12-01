"""Generate mai_app/mai_sim.py from the validated cumulative notebook, copying code cells verbatim.
Only experiment loops are cut (the regression check at the end of the policy-hook cell, and everything after
the policy definitions in the priority cell). argv: notebook.ipynb out.py"""
import sys, nbformat, hashlib
nbp, out = sys.argv[1:3]
nb = nbformat.read(nbp, as_version=4)
src = lambda i: nb.cells[i].source
c3, c4, c5, c21, c28, c36 = src(3), src(4), src(5), src(21), src(28), src(36)
assert c3.startswith('import zipfile') and c5.startswith('def run_simulation(')
assert c21.startswith('# Study v3, part 2') and c28.startswith('# Study v4, part 3') and c36.startswith('# Study v6:')
c28_defs = c28.split('# Regression check:')[0]
c36_defs = c36.split('METHODS6 = ')[0]
header = f'''"""Mai scheduling simulator: validated code extracted from {nbp.split('/')[-1]}.
DO NOT EDIT BY HAND: regenerate with make_mai_sim.py. Each block below is copied verbatim from the
notebook cell named in its banner, so the app runs exactly the code that produced the thesis results.
Source notebook SHA-256: {hashlib.sha256(open(nbp, 'rb').read()).hexdigest()}
"""
import os as _os
from pathlib import Path as _Path
_HERE = _Path(__file__).resolve().parent
ZIP_NAME = _os.environ.get('MAI_DATA_ZIP', str(_HERE / 'Data for Flexible Packaging Scheduling.zip'))
_os.chdir(_os.environ.get('MAI_WORKDIR', str(_HERE)))  # cell 3 extracts the data next to the app
'''
parts = [header]
for name, code in [('cell 3: data loading', c3), ('cell 4: routes, machines, eligibility', c4),
                   ('cell 5: event-driven simulator run_simulation', c5),
                   ('cell 21: logged rolling CP-SAT planner and schedule verifier', c21),
                   ('cell 28 (definitions only): policy hook run_simulation_policy', c28_defs),
                   ('cell 36 (definitions only): priority-aware policies ATC and Priority-first LS', c36_defs)]:
    parts.append(f'\n# {"=" * 100}\n# Verbatim from notebook {name}\n# {"=" * 100}\n{code}\n')
open(out, 'w').write(''.join(parts))
print('written', out)
