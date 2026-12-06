import json,math,os
L=math.log
def m(a):s=sorted(a);n=len(s);return(s[(n-1)//2]+s[n//2])/2 if n else 0
def r(g):
 e=[x for x in g if x["visits"]<25000]
 t=[m(v[h:])/m(v[:h])for x in g if x["visits"]>=25000 for v in[x["daily_visits"]]for h in[len(v)//2]if m(v[:h])>0]
 f=m(t)if len(t)>=5 else 1
 if f<.9:return[]
 n=2 if f<.99 else 6 if f<1.1 else 10
 w=.5 if f<.99 else .9
 M=m([x["favorites"]/x["visits"]for x in e if x["visits"]>0]);Q=m([x["avg_session_min"]for x in e])
 o=[]
 for x in e:
  D=x["daily_visits"];q=m(D);k=m([v for v in D if v<=3*q]);D=[k if v>8*q else v for v in D]if q>0 else D
  A=x["days_since_release"];V=x["visits"];S=x["avg_session_min"]
  p=D[14-A:]if A<14 else D
  h=[L(b/a)for a,b in zip(p,p[1:])if a>0 and b>0]
  u=(sum(h)-min(h)-max(h))/(len(h)-2)if len(h)>=3 else sum(h)/len(h)if h else 0
  a1=m(p[-3:]);b1=m(p[:3]);s=L(a1/b1)if a1>0 and b1>0 else 0
  l=L(sum(D[-7:])/7+1);v=L((x["favorites"]/V or 1e-9)/M)if V>0 and M>0 else 0
  if A>=6:k=L(D[-1]/max(D))if D[-1]>0 else 0;c=1.4*l+w*v+1.5*s+3*u+k
  else:t=L(S/Q)if A<=2 and S>0 and Q>0 else L(S+1)if A>2 else 0;y=0 if A<=2 else .3+.7*(A-3)/2;c=L(D[-1]+1)+v+t+y*s+.4
  o.append((c,x["id"]))
 return[i for _,i in sorted(o,reverse=1)[:n]]
E=os.environ.get;P=os.path.join;a=E("MAKEFUN_INPUT_DIR","/input");b=E("MAKEFUN_OUTPUT_DIR","/output")
os.makedirs(b,exist_ok=1)
for N in os.listdir(a):
 if N.endswith(".in"):
  G=json.load(open(P(a,N)))
  open(P(b,N[:-3]+".out"),"w").write(json.dumps(r(G["games"])))
