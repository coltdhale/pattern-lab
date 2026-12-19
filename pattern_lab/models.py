"""Very small binary-image primitives with stable model IDs.

The input is a 0/1 grid. These hand-written threshold detectors are deliberately
tiny stand-ins for learned dot/line units; they are safe and easy to replace.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class Model:
    model_id: str
    label: str
    detect: object

def normalize_grid(value):
    if isinstance(value, str):
        rows=[row.strip() for row in value.strip().splitlines() if row.strip()]
        if not rows or any(len(row)!=len(rows[0]) for row in rows): raise ValueError('image must be a rectangular grid')
        if any(set(row)-set('.#01 ') for row in rows): raise ValueError('image grid uses only ., #, 0, and 1')
        grid=[[1 if c in '#1' else 0 for c in row] for row in rows]
    elif isinstance(value, list) and value and all(isinstance(row,list) for row in value):
        grid=[[1 if bool(c) else 0 for c in row] for row in value]
    else: raise ValueError('image must be a text grid or 2D array')
    if len(grid)>64 or len(grid[0])>64 or any(len(row)!=len(grid[0]) for row in grid): raise ValueError('image grid must be rectangular and at most 64x64')
    return grid

class ModelChain:
    def __init__(self):
        self.models=[
          Model('M0001','dot',lambda g: sum(map(sum,g))==1),
          Model('M0002','horizontal_line',lambda g: any(sum(row)>=max(2,len(row)*.75) for row in g)),
          Model('M0003','vertical_line',lambda g: any(sum(g[y][x] for y in range(len(g)))>=max(2,len(g)*.75) for x in range(len(g[0])))),
          Model('M0004','diagonal_down',lambda g: len(g)==len(g[0]) and sum(g[i][i] for i in range(len(g)))>=max(2,len(g)*.75)),
          Model('M0005','diagonal_up',lambda g: len(g)==len(g[0]) and sum(g[i][-1-i] for i in range(len(g)))>=max(2,len(g)*.75)),
          Model('M0006','corner',lambda g: len(g)>=2 and len(g[0])>=2 and any(g[y][x] and (g[y+1][x] or g[y][x+1]) for y in range(len(g)-1) for x in range(len(g[0])-1))),
        ]
    def run(self, image):
        grid=normalize_grid(image)
        activations=[{'model_id':m.model_id,'label':m.label,'fired':bool(m.detect(grid))} for m in self.models]
        return {'width':len(grid[0]),'height':len(grid),'activations':activations,'firing_ids':[a['model_id'] for a in activations if a['fired']]}
