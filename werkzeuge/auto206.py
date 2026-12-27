"""Selbst modellierter Peugeot 206 (Dreitürer, silber) für die Szenen, Maße in Metern.
Front zeigt nach -y. auto(licht, schnee) liefert ein leeres Elternobjekt."""
import bpy, math
import numpy as np
from mathutils import Vector

# Ringe rund ums Auto, je Punkt (x, y, z), von der Front (Mitte) bis zum Heck (Mitte)
RINGE=[
 [(0,-1.80,.20),(.35,-1.78,.20),(.66,-1.62,.20),(.77,-1.25,.20),(.78,-.6,.20),(.78,.2,.20),(.78,1.0,.20),(.72,1.70,.24),(.35,1.84,.26),(0,1.86,.26)],
 [(0,-1.90,.33),(.36,-1.87,.33),(.71,-1.67,.33),(.81,-1.28,.34),(.815,-.6,.34),(.815,.2,.34),(.815,1.0,.35),(.76,1.76,.36),(.37,1.92,.36),(0,1.94,.36)],
 [(0,-1.91,.56),(.36,-1.88,.56),(.72,-1.66,.56),(.828,-1.25,.57),(.828,-.6,.58),(.828,.2,.58),(.828,1.0,.59),(.775,1.76,.60),(.37,1.91,.60),(0,1.93,.60)],
 [(0,-1.86,.67),(.35,-1.83,.67),(.70,-1.57,.71),(.80,-1.2,.79),(.815,-.6,.81),(.818,.2,.82),(.812,1.0,.84),(.75,1.72,.84),(.36,1.87,.84),(0,1.89,.84)],
 [(0,-1.74,.775),(.33,-1.70,.78),(.60,-1.45,.835),(.72,-1.12,.905),(.785,-.6,.935),(.795,.2,.945),(.785,1.0,.96),(.70,1.66,.98),(.35,1.80,.98),(0,1.82,.98)],
 [(0,-1.42,.905),(.33,-1.38,.90),(.60,-1.18,.90),(.715,-.94,.935),(.77,-.5,.952),(.78,.22,.96),(.77,1.0,.975),(.685,1.63,.995),(.34,1.775,.995),(0,1.795,.995)],
 [(0,-1.05,1.0),(.33,-1.02,.995),(.60,-.90,.98),(.705,-.70,.97),(.75,-.33,.972),(.76,.25,.98),(.75,1.0,.995),(.66,1.60,1.015),(.33,1.74,1.015),(0,1.76,1.015)],
 [(0,-.62,1.205),(.31,-.60,1.20),(.55,-.50,1.19),(.65,-.32,1.18),(.695,-.03,1.185),(.705,.4,1.195),(.695,.98,1.195),(.62,1.50,1.18),(.32,1.63,1.185),(0,1.65,1.185)],
 [(0,-.22,1.37),(.30,-.20,1.365),(.50,-.12,1.355),(.575,.02,1.355),(.605,.25,1.37),(.612,.55,1.375),(.605,.95,1.36),(.55,1.38,1.31),(.30,1.52,1.325),(0,1.54,1.33)],
 [(0,-.02,1.42),(.25,0,1.415),(.38,.05,1.405),(.44,.15,1.405),(.46,.32,1.42),(.46,.55,1.425),(.45,.9,1.41),(.40,1.22,1.375),(.25,1.32,1.38),(0,1.34,1.385)],
]
def sdf(px,py,poly):
    d=np.full(px.shape,1e9); s=np.ones(px.shape); n=len(poly); j=n-1
    for i in range(n):
        xi,yi=poly[i]; xj,yj=poly[j]; ex,ey=xj-xi,yj-yi; wx,wy=px-xi,py-yi
        t=np.clip((wx*ex+wy*ey)/(ex*ex+ey*ey+1e-12),0,1); d=np.minimum(d,(wx-ex*t)**2+(wy-ey*t)**2)
        c1=py>=yi; c2=py<yj; c3=ex*wy>ey*wx; f=(c1&c2&c3)|(~c1&~c2&~c3); s=np.where(f,-s,s); j=i
    return s*np.sqrt(d)
