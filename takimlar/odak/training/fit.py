import numpy as np
rng=np.random.default_rng(42)
# Turuncu işaretin HSV dağılımını öğren
x=rng.normal([14,215,200],[6,45,54],(2000,3)).clip(0,[179,255,255])
np.save('model/renk.npy',[x.mean(0),x.std(0)])
