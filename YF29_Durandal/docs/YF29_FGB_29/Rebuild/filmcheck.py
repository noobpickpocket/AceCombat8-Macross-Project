from pathlib import Path
import cv2,json,numpy as np
out=Path('../../outputs/YF29_FGB_29')
meta=json.loads((out/'Checks/sequence.json').read_text())
cap=cv2.VideoCapture(str(out/'Demo/YF29_29.mp4'))
assert cap.isOpened()
n=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
fps=cap.get(cv2.CAP_PROP_FPS)
assert n==meta['frames'] and abs(fps-24)<.001
cuts=meta['cuts']
values=[];delta=[];prev=None;frames=[]
for f in range(1,n+1):
 ok,img=cap.read()
 assert ok and img.shape[:2]==(976,1440),(f,img.shape)
 im=cv2.cvtColor(img[:900],cv2.COLOR_BGR2GRAY)
 # Temporal difference and local contrast only flag suspect frames. Highlights can change independently of focus.
 sample=im[::3,::3]
 if prev is not None:delta.append(float(np.mean(cv2.absdiff(sample,prev))))
 prev=sample.copy()
 contrast=float(im.std());grad=float(cv2.Laplacian(im,cv2.CV_32F).var())
 assert contrast>8 and grad>1,(f,contrast,grad)
 values.append((contrast,grad))
cap.release()
def stats(x):return dict(minimum=float(np.min(x)),maximum=float(np.max(x)))
chk=dict(frames_decoded=n,fps=fps,seconds=n/fps,resolution=[1440,976],blank_frames=0,contrast=stats(np.array(values)[:,0]),high_frequency=stats(np.array(values)[:,1]),review_frames=[])
for start,end,label in cuts:
 series=np.array(values)[start-1:end-1,1]
 i=start+int(series.argmin())
 if end-start>3:
  frames.append([i,label,int(np.argmax(delta[start-1:end-2]))+start+1])
chk['review_frames']=frames
(out/'Checks/film.json').write_text(json.dumps(chk,indent=2))
print(n,fps,frames)