class Maske:
    """Zeichnet Flächen in Metern auf ein Bild, Alpha = kein Lack."""
    def __init__(m,a0,a1,b0,b1,ppm):
        m.w,m.h=int((a1-a0)*ppm),int((b1-b0)*ppm); m.ppm=ppm
        m.X,m.Y=np.meshgrid(a0+(np.arange(m.w)+.5)/ppm,b0+(np.arange(m.h)+.5)/ppm)
        m.f=np.zeros((m.h,m.w,4),np.float32); m.e=np.zeros((m.h,m.w,4),np.float32); m.e[...,3]=1
    def d(m,dist,farbe,rau=.4,metall=0,licht=0):
        a=np.clip(.5-dist*m.ppm,0,1)[...,None]
        m.f=m.f*(1-a)+np.array([*farbe,1],np.float32)*a; m.e=m.e*(1-a)+np.array([rau,metall,licht,1],np.float32)*a
    def poly(m,p,farbe,rund=.02,sp=False,**k):
        for s in((1,-1) if sp else (1,)): m.d(sdf(m.X*s,m.Y,p)-rund,farbe,**k)
    def kreis(m,x,y,r,farbe,sp=False,**k):
        for s in((1,-1) if sp else (1,)): m.d(np.hypot(m.X*s-x,m.Y-y)-r,farbe,**k)
    def linie(m,pts,b,farbe,sp=False,**k):
        for s in((1,-1) if sp else (1,)):
            for (x0,y0),(x1,y1) in zip(pts,pts[1:]):
                ex,ey=x1-x0,y1-y0; wx,wy=m.X*s-x0,m.Y-y0; t=np.clip((wx*ex+wy*ey)/(ex*ex+ey*ey+1e-12),0,1)
                m.d(np.hypot(wx-ex*t,wy-ey*t)-b/2,farbe,**k)
    def bilder(m,name):
        o=[]
        for a,suf in((m.f,'f'),(m.e,'e')):
            i=bpy.data.images.new(name+suf,m.w,m.h,alpha=True,float_buffer=True,is_data=True); i.pixels.foreach_set(a.astype(np.float32).ravel()); i.update(); i.pack(); o.append(i)
        return o
GLAS=(.012,.016,.024); SCHW=(.022,.023,.026); FUGE=(.035,.037,.042); SILB=(.75,.77,.80)
def seite():
    m=Maske(-2,2,0,1.5,640)
    m.poly([(-.43,1.0),(.60,1.0),(.60,1.315),(.18,1.315),(-.02,1.255)],SCHW,.022,rau=.25)
    m.poly([(-.36,1.012),(.575,1.012),(.575,1.30),(.20,1.30),(.02,1.245)],GLAS,.014,rau=.05)
    m.poly([(.71,1.012),(1.36,1.035),(1.24,1.235),(1.12,1.29),(.71,1.31)],SCHW,.022,rau=.25)
    m.poly([(.735,1.022),(1.32,1.045),(1.21,1.225),(1.10,1.275),(.735,1.295)],GLAS,.014,rau=.05)
    m.linie([(-.50,.985),(-.66,.90),(-.68,.42),(-.62,.30),(.60,.30),(.655,.42),(.655,.985)],.011,FUGE)
    m.linie([(-.70,.25),(1.0,.25)],.012,FUGE)
    m.poly([(-.655,.545),(.99,.555),(.99,.60),(-.655,.60)],SCHW,.012,rau=.5)
    m.poly([(-1.95,.505),(-1.42,.51),(-1.42,.585),(-1.95,.585)],SCHW,.014,rau=.5)
    m.poly([(1.66,.535),(2,.535),(2,.615),(1.66,.61)],SCHW,.014,rau=.5)
    m.poly([(.44,.855),(.57,.857),(.57,.885),(.44,.883)],SCHW,.012,rau=.4)
    m.kreis(-.79,.745,.028,(.95,.35,.03),rau=.25)
    m.poly([(1.66,.80),(1.90,.80),(1.90,1.0),(1.66,1.02)],(.55,.01,.01),.02,rau=.12,licht=.25)
    return m.bilder('seite')
