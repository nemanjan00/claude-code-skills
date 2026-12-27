#!/usr/bin/env python3
"""Remove goggle OSD text that stays in one place, and write the cropped clip.

usage: osd.py SRC START DUR X Y W H OUT [THRESHOLD=9]

X Y W H is the picture area without the black border. The mask comes from the whole
clip, so blinking messages are found too. Needs opencv-python and numpy."""
import cv2,numpy as np,subprocess,sys
src,s,d,x,y,w,h,out=sys.argv[1:9]; TH=float(sys.argv[9]) if len(sys.argv)>9 else 9; s,d=float(s),float(d); x,y,w,h=map(int,(x,y,w,h))
p=subprocess.run(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=avg_frame_rate','-of','csv=p=0',src],capture_output=True,text=True).stdout.strip().strip(',')
rd=lambda a,b,vf:np.frombuffer(subprocess.run(['ffmpeg','-nostdin','-v','error','-ss',str(a),'-t',str(b),'-i',src,'-vf',vf,'-f','rawvideo','-'],capture_output=True).stdout,np.uint8)
g=rd(0,9999,f'fps=2,crop={w}:{h}:{x}:{y},format=gray').reshape(-1,h,w)
lo=np.percentile(g,4,axis=0); med=cv2.medianBlur(lo.astype(np.uint8),31).astype(float)
K=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(13,13)); th=np.zeros((h,w))
for q in g: th+=np.minimum(cv2.morphologyEx(q,cv2.MORPH_TOPHAT,K),90)
th/=len(g); base=cv2.blur(th,(61,61)); m=(((lo-med)>28)|((th-base)>TH)).astype(np.uint8); nn,lb,stt,_=cv2.connectedComponentsWithStats(m); m=np.isin(lb,[i for i in range(1,nn) if 4<=stt[i,4]<1500]).astype(np.uint8); m=cv2.dilate(m,np.ones((5,5),np.uint8)); print('mask %.2f%%'%(100*m.mean()),len(g))
cv2.imwrite(out+'.mask.png',m*255)
a=subprocess.Popen(['ffmpeg','-nostdin','-v','error','-ss',str(s),'-t',str(d),'-i',src,'-vf',f'crop={w}:{h}:{x}:{y},format=bgr24','-f','rawvideo','-'],stdout=subprocess.PIPE)
b=subprocess.Popen(['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{w}x{h}','-r',p,'-i','-','-c:v','libx264','-preset','veryfast','-crf','12','-pix_fmt','yuv444p',out],stdin=subprocess.PIPE)
ys,xs=np.where(m); bx=[(max(0,c[0]-12),max(0,c[1]-12),min(w,c[0]+c[2]+12),min(h,c[1]+c[3]+12)) for c in [cv2.boundingRect(k) for k in cv2.findContours(cv2.dilate(m,np.ones((25,45),np.uint8)),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]]]
n=0
while True:
    r=a.stdout.read(w*h*3)
    if len(r)<w*h*3: break
    f=np.frombuffer(r,np.uint8).reshape(h,w,3).copy()
    for x0,y0,x1,y1 in bx: f[y0:y1,x0:x1]=cv2.inpaint(f[y0:y1,x0:x1],m[y0:y1,x0:x1],5,cv2.INPAINT_TELEA)
    b.stdin.write(f.tobytes()); n+=1
b.stdin.close(); b.wait(); print(n,'frames')
