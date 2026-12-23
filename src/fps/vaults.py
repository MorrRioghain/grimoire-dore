"""Ribbed vaults, lanterns, standards and the rose window in world coordinates."""
import math
import numpy as np

ACCENTS = ((.36,.86,1.), (.35,.94,.8), (1.,.63,.24), (1.,.21,.065),
           (.18,.73,1.), (1.,.36,.045), (.46,1.,.53), (.83,.48,1.))


def columns(stage):
    for z, half in zip((5, 13, 20), ((4,6,4), (6,4,5), (5,3,6), (4,7,5))[stage%4]):
        yield z, half


def cloisters(rows, stage):
    grid = [list(row) for row in rows]
    for z, half in columns(stage):
        for x in (13-half,14+half):
            grid[z][x] = "2"
    # Cut sheltered chapels into opposite flanks, with entrances facing the nave.
    if stage < 4:
        for j, y in enumerate(((8,17),(6,19),(10,15),(7,18))[stage]):
            for dx in range(1,7):
                x = dx if j==stage%2 else 27-dx
                for dy in range(-2,3):
                    grid[y+dy][x] = ("1" if abs(dy)==2 or (dx==6 and dy!=0) else "0")
                if dx < 6:
                    grid[y-3][x] = grid[y+3][x] = "0"
    if stage == 5:
        for y in (6,11,16,21):
            grid[y][13:15] = "00"
    return ["".join(row) for row in grid]


def vault_mesh(stage):
    groups = {n:[] for n in range(4)}

    def face(k,a,b,c,d):
        for v in (a,b,c,a,c,d):
            groups[k].append(v)

    def shaft(k,x,z,y,h,r,s=None,n=10):
        s = r if s is None else s
        for i in range(n):
            a,b = math.tau*i/n, math.tau*(i+1)/n
            def pt(t,dy,radius):
                return (x+math.cos(t)*radius,y+dy,z+math.sin(t)*radius)
            face(k,pt(a,0,r),pt(b,0,r),pt(b,h,s),pt(a,h,s))

    def arc(k,x,y,z,rx,ry,width,start,end):
        def pt(t,w):
            return (x+(rx+w)*math.cos(t),y+(ry+w)*math.sin(t),z)
        for a,b in zip(np.linspace(start,end,33),np.linspace(start,end,33)[1:]):
            face(k,pt(a,0),pt(b,0),pt(b,width),pt(a,width))

    for row,(gz,half) in enumerate(columns(stage)):
        z = gz+.5
        span = half+.5
        for side in (-1,1):
            x = 14+side*span
            shaft(0,x,z,0,4.25,.72,.56)
            for y in (.1,.38,3.65,3.91,4.2):
                shaft(1,x,z,y,.1,.79,.74)
            for i in range(12):
                a = math.tau*i/12
                shaft(1,x+.63*math.cos(a),z+.63*math.sin(a),.42,3.25,.037,n=4)
            # Pleated silk with a split, gold-edged hem.
            for i in range(16):
                def vertex(j, top, shift=0):
                    f = j/16
                    return (x+side*(.52+f*1.63), (6.9 if top else 2.75+abs(f-.5)*1.65)+shift,
                            z+.23*math.sin(j*1.18))
                face(2,vertex(i,0),vertex(i+1,0),vertex(i+1,1),vertex(i,1))
                face(1,vertex(i,0),vertex(i+1,0),vertex(i+1,0,.09),vertex(i,0,.09))
            for offset in (.62,1.28,1.95):
                lx = x-side*offset
                h = 2.6+abs(offset-1.28)*1.6+.17*row
                shaft(1,lx,z,h,9-h,.022,n=4)
                shaft(1,lx,z,h+.43,.22,.21,.035)
                shaft(3,lx,z,h,.44,.14,.16)
                shaft(1,lx,z,h-.25,.25,.01,.20)
        for dz in (-.22,.22):
            arc(0,14,4,z+dz,span,4.1,.43,0,math.pi)
            arc(1,14,4,z+dz,span-.04,4.06,.065,0,math.pi)
            arc(1,14,4,z+dz,span+.39,4.49,.045,0,math.pi)
    for r in (.52,2.36,2.54,2.83):
        arc(3,14,5.45,1.18,r,r,.052,0,math.tau)
    for i in range(12):
        a = math.tau*i/12
        x,y = 14+1.4*math.cos(a),5.45+1.4*math.sin(a)
        arc(3,x,y,1.21,.83,.83,.035,0,math.tau)
    for k,verts in groups.items():
        v = np.array(verts,dtype='f4').reshape(-1,3,3)
        normals = np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0])
        normals /= np.maximum(1e-6,np.linalg.norm(normals,axis=1,keepdims=True))
        yield k, np.column_stack([v.reshape(-1,3), normals.repeat(3,axis=0),
                                  np.zeros((len(verts),2),dtype='f4')])
