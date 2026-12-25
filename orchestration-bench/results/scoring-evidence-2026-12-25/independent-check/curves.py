"""My own curves: P(finish | n steps), n real. Each is stretched in n so that it crosses 50% where wanted."""
import numpy as np
from math import comb
L=np.log
def negbin(p,B):      # every step costs Geometric(p) tries, budget B tries: P(NegBin total<=B)
    ns=np.arange(1,B+1); P=np.array([sum(comb(B,k)*p**k*(1-p)**(B-k) for k in range(n,B+1)) for n in ns])
    return lambda n: np.interp(L(n),L(np.r_[ns,B+1,10*B]),np.r_[P,1e-6,1e-9])
def tries(q,B):       # B/n tries per step (interpolated), all steps must pass
    return lambda n: (1-q**(B/np.maximum(n,1e-9)))**n
def stairs(q,B):      # the same with whole tries: jumps where a try is lost
    return lambda n: (1-q**np.floor(B/n+1e-9))**n
def cauchy(at,w): return lambda n: .5-np.arctan(L(n/at)/w)/np.pi
def anchors(ns,ps): return lambda n: np.interp(L(n),L(ns),ps)
def mix(w,f,g): return lambda n: w*f(n)+(1-w)*g(n)
def logi(at,k): return lambda n: 1/(1+(n/at)**k)
RAW={
 "lomax .5": (lambda n:(1+n/4)**-.5, 9), "lomax 1": (lambda n:1/(1+n/10), 14), "lomax 3": (lambda n:(1+n/40)**-3, 7),
 "power law tail": (lambda n:np.minimum(1,(n/3)**-.45), 15),
 "negbin p.5 B40": (negbin(.5,40), 19), "negbin p.8 B45": (negbin(.8,45), 31), "negbin p.3 B30": (negbin(.3,30), 8),
 "retries q.3": (tries(.3,40), 16), "retries q.05": (tries(.05,30), 24), "whole retries q.3": (stairs(.3,40), 16),
 "whole retries q.15": (stairs(.15,30), 11),
 "linear in steps": (lambda n:np.clip(1-n/36,0,1), 18), "linear in log": (lambda n:np.clip(1-L(n/2)/L(30),0,1), 10),
 "cauchy narrow": (cauchy(12,.15), 12.3), "cauchy wide": (cauchy(12,.6), 21),
 "ceiling .8 cauchy": (lambda n:.8*cauchy(14,.2)(n), 14), "ceiling .7 linear": (lambda n:.7*np.clip(1-(n/45)**2,0,1), 26),
 "ceiling .6 sharp": (lambda n:.6/(1+(n/18)**9), 11), "ceiling .56 sharp": (lambda n:.56/(1+(n/18)**9), 23),
 "one jump .95 to .3": (lambda n:.3+.65/(1+(n/14)**25), 14), "one jump .6 to .4": (lambda n:.4+.2/(1+(n/9)**25), 9),
 "one jump .9 to .45, then down": (lambda n:(.45+.45/(1+(n/6)**25))*np.exp(-(n/60)**2), 6),
 "gently down .75 to .25": (lambda n:.75-.5*np.clip(L(n/3)/L(40/3),-.5,1.5), 11),
 "nearly flat .58 to .42": (lambda n:.58-.16*np.clip(L(n/3)/L(40/3),-.5,3), 12),
 "two kinds, easy and hard": (mix(.5,logi(5,5),logi(28,7)), 13), "two kinds 70/30": (mix(.7,logi(9,3),lambda n:.99**n), 11),
 "three kinds": (mix(.34,logi(4,6),mix(.5,logi(12,8),logi(33,8))), 12),
 "communication n^2": (lambda n:np.exp(-(n/20)**2-.02*n), 15), "n log n": (lambda n:np.exp(-.02*n*np.log2(n+1)), 9),
 "best of 3 slips": (lambda n:1-(1-.94**n)**3, 25), "best of 3 with cliff": (lambda n:(1-(1-.9**n)**3)/(1+(n/17)**6), 12),
 "best of 8 correlated": (lambda n:.7*(1-(1-.93**n)**8)+.3*.8**n, 20),
 "start-up cost (rises, then falls)": (lambda n:(1-.4*np.exp(-n/4))/(1+(n/20)**4), 19),
 "start-up cost, strong": (lambda n:(1-.75*np.exp(-n/5))/(1+(n/24)**6), 24),
 "logit bump": (lambda n:1/(1+np.exp(2.5*L(n/14)+.8*np.sin(5*L(n)))), 13),
 "staircase A": (anchors([1,3,4,6,9,13,19,28,40,80],[.99,.97,.72,.70,.66,.61,.22,.2,.03,.01]), 14),
 "staircase B": (anchors([1,3,4,6,9,13,19,28,40,80],[.95,.9,.88,.55,.53,.38,.36,.33,.3,.2]), 9.6),
 "near the foot": (logi(4,2.5), 3.6), "near the top": (logi(33,4), 36), "very steep between rungs": (logi(15.7,40), 15.7),
 "very steep on a rung": (logi(13,40), 13.),
}
N=np.geomspace(.3,3000,400001)
def cross(f,q):
    v=f(N); return float(N[len(v)-1-np.argmax(v[::-1]>q)])       # last time above q
def at(name,where=None):
    f,w=RAW[name]; w=where or w; c=cross(f,.5)
    return lambda n:np.clip(f(np.asarray(n,float)*c/w),0,1)