def front():
    m=Maske(-1,1,0,1.5,900)
    m.poly([(-.61,1.005),(0,1.025),(.61,1.005),(.52,1.325),(0,1.345),(-.52,1.325)],SCHW,.02,rau=.25)
    m.poly([(-.575,1.035),(0,1.055),(.575,1.035),(.495,1.31),(0,1.33),(-.495,1.31)],GLAS,.014,rau=.05)
    lamp=[(.345,.672),(.52,.665),(.665,.70),(.735,.79),(.752,.868),(.70,.868),(.57,.80),(.42,.735)]
    m.poly(lamp,(.05,.055,.06),.016,sp=True,rau=.2)
    m.poly(lamp,(.80,.86,.93),.006,sp=True,rau=.12,metall=.35,licht=.35)
    m.kreis(.62,.752,.058,(.30,.33,.38),sp=True,rau=.15,metall=.8); m.kreis(.62,.752,.046,(1,1,1),sp=True,rau=.1,licht=1)
    m.kreis(.475,.71,.036,(.30,.33,.38),sp=True,rau=.15,metall=.8); m.kreis(.475,.71,.027,(1,1,1),sp=True,rau=.1,licht=1)
    m.poly([(.70,.80),(.735,.835),(.735,.855),(.705,.85)],(.95,.40,.05),.008,sp=True,rau=.2)
    m.poly([(-.31,.618),(.31,.618),(.325,.652),(-.325,.652)],SCHW,.012,rau=.5)
    m.poly([(-1,.500),(1,.500),(1,.585),(-1,.585)],SCHW,.0,rau=.5)
    m.poly([(-.44,.285),(.44,.285),(.50,.435),(-.50,.435)],SCHW,.02,rau=.6)
    for z in(.32,.36,.40): m.linie([(-.45,z),(.45,z)],.007,(.10,.10,.11))
    m.poly([(-.24,.395),(.24,.395),(.24,.482),(-.24,.482)],(.035,.037,.042),.006,rau=.45)
    m.kreis(.615,.375,.060,SCHW,sp=True,rau=.5); m.kreis(.615,.375,.044,(.85,.88,.92),sp=True,rau=.12,licht=.45)
    m.linie([(-.345,.69),(-.30,.735),(0,.725),(.30,.735),(.345,.69)],.010,FUGE)
    m.poly([(-.05,.665),(.05,.665),(.062,.745),(0,.76),(-.062,.745)],SCHW,.008,rau=.3)
    m.poly([(-.028,.685),(.022,.68),(.032,.73),(.0,.742),(-.03,.728)],(.9,.92,.95),.004,rau=.15,metall=.9)
    return m.bilder('front')
def pmat(name,c,rau=.5,met=0,em=None,es=0,coat=0):
    m=bpy.data.materials.new(name); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*c,1); b.inputs['Roughness'].default_value=rau; b.inputs['Metallic'].default_value=met; b.inputs['Coat Weight'].default_value=coat
    if em: b.inputs['Emission Color'].default_value=(*em,1); b.inputs['Emission Strength'].default_value=es
    return m
def schneemix(m,menge):
    """Weiße Haube auf allem, was nach oben zeigt."""
    if not menge: return m
    nt=m.node_tree; out=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL'); alt=out.inputs[0].links[0].from_socket
    ge=nt.nodes.new('ShaderNodeNewGeometry'); sp=nt.nodes.new('ShaderNodeSeparateXYZ'); no=nt.nodes.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value=5
    ad=nt.nodes.new('ShaderNodeMath'); ad.operation='MULTIPLY_ADD'; ad.inputs[1].default_value=.35
    mr=nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value=1.02-.2*menge; mr.inputs['From Max'].default_value=1.09-.2*menge
    sb=nt.nodes.new('ShaderNodeBsdfPrincipled'); sb.inputs['Base Color'].default_value=(.86,.92,1,1); sb.inputs['Roughness'].default_value=.55; mx=nt.nodes.new('ShaderNodeMixShader')
    L=nt.links.new; L(ge.outputs['Normal'],sp.inputs[0]); L(no.outputs[0],ad.inputs[0]); L(sp.outputs['Z'],ad.inputs[2]); L(ad.outputs[0],mr.inputs[0]); L(mr.outputs[0],mx.inputs[0]); L(alt,mx.inputs[1]); L(sb.outputs[0],mx.inputs[2]); L(mx.outputs[0],out.inputs[0]); return m
