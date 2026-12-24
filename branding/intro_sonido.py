# Genera el sonido de la animación de arranque (app/src/main/res/raw/intro.ogg).
# Los golpes van en 0,45 s y 0,80 s, igual que en IntroTimings (IntroScreen.kt).
# Uso: python3 intro_sonido.py && ffmpeg -i jn.wav -c:a libvorbis -q:a 5 ../app/src/main/res/raw/intro.ogg
import numpy as np, wave
R=48000;N=int(R*3.6);rng=np.random.default_rng(7)
L=np.zeros((N,2))
def add(sig,at,pan=0,g=1):
    i=int(at*R);n=min(len(sig),N-i);a=(pan+1)*np.pi/4
    L[i:i+n,0]+=sig[:n]*g*np.cos(a)*1.414;L[i:i+n,1]+=sig[:n]*g*np.sin(a)*1.414
def T(d):return np.arange(int(d*R))/R
def lp(x,fc,o=2):
    F=np.fft.rfft(x);f=np.fft.rfftfreq(len(x),1/R);return np.fft.irfft(F/(1+(f/fc)**(2*o))**.5,len(x))
def hit(f0,f1,d,noise):
    t=T(d*5);f=f1+(f0-f1)*np.exp(-t/.03);p=2*np.pi*np.cumsum(f)/R
    b=(np.sin(p)+.45*np.sin(2*p)+.18*np.sin(3*p))*np.exp(-t/d)*np.minimum(1,t/.002)
    n=lp(rng.normal(size=len(t)),900)*np.exp(-t/.018)*noise
    return np.tanh(1.5*(b+n))
def bell(f,d,g=1):
    t=T(d*5);x=sum(a*np.sin(2*np.pi*f*m*t)*np.exp(-t/(d*k)) for m,a,k in((1,1,1),(2,.35,.6),(3.01,.16,.35),(5.4,.06,.15)))
    return x*np.minimum(1,t/.003)*g
def pad(f,d):
    t=T(d);e=np.minimum(1,t/.02)*np.exp(-t/.75)
    return sum(np.sin(2*np.pi*f*h*(1+dt)*t+ph)/h**1.6*np.exp(-t*(h-1)*1.5) for h in(1,2,3,4) for dt,ph in((0,0),(.002,1),(-.002,2)))*e/3
add(hit(190,98,.10,1.2),.45,0,.55)            # TU
add(hit(170,73.4,.26,1.5),.80,0,.95)          # DUM
for f,p,g in((146.8,0,.26),(220,-.4,.2),(293.7,.4,.17),(370,-.2,.12),(440,.2,.09)): add(pad(f,2.7),.80,p,g)
for i,(f,p) in enumerate(((880,-.3),(1174.7,.3))): add(bell(f,.35),1.40+i*.09,p,.11)
# reverb
t=T(1.5);ir=np.stack([lp(rng.normal(size=len(t)),3500)*np.exp(-t/.35) for _ in 'ab'],1);ir/=np.sqrt((ir**2).sum(0))
M=2**18;wet=np.fft.irfft(np.fft.rfft(L,M,axis=0)*np.fft.rfft(ir,M,axis=0),M,axis=0)[:N]
x=L+.28*wet;x*=np.minimum(1,(N-np.arange(N))/(.5*R))[:,None]
x=np.tanh(x/abs(x).max()*1.3);x*=.7/abs(x).max()
print('rms',np.sqrt((x**2).mean()),'peak@',abs(x).max(1).argmax()/R)
w=wave.open('jn.wav','wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(R);w.writeframes((x*32767).astype('<i2').tobytes())
