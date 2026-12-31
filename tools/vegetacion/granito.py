"""Textura de granito con liquenes que se repite sin costura (6 m). Uso: granito.py <carpeta con rock_08, rock_3 y lichen_rock de Poly Haven (CC0)>"""
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter as gf, zoom
n=2048; import sys,os
P=sys.argv[1]+'/'; R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../')
im=lambda f,rep: np.tile(np.asarray(Image.open(P+f).convert('RGB').resize((n//rep,)*2,Image.LANCZOS),np.float32)/255,(rep,rep,1))
ht=lambda f,rep: (lambda a:np.tile(np.asarray(Image.fromarray(a.astype(np.float32)).resize((n//rep,)*2,Image.LANCZOS)),(rep,rep)))(np.asarray(Image.open(P+f),np.float32))
_im,_ht=im,ht
fit=lambda a:a if a.shape[0]==n else np.concatenate([a,a[:n-a.shape[0]]])[:, np.arange(n)%a.shape[1]]
im=lambda f,rep:fit(_im(f,rep)); ht=lambda f,rep:fit(_ht(f,rep))
r=np.random.default_rng(4)
def ruido(esc,oct=5):   # periódico; esc = manchas por lado
    f=np.fft.fft2(r.standard_normal((n,n))); k=np.hypot(*np.meshgrid(np.fft.fftfreq(n)*n,np.fft.fftfreq(n)*n)); a=np.where(k<esc,0.6*(k/esc),1/(np.maximum(k,1)/esc)**1.6); a[0,0]=0
    v=np.fft.ifft2(f*a).real; v=(v-v.mean())/v.std(); return v
ss=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))[...,None]
a,b,l=im('rock_08_d.jpg',2),im('rock_3_d.jpg',4),im('lichen_rock_d.jpg',2)
gra=(.5*a.mean(2)/a.mean()+.5*b.mean(2)/b.mean()); gra=gra/gf(gra,120,mode='wrap')
col=np.array([.47,.45,.41])+(np.array([.49,.445,.385])-np.array([.47,.45,.41]))*ss(-.5,.8,ruido(3))
col=col*(.35+.65*gra[...,None])
col=col*(1-.42*ss(.6,1.6,ruido(4))*1)
man=ss(.1,.9,ruido(5))*ss(-.2,.7,ruido(26)); col=col+(np.array([.66,.655,.59])*(.6+.4*gra[...,None])-col)*man*.62
man=ss(.9,1.25,ruido(60))*ss(0,.9,ruido(6)); col=col+(np.array([.70,.70,.62])-col)*man*.8
man=ss(1.4,1.8,ruido(18))*ss(-.3,.8,ruido(110)); col=col+(np.array([.55,.47,.24])-col)*man*.45
man=ss(1.2,1.7,ruido(40))*ss(-.1,.8,ruido(5)); col=col*(1-.45*man)
for f,rep,k in (('rock_08_h.png',2,.17),('rock_3_h.png',4,.10)):
    h=ht(f,rep); d=h-gf(h,14,mode='wrap'); col=col*(1+k*np.clip(d/d.std(),-2.6,2.))[...,None]
u=ruido(150); fis=np.exp(-(ruido(7)/.02)**2)*(ss(.2,1.,ruido(4))[...,0]); fis=gf(fis,1.1,mode='wrap'); col=col*(1-.55*fis[...,None])
g=col.mean(2,keepdims=True); col=1.24*(g+(col-g)*.62)*np.array([1.01,1.,.965]); col=col/(1+.16*col**2)
col=col.clip(0,1); print(col.mean((0,1)))
i=Image.fromarray((col*255).astype(np.uint8)); i.save(''+R+'src/edit3d/fotos/granito.webp',quality=72,method=6)
