import cv2,json
from pathlib import Path
from playwright.sync_api import sync_playwright
out=Path('../../outputs/YF29_GF_19').resolve()
movie=out/'Demo/YF29_Flight_19.mp4'
cap=cv2.VideoCapture(str(movie));assert cap.isOpened()
fps=cap.get(cv2.CAP_PROP_FPS);frames=0;diff=[]
while True:
 ok,x=cap.read()
 if not ok:break
 frames+=1
 assert x.shape==(720,1280,3)
 if frames%10==1 or frames in (96,132,168,204,240,255,300):
  d=cv2.imread(f'frames/{frames:04d}.png')
  diff.append(float(cv2.absdiff(x[92:],d[92:]).mean()))
assert frames==300 and fps==24 and max(diff)<5
print(frames,fps,max(diff),flush=True)
cap.release()
(out/'Checks/movie.json').write_text(json.dumps(dict(frames=frames,fps=fps,seconds=frames/fps,width=1280,height=720,compared_frames=len(diff),max_frame_mean_pixel_difference_below_titles=max(diff)),indent=2))
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',headless=True)
 pg=b.new_page(viewport={'width':1280,'height':720});pg.goto(movie.as_uri())
 pg.evaluate("async()=>{let v=document.querySelector('video');v.pause();v.removeAttribute('controls');v.currentTime=10.08;await new Promise(r=>v.onseeked=r)}")
 pg.wait_for_timeout(300);pg.screenshot(path='screen.png')
 b.close()
