"""CMP-8, CMP-11, BND-9. Two URDFs: names, poses at 100 random states, inertias, shapes, limits. compare_urdf.py VENDOR RODL

`world` is the extra root link of the vendor description.
"""
import sys,random,os,xml.etree.ElementTree as ET,numpy as np
v=lambda e,k,d: np.array([float(x) for x in (e.get(k) if e is not None and e.get(k) else d).split()])
def R(r,p,y):
    c,s=np.cos,np.sin
    return np.array([[c(y),-s(y),0],[s(y),c(y),0],[0,0,1]])@np.array([[c(p),0,s(p)],[0,1,0],[-s(p),0,c(p)]])@np.array([[1,0,0],[0,c(r),-s(r)],[0,s(r),c(r)]])
def T(o):
    m=np.eye(4); m[:3,:3]=R(*v(o,"rpy","0 0 0")); m[:3,3]=v(o,"xyz","0 0 0"); return m
def rot(a,q):
    a=a/np.linalg.norm(a); K=np.array([[0,-a[2],a[1]],[a[2],0,-a[0]],[-a[1],a[0],0]]); m=np.eye(4); m[:3,:3]=np.eye(3)+np.sin(q)*K+(1-np.cos(q))*K@K; return m
def load(f):
    r=ET.parse(f).getroot(); return {l.get("name"):l for l in r.iter("link")},{j.get("name"):j for j in r.findall("joint")}
a,b=load(sys.argv[1]),load(sys.argv[2])
def fk(m,q,root):
    L,J=m; P={root:np.eye(4)}; todo=list(J.values())
    while todo:
        n=len(todo)
        for j in list(todo):
            p=j.find("parent").get("link")
            if p in P:
                t=P[p]@T(j.find("origin"))
                if j.get("type")!="fixed":
                    mi=j.find("mimic"); x=q[j.get("name")] if mi is None else q[mi.get("joint")]*float(mi.get("multiplier") or 1)+float(mi.get("offset") or 0)
                    t=t@rot(v(j.find("axis"),"xyz","1 0 0"),x)
                P[j.find("child").get("link")]=t; todo.remove(j)
        if len(todo)==n: break
    return P
only_vendor = set(a[0]) - set(b[0])
only_rodl = set(b[0]) - set(a[0])
print("links only vendor", only_vendor, "only rodl", only_rodl)
mv=lambda m:{n for n,j in m[1].items() if j.get("type")!="fixed"}
print("moving joints differ",mv(a)^mv(b)); w=0
for _ in range(100):
    q={n:random.uniform(-2,2) for n in mv(a)}; p1,p2=fk(a,q,"arm_base_link"),fk(b,q,"arm_base_link")
    w=max([w]+[abs(p1[l]-p2[l]).max() for l in set(p1)&set(p2)])
print("pose error",w,"links compared",len(set(p1)&set(p2)))
d=0
def shapes(l,k):
    out=[]
    for s in l.findall(k):
        g=list(s.find("geometry"))[0]; out.append((T(s.find("origin")),g.tag,os.path.basename(g.get("filename","")) or v(g,"size","0").tolist()))
    return out
for n in set(a[0])&set(b[0]):
    x,y=a[0][n],b[0][n]
    for k in("visual","collision"):
        s,t=shapes(x,k),shapes(y,k); assert len(s)==len(t),(n,k)
        for i,j in zip(s,t):
            if i[1:]!=j[1:] or abs(i[0]-j[0]).max()>1e-9: d+=1; print("shape",n,k,i,j)
    i,j=x.find("inertial"),y.find("inertial")
    if (i is None)!=(j is None): d+=1; print("inertial",n); continue
    if i is not None:
        f=lambda e:np.concatenate([[float(e.find("mass").get("value"))],T(e.find("origin"))[:3].ravel(),[float(e.find("inertia").get(k)) for k in"ixx ixy ixz iyy iyz izz".split()]])
        if abs(f(i)-f(j)).max()>1e-9: d+=1; print("inertial",n)
for n in mv(a)&mv(b):
    for t,ks in(("limit","lower upper effort velocity"),("dynamics","damping friction"),("mimic","multiplier offset")):
        x,y=a[1][n].find(t),b[1][n].find(t)
        g=lambda e:[float(e.get(k) or (1 if k=="multiplier" else 0)) for k in ks.split()] if e is not None else None
        if g(x)!=g(y): d+=1; print(t,n,g(x),g(y))
print("differences",d)

top=lambda m:{*m[0]}-{j.find("child").get("link") for j in m[1].values()}
pa=lambda m:{j.find("child").get("link"):j.find("parent").get("link") for j in m[1].values()}
print("roots",top(a),top(b)); x,y=pa(a),pa(b); print("parents that differ",{k:(x[k],y[k]) for k in set(x)&set(y) if x[k]!=y[k]})
sys.exit(bool(d or w > 1e-9 or only_vendor - {"world"} or only_rodl or mv(a) ^ mv(b)))