LACK=(.50,.525,.56)
def lackmat(name,bilder,licht,uv):
    m=pmat(name,LACK,.27,.55,coat=.6); nt=m.node_tree; b=nt.nodes['Principled BSDF']; L=nt.links.new
    if bilder:
        f,e=[nt.nodes.new('ShaderNodeTexImage') for _ in(0,1)]; f.image,e.image=bilder
        for t in(f,e): t.extension='EXTEND'
        def mix(a,bs,ziel,art='FLOAT'):
            x=nt.nodes.new('ShaderNodeMix'); x.data_type=art; i=(2,3) if art=='FLOAT' else (6,7); x.inputs[i[0]].default_value=a
            L(f.outputs['Alpha'],x.inputs[0]); L(bs,x.inputs[i[1]]); L(x.outputs[0 if art=='FLOAT' else 2],ziel)
        se=nt.nodes.new('ShaderNodeSeparateColor'); L(e.outputs[0],se.inputs[0])
        mix((*LACK,1),f.outputs['Color'],b.inputs['Base Color'],'RGBA'); mix(.27,se.outputs[0],b.inputs['Roughness']); mix(.55,se.outputs[1],b.inputs['Metallic'])
        mu=nt.nodes.new('ShaderNodeMath'); mu.operation='MULTIPLY'; mu.inputs[1].default_value=licht; L(se.outputs[2],mu.inputs[0]); mix(0,mu.outputs[0],b.inputs['Emission Strength'])
        L(f.outputs['Color'],b.inputs['Emission Color'])
    return m
