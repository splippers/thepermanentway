import math, numpy as np
from scipy.optimize import least_squares
aN=np.array([258.18866,365.0]); nh=np.array([-0.971398,-0.237456]); dh=np.array([-0.237456,0.971398])
D0=26.0; spring=27.9; R=3.1; LEDGE=D0+7.5
def P(u,z,l=0.0): xy=aN+nh*u+dh*l; return (xy[0],xy[1],z)
PTS=[(P(-3.1,D0),(308,449),1),(P(3.1,D0),(437,453),1),(P(0,spring+R),(372,366),1),
     (P(-3.1,spring),(308,392),.7),(P(3.1,spring),(437,396),.7),
     (P(-7.17,LEDGE+2.85),(218,278),.4),(P(6.29,LEDGE+2.85),(500,282),.4),
     (P(-7.17,LEDGE-.6),(218,334),.4),(P(6.29,LEDGE-.6),(500,336),.4)]
CX,CY=512.,341.
def proj(p,X):
    x,y,z,yaw,pit,f=X
    fwd=np.array([math.cos(pit)*math.cos(yaw),math.cos(pit)*math.sin(yaw),math.sin(pit)])
    right=np.array([math.sin(yaw),-math.cos(yaw),0.]); up=np.cross(right,fwd)
    d=np.array(p)-np.array([x,y,z]); dep=d@fwd
    return np.array([CX+f*(d@right)/dep, CY-f*(d@up)/dep]) if dep>.1 else np.array([1e4,1e4])
def res(X): return np.concatenate([(proj(p,X)-np.array(px))*w for p,px,w in PTS])
best=None
for s in (30,50,80):
    cam=aN+dh*s+nh*-2; yaw=math.atan2(-dh[1],-dh[0]); X0=np.array([cam[0],cam[1],28.7,yaw,-.02,900.])
    r=least_squares(res,X0,x_scale=[10,10,2,.05,.05,300])
    print(s,np.round(r.x,3),'rms',round(float(np.sqrt((r.fun**2).mean())),1))
    if best is None or r.cost<best.cost: best=r
X=best.x; x,y,z,yaw,pit,f=X
print(np.round(best.fun.reshape(-1,2),0).tolist())
fwd=np.array([math.cos(pit)*math.cos(yaw),math.cos(pit)*math.sin(yaw),math.sin(pit)]); t=np.array([x,y,z])+fwd*40
print('cam %.1f,%.1f,%.1f tgt %.1f,%.1f,%.1f fovV %.2f'%(x,y,z,*t,2*math.degrees(math.atan(CY/f))))
