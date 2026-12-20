import cv2 as cv, numpy as np, time, sys, os, json
from pathlib import Path
mu,s=np.load('model/renk.npy')
lo,hi=mu-2.4*s,mu+2.4*s

def detect(frame):
    hsv=cv.cvtColor(cv.resize(frame,(320,240)),cv.COLOR_BGR2HSV)
    mask=cv.inRange(hsv,lo,hi)
    contours,_=cv.findContours(mask,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)
    for c in sorted(contours,key=cv.contourArea,reverse=True):
        area=cv.contourArea(c)
        if area<120: break
        (x,y),r=cv.minEnclosingCircle(c)
        if area>0.68*np.pi*r*r:
            return round(x),round(y)

def mjpeg(url):
    from urllib.request import urlopen
    with urlopen(url,timeout=4) as stream:
        buf=bytearray()
        while True:
            chunk=stream.read1(8192)
            if not chunk:
                return
            buf.extend(chunk)
            while True:
                start=buf.find(b'\xff\xd8')
                end=buf.find(b'\xff\xd9',max(start,0))
                if start<0 or end<0:
                    if len(buf)>2000000:
                        raise ValueError("MJPEG akışı geçersiz")
                    break
                frame=cv.imdecode(np.frombuffer(buf[start:end+2],np.uint8),cv.IMREAD_COLOR)
                del buf[:end+2]
                if frame is not None:
                    yield frame

def preview(frame,p):
    view=cv.resize(frame,(320,240))
    cv.drawMarker(view,(160,120),(255,255,255),cv.MARKER_CROSS,18,2)
    label="Hedef yok"
    if p:
        cv.circle(view,p,12,(0,255,0),2)
        cv.line(view,(160,120),p,(0,255,0),1)
        label=f"dx={p[0]-160:+d} dy={p[1]-120:+d}"
    cv.rectangle(view,(0,0),(180,24),(0,0,0),-1)
    cv.putText(view,label,(5,17),cv.FONT_HERSHEY_SIMPLEX,0.5,(255,255,255),1,cv.LINE_AA)
    ok,jpg=cv.imencode('.jpg',view,[cv.IMWRITE_JPEG_QUALITY,80])
    if ok:
        sys.stdout.buffer.write(jpg.tobytes())
        sys.stdout.buffer.flush()

def live(index):
    show='--preview' in sys.argv
    remote=isinstance(index,str)
    if remote:
        frames=mjpeg(index)
        index=-1
    if index>=0:
        cam=cv.VideoCapture(index,cv.CAP_V4L2)
        cam.set(cv.CAP_PROP_BUFFERSIZE,1)
    last=start=time.perf_counter()
    n=0
    while True:
        if remote:
            f=next(frames,None)
            ok=f is not None
        elif index<0:
            data=sys.stdin.buffer.read(320*240*3)
            if len(data)!=320*240*3: return
            f=np.frombuffer(data,np.uint8).reshape(240,320,3)
            ok=True
        else:
            ok,f=cam.read()
        if not ok: sys.exit('Kamera okunamadı')
        p=detect(f)
        n+=1
        now=time.perf_counter()
        if show: preview(f,p)
        if now-last<0.15: continue
        last=now
        msg='HEDEF YOK'
        if p:
            dx,dy=p[0]-160,p[1]-120
            msg=f'dx={dx:+4} dy={dy:+4} '+('SOL' if dx<-16 else 'SAĞ' if dx>16 else 'ORTA')+' '+('YUKARI' if dy<-12 else 'AŞAĞI' if dy>12 else 'ORTA')
        print(f'{n/(now-start):.1f} FPS {msg}',file=sys.stderr,flush=True)

def evaluate():
    root=Path(os.environ['TEST_SETI'])
    labels=json.loads((root/'merkez.json').read_text())
    times=[]
    hits=0
    for name,target in labels.items():
        frame=cv.imread(str(root/name))
        t=time.perf_counter()
        p=detect(frame)
        times.append((time.perf_counter()-t)*1000)
        hits+=int(p is None if target is None else p is not None and np.linalg.norm(np.subtract(p,target))<=16)
    result=dict(metrik_adi='Merkez@16px',metrik_degeri=hits/len(labels),fps=1000/np.mean(times),gecikme_ort_ms=np.mean(times),gecikme_p95_ms=np.percentile(times,95),ornek_sayisi=len(labels))
    (Path(os.environ['CIKTI_DIZINI'])/'sonuc.json').write_text(json.dumps(result))
    print(result)

if __name__=='__main__':
    if sys.argv[1:]==['test']: evaluate()
    elif len(sys.argv)>1 and sys.argv[1].startswith("http://"): live(sys.argv[1])
    else: live(int(sys.argv[1]) if len(sys.argv)>1 else 0)
