import math, numpy as np
from scipy.optimize import least_squares
PTS=[((245.70,362.36,38.8),(1035,302)),((249.39,363.27,38.8),(868,292)),((246.61,358.67,38.8),(1122,322)),
     ((245.70,362.36,36.5),(1035,418)),((249.39,363.27,36.5),(868,410)),((258.19,365.0,31.0),(510,596))]
CX,CY=613.,558.
def proj(p,X):
    x,y,z,yaw,pitch,f=X
    fwd=np.array([math.cos(pitch)*math.cos(yaw),math.cos(pitch)*math.sin(yaw),math.sin(pitch)])
    right=np.array([math.sin(yaw),-math.cos(yaw),0.]); up=np.cross(right,fwd)
    d=np.array(p)-np.array([x,y,z]); dep=d@fwd
    return np.array([CX+f*(d@right)/dep, CY-f*(d@up)/dep]) if dep>.1 else np.array([1e4,1e4])
def res(X): return np.concatenate([proj(P,X)-np.array(px) for P,px in PTS])
cam=[208.7,408.0,41.5]; tgt=[246.1,376.2,31.8]
yaw=math.atan2(tgt[1]-cam[1],tgt[0]-cam[0]); pit=math.atan2(tgt[2]-cam[2],math.hypot(tgt[0]-cam[0],tgt[1]-cam[1]))
f0=(1116/2)/math.tan(math.radians(28.2/2))
X0=np.array(cam+[yaw,pit,f0])
print('start resid px',np.round(res(X0).reshape(-1,2),0).tolist())
r=least_squares(res,X0,x_scale=[10,10,5,.1,.1,500])
X=r.x; print('fit',np.round(X,3),'rms',np.sqrt((r.fun**2).mean()))
print(np.round(r.fun.reshape(-1,2),0).tolist())
x,y,z,yaw,pit,f=X
fwd=np.array([math.cos(pit)*math.cos(yaw),math.cos(pit)*math.sin(yaw),math.sin(pit)])
t=np.array([x,y,z])+fwd*40
print('cam',round(x,1),round(y,1),round(z,1),'tgt',np.round(t,1),'fov',round(2*math.degrees(math.atan(558/f)),2))
