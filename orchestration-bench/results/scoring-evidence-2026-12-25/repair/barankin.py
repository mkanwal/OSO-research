"""The least spread any method can have on a curve if its bias is within the mark there and on curves near it (random curves of
two-part or present shapes whose data look alike). Non-random numbers of runs only."""
import study as S, twopart as T, numpy as np
from orchbench import score
lx = np.log(np.array(S.R)/3)/np.log(S.P.RUNG); rng = np.random.default_rng(5)
_, g, top, shape, p, _, _ = T._curves(S.R); at = T._crossings(S.R, .5)[0]
def floor(r, x0, n, lim, m=60):
    r = np.clip(r, 1e-3, 1-1e-3); s = r*(1-r)
    chi = np.exp(np.minimum((np.log1p((p-r[:,None])**2/s[:,None])*n).sum(0), 50)) - 1
    d = np.clip(at, -3, top+3) - x0
    pool = np.flatnonzero((chi < 4) & (abs(d) > 2*lim) & (at >= 0) & (at <= top))
    if not len(pool): return 0, 0
    score_ = (abs(d[pool])-2*lim)/np.sqrt(chi[pool]); pick = np.r_[pool[np.argsort(-score_)[:5]], rng.choice(pool, min(m, len(pool)))]
    D = p[:, pick].T.astype(float) - r; d0 = d[pick]
    G = np.exp((np.log1p(np.einsum("ar,br,r->abr", D, D, 1/s))*n).sum(-1)) - 1; G += 1e-3*np.diag(np.diag(G))   # loosens the bound a little
    Gi = np.linalg.inv(G); A = np.c_[np.eye(len(pick)), -np.ones(len(pick))]; H = A.T@Gi@A; L = np.linalg.eigvalsh(H)[-1]
    b = y = np.zeros(len(pick)+1); t = 1.
    for _ in range(4000):
        nb = np.clip(y-(A.T@Gi@(d0+A@y))/L, -lim, lim); t2 = (1+(1+4*t*t)**.5)/2; y = nb+(t-1)/t2*(nb-b); b, t = nb, t2
    # certify from below: dual value for v = Gi (d0 + A b): max_v 2 v.d0 - v'Gv - 2 lim (|v|_1 + |sum v|)
    v = Gi@(d0+A@b); a = v@d0 - lim*(abs(v).sum()+abs(v.sum())); return max(a, 0)/np.sqrt(v@G@v), len(pool)
if __name__ == "__main__":
    for k, c in S.CURVES.items():
        if c["at"][.5][1] != "on": continue
        x0 = np.log(c["at"][.5][0]/3)/g
        print(f"{k[0][:14]:14} {k[1][:14]:14}", *(f"| {n} runs, bias {lim}: sd >= {floor(c['rates'], x0, n, lim)[0]:.2f}" for n, lim in ((5,.2),(10,.15),(100,.15))))