def auto(licht=0,schnee=0):
    col=bpy.context.collection; eltern=bpy.data.objects.new('auto',None); col.objects.link(eltern); teile=[]
    def neu(o,m=None,bev=0,glatt=True):
        if m: o.data.materials.clear(); o.data.materials.append(m)
        if bev: x=o.modifiers.new('b','BEVEL'); x.width=bev; x.segments=3
        if glatt:
            for p in o.data.polygons: p.use_smooth=True
        o.parent=eltern; teile.append(o); return o
    # Karosserie
    n=10; voll=2*n-2; V=[];F=[];M=[]
    for r in RINGE:
        V+=[Vector(p) for p in r]+[Vector((-p[0],p[1],p[2])) for p in r[n-2:0:-1]]
    def seg(k): return k if k<n-1 else voll-1-k
    for i in range(len(RINGE)-1):
        for k in range(voll):
            k2=(k+1)%voll; F.append((i*voll+k,i*voll+k2,(i+1)*voll+k2,(i+1)*voll+k)); s=seg(k)
            M.append(1 if s<=2 and not(s==2 and i>=6) else 0)
    t=(len(RINGE)-1)*voll
    for deckel,rev in((t,False),(0,True)):
        for k in range(n-1):
            a,b=deckel+k,deckel+k+1; c,d=deckel+(voll-k-1)%voll,deckel+(voll-k)%voll
            q=[a,b,c,d] if 0<k<n-2 else ([a,b,c] if k==0 else [a,b,d]); F.append(tuple(q[::-1] if rev else q)); M.append(2)
    me=bpy.data.meshes.new('karosse'); me.from_pydata(V,[],F); me.update(); o=bpy.data.objects.new('karosse',me); col.objects.link(o)
    bs,bf=seite(),front()
    for mm in(lackmat('seite',bs,licht,0),lackmat('front',bf,licht,0),lackmat('dach',None,0,0)): me.materials.append(schneemix(mm,schnee))
    for p,x in zip(me.polygons,M): p.material_index=x
    su=o.modifiers.new('s','SUBSURF'); su.levels=su.render_levels=4
    rad=pmat('radhaus',(.012,.012,.014),.9)
    for y in(-1.11,1.33):
        for s in(-1,1):
            bpy.ops.mesh.primitive_cylinder_add(radius=.352,depth=.42,location=(s*.80,y,.315),rotation=(0,math.pi/2,0),vertices=72); c=bpy.context.object; c.data.materials.append(rad)
            bo=o.modifiers.new('r','BOOLEAN'); bo.operation='DIFFERENCE'; bo.object=c; bo.solver='EXACT'; bo.material_mode='TRANSFER'; c.hide_render=True; c['weg']=1
    dg=bpy.context.evaluated_depsgraph_get(); me2=bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data=me2
    for c in [c for c in col.objects if c.get('weg')]: bpy.data.objects.remove(c)
    while me2.uv_layers: me2.uv_layers.remove(me2.uv_layers[0])
    uv=me2.uv_layers.new(name='uv'); uv.active_render=True; uv=uv.data
    for p in me2.polygons:
        for l in p.loop_indices:
            v=me2.vertices[me2.loops[l].vertex_index].co; uv[l].uv=((v.x+1)/2,v.z/1.5) if p.material_index==1 else ((v.y+2)/4,v.z/1.5)
    neu(o)
    # Räder
    gummi=pmat('gummi',(.018,.018,.02),.75); felge=pmat('felge',(.72,.74,.78),.25,.8); dunkel=pmat('dunkel',(.03,.03,.035),.6)
    for y in(-1.11,1.33):
        for s in(-1,1):
            X=s*.715
            bpy.ops.mesh.primitive_torus_add(major_radius=.238,minor_radius=.075,major_segments=64,minor_segments=20,location=(X,y,.31),rotation=(0,math.pi/2,0)); r=bpy.context.object; r.scale=(1,1,1.25); neu(r,gummi)
            bpy.ops.mesh.primitive_cylinder_add(radius=.205,depth=.05,location=(X+s*.035,y,.31),rotation=(0,math.pi/2,0),vertices=48); neu(bpy.context.object,dunkel,.005,False)
            bpy.ops.mesh.primitive_torus_add(major_radius=.203,minor_radius=.014,major_segments=64,minor_segments=12,location=(X+s*.075,y,.31),rotation=(0,math.pi/2,0)); neu(bpy.context.object,felge)
            for k in range(9):
                a=2*math.pi*k/9+.2; bpy.ops.mesh.primitive_cube_add(size=1,location=(X+s*.075,y+.115*math.sin(a),.31+.115*math.cos(a)),rotation=(-a,0,0)); c=bpy.context.object; c.scale=(.022,.034,.18); neu(c,felge,.006,False)
            bpy.ops.mesh.primitive_cylinder_add(radius=.045,depth=.05,location=(X+s*.075,y,.31),rotation=(0,math.pi/2,0),vertices=32); neu(bpy.context.object,felge,.01,False)
    # Spiegel, Antenne, Schlitze in der Haube, Wischer
    spg=pmat('spiegel',(.09,.095,.105),.45)
    for s in(-1,1):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1,location=(s*.865,-.50,1.03),segments=32,ring_count=16); c=bpy.context.object; c.scale=(.10,.062,.068); neu(c,schneemix(spg.copy(),schnee))
        bpy.ops.mesh.primitive_cylinder_add(radius=.022,depth=.14,location=(s*.79,-.47,1.0),rotation=(0,math.pi/2,0)); neu(bpy.context.object,spg)
    bpy.ops.mesh.primitive_cylinder_add(radius=.007,depth=.46,location=(0,.13,1.60),rotation=(-.75,0,0)); neu(bpy.context.object,dunkel)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.028,location=(0,-.02,1.43)); neu(bpy.context.object,dunkel)
    dg=bpy.context.evaluated_depsgraph_get(); dg.update()
    if schnee<.8:
        for x,y in((-.27,-1.23),(-.36,-1.19)):
            ok,p,nn,_=o.ray_cast(Vector((x,y,3)),Vector((0,0,-1)))
            bpy.ops.mesh.primitive_uv_sphere_add(radius=1,location=p,segments=24,ring_count=12); c=bpy.context.object; c.scale=(.030,.105,.008); c.rotation_euler=nn.to_track_quat('Z','Y').to_euler(); neu(c,dunkel)
    for x0,x1 in((-.48,-.02),(.05,.47)):
        pts=[]
        for i in range(9):
            x=x0+(x1-x0)*i/8; y=-.985+.10*abs(x)+.05*i/8; ok,p,nn,_=o.ray_cast(Vector((x,y-.0,3)),Vector((0,0,-1))); pts.append(p+nn*.012)
        cu=bpy.data.curves.new('w','CURVE'); cu.dimensions='3D'; cu.bevel_depth=.008; sp=cu.splines.new('POLY'); sp.points.add(8)
        for q,p in zip(sp.points,pts): q.co=(*p,1)
        w=bpy.data.objects.new('w',cu); col.objects.link(w); cu.materials.append(dunkel); w.parent=eltern
    if licht:
        for s in(-1,1):
            ld=bpy.data.lights.new('sw','SPOT'); ld.energy=260*licht/6; ld.color=(1,.9,.72); ld.spot_size=math.radians(75); ld.spot_blend=.7; ld.shadow_soft_size=.06
            l=bpy.data.objects.new('sw',ld); col.objects.link(l); l.location=(s*.60,-1.95,.72); l.rotation_euler=(Vector((s*.1,-3,-1.0))).to_track_quat('-Z','Y').to_euler(); l.parent=eltern
    return eltern
