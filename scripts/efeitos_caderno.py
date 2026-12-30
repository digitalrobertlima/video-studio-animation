"""Efeitos do episódio "O caderno do Seu Zé". Uso: python scripts/efeitos_caderno.py tempos.json efeitos.wav"""
import sys,json,wave
import efeitos as E, numpy as np
from efeitos import T,baque,metal,vento,eixo,ruido
t=json.load(open(sys.argv[1]));som=np.zeros((int(t['total']*T)+1,2))
def por(x,q,v,l=0.0):
    i=int(q*T);x=x[:max(0,len(som)-i)];som[i:i+len(x),0]+=x*v*(1-max(0,l));som[i:i+len(x),1]+=x*v*(1+min(0,l))
f=lambda k:1/24*k
q0=t['venda']+f(8)
for k in range(5): por(vento(0.2,1500,7000,lambda u:np.sin(np.pi*u)),q0+f(11*k),0.12,0.1)
por(baque(0.2,300,140),q0+f(58),0.2)
r=t['folha']+0.85
por(vento(0.5,900,8000,lambda u:(0.5+0.5*np.sin(u*130))*np.sin(np.pi*u)**.5),r,0.3)
por(vento(1.3,300,3000,lambda u:np.sin(np.pi*u)**2),r+0.4,0.14)
por(metal(0.5,(523,784),6),t['prova']+f(4),0.16);por(metal(0.6,(659,988),6),t['prova']+0.35,0.14)
s=t['rua']+1.7
for k in range(5):
    for l in (-0.6,0.6): por(vento(0.8,400,3500,lambda u:np.sin(np.pi*u)**2),s+f(2*k),0.06,l)
c=t['copia']+0.55
for k in range(5): por(metal(0.6,(523*2**([0,4,7,12,16][k]/12),1046*2**([0,4,7,12,16][k]/12)),5),max(s+f(2*k+22),c+f(2*k)),0.09,(-1)**k*0.4)
m=t['mentira']+0.55
for k in range(3): por(vento(0.18,800,4500,lambda u:np.sin(np.pi*u)),m+f(5*k),0.16)
por(metal(0.7,(196,233),4),m+f(20),0.2)
for k in range(9): por(metal(0.7,(784*2**([0,2,4,7,9,12,14,16,19][k]/12),),5),t['outros']+f(2*k),0.08,(k-4)/6)
por(vento(1.8,200,3500,lambda u:u**2),t['nome']-0.2,0.12)
for k,n in enumerate((523,659,784,1046)): por(metal(1.6,(n,n*2),2.6),t['nome']+0.45+0.09*k,0.11)
por(baque(1.4,90,38),t['nome']+0.6,0.4)
w=wave.open(sys.argv[2],'wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(T);w.writeframes((np.clip(som*.8,-1,1)*32767).astype('<i2').tobytes())
