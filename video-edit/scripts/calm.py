# Camera motion per second of a clip, and its calmest windows. Needs opencv-python, numpy, ffmpeg.
# usage: calm.py CLIP.mp4 [window_seconds=5]
import cv2,numpy as np,sys,subprocess
f=c=sys.argv[1]; W=int(sys.argv[2]) if len(sys.argv)>2 else 5
r=subprocess.run(['ffmpeg','-nostdin','-v','error','-hwaccel','auto','-i',f,'-vf','fps=10,scale=320:240,format=gray','-f','rawvideo','-'],capture_output=True).stdout
A=np.frombuffer(r,np.uint8).reshape(-1,240,320); out=[]
for a,b in zip(A,A[1:]):
    p=cv2.goodFeaturesToTrack(a,150,.01,8); m=None
    if p is not None:
        q,s,_=cv2.calcOpticalFlowPyrLK(a,b,p,None); k=s.ravel()==1
        if k.sum()>8: m=cv2.estimateAffinePartial2D(p[k],q[k])[0]
    out.append([np.nan]*3 if m is None else [m[0,2]+m[0,0]*160+m[0,1]*120-160, m[1,2]+m[1,0]*160+m[1,1]*120-120, np.degrees(np.arctan2(m[1,0],m[0,0]))])
o=np.array(out)*10; n=len(o)//10
print(c,'sec: pan px/s of 320, tilt, roll deg/s, brightness'); 
print(' '.join(f"{i}:{np.nanmean(o[i*10:i*10+10,0]):.0f}/{np.nanmean(o[i*10:i*10+10,1]):.0f}/{np.nanmean(o[i*10:i*10+10,2]):.0f}/{A[i*10].mean():.0f}" for i in range(n)))
w=[(max(np.nanmax(abs(np.convolve(o[i*10:i*10+W*10,k],np.ones(5)/5,'valid'))) for k in(0,1)),i) for i in range(n-W+1) if not np.isnan(o[i*10:i*10+W*10]).any()]
print('calmest windows (start, peak px/s):',[(i,round(v)) for v,i in sorted(w)[:14]])
