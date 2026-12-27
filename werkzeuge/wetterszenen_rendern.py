"""Rendert die Wetter-Szenen des Szenenbilds (Blender 5, Cycles).

blender -b -P wetterszenen_rendern.py -- SCHRIFT ZIEL szene haus_tag_regen_gruen [weitere ...]
blender -b -P wetterszenen_rendern.py -- SCHRIFT ZIEL zahlen tag|nacht VON BIS
blender -b -P wetterszenen_rendern.py -- SCHRIFT ZIEL ziffern tag|nacht ZEICHEN   (für Nachkommastellen)
blender -b -P wetterszenen_rendern.py -- SCHRIFT ZIEL probe tag|nacht TEXT        (Vergleichsbild)
Eine Szene ergibt NAME.png (alles) und NAME_v.png (nur was vor der Zahl liegt).
Aufbau NAME: motiv_tageszeit_wetter_boden. Die Vorschaugröße steuert PROZENT.
"""
import bpy, bmesh, math, random, sys, os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from mathutils import Vector
import auto206
from auto206 import pmat, schneemix
ARGS=sys.argv[sys.argv.index('--')+1:]; FONT,ZIEL,ART=ARGS[:3]; PROZENT=int(os.environ.get('PROZENT','100')); SAMPLES=int(os.environ.get('SAMPLES','96'))
WETTER=('klar','wolkig','bedeckt','regen','starkregen','gewitter','schnee','schneeregen','hagel','nebel','wind')
KAM=Vector((-4.6,-15.5,7.4)); BLICK=Vector((0,0,1.6)); WINKEL=math.radians(30.5); HUB=130
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; col=sc.collection
def ort(px,py,y):
    """Weltpunkt, der im fertigen Bild bei (px,py) liegt, in der Tiefe y."""
    q=(BLICK-KAM).to_track_quat('-Z','Y'); f=math.tan(WINKEL/2)/540
    d=q@Vector(((px-540)*f,(960-py-HUB)*f,-1)); return KAM+d*((y-KAM.y)/d.y)
# ---------- Grundformen
def fertig(o,m,bev=0,glatt=True):
    o.data.materials.clear(); o.data.materials.append(m)
    if bev: x=o.modifiers.new('b','BEVEL'); x.width=bev; x.segments=3
    if glatt:
        for p in o.data.polygons: p.use_smooth=True
    return o
def wuerfel(loc,g,m,bev=.02,rot=(0,0,0)):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc,rotation=rot); o=bpy.context.object; o.scale=g
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); return fertig(o,m,bev,False)
def zyl(loc,r,d,m,rot=(0,0,0),bev=0,v=48): bpy.ops.mesh.primitive_cylinder_add(radius=r,depth=d,location=loc,rotation=rot,vertices=v); return fertig(bpy.context.object,m,bev,False)
def kegel(loc,r1,r2,d,m,rot=(0,0,0),v=11,bev=.02): bpy.ops.mesh.primitive_cone_add(radius1=r1,radius2=r2,depth=d,location=loc,vertices=v,rotation=rot); return fertig(bpy.context.object,m,bev,False)
KUGEL={}
def kugel(loc,r,m,g=(1,1,1),rot=(0,0,0)):
    """Kugeln teilen sich ein Netz je Material, sonst dauern Flocken ewig."""
    k=m.name
    if k not in KUGEL:
        me=bpy.data.meshes.new('kugel'); bm=bmesh.new(); bmesh.ops.create_uvsphere(bm,u_segments=40,v_segments=20,radius=1); bm.to_mesh(me); bm.free(); me.materials.append(m)
        for p in me.polygons: p.use_smooth=True
        KUGEL[k]=me
    o=bpy.data.objects.new('kugel',KUGEL[k]); col.objects.link(o); o.location=loc; o.scale=[r*x for x in g]; o.rotation_euler=rot; return o
def kurve(pts,dicke,m,radien=None):
    cu=bpy.data.curves.new('k','CURVE'); cu.dimensions='3D'; cu.bevel_depth=dicke; cu.bevel_resolution=4; cu.use_fill_caps=True
    sp=cu.splines.new('POLY'); sp.points.add(len(pts)-1)
    for i,(q,p) in enumerate(zip(sp.points,pts)): q.co=(*p,1); q.radius=radien[i] if radien else 1
    cu.materials.append(m); o=bpy.data.objects.new('k',cu); col.objects.link(o); o.location=(0,0,0); o['y']=sum(p[1] for p in pts)/len(pts); return o
def licht(art,loc,e,c,ziel=(0,0,1),**k):
    ld=bpy.data.lights.new('l',art); ld.energy=e; ld.color=c
    for a,b in k.items(): setattr(ld,a,b)
    o=bpy.data.objects.new('l',ld); col.objects.link(o); o.location=loc; o.rotation_euler=(Vector(ziel)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); return o
def H(x,y): return .10*math.sin(x*1.3+.5)*math.cos(y*1.1)+.05*math.sin(x*2.7+y*1.9)
def boden_z(x,y):
    t=math.hypot(x,y)/4; return H(x,y)*(1-t**6)-.45*max(0,(t-.9)/.1)**2.2
def scheibe(R,n,rings,zf,m,glatt=True):
    me=bpy.data.meshes.new('d'); bm=bmesh.new(); prev=None; c=bm.verts.new((0,0,zf(0,0)))
    for i in range(1,rings+1):
        r=R*i/rings; ring=[bm.verts.new((r*math.cos(2*math.pi*k/n),r*math.sin(2*math.pi*k/n),zf(r*math.cos(2*math.pi*k/n),r*math.sin(2*math.pi*k/n)))) for k in range(n)]
        for k in range(n):
            if prev: bm.faces.new((prev[k],ring[k],ring[(k+1)%n],prev[(k+1)%n]))
            else: bm.faces.new((c,ring[k],ring[(k+1)%n]))
        prev=ring
    bm.normal_update(); bm.to_mesh(me); bm.free(); o=bpy.data.objects.new('d',me); col.objects.link(o); o['insel']=1; return fertig(o,m,0,glatt)
def rauschfarbe(m,c1,c2,skala=3,lo=.4,hi=.6):
    nt=m.node_tree; b=nt.nodes['Principled BSDF']; no=nt.nodes.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value=skala; no.inputs['Detail'].default_value=4
    tc=nt.nodes.new('ShaderNodeTexCoord'); r=nt.nodes.new('ShaderNodeValToRGB'); e=r.color_ramp.elements; e[0].position,e[1].position=lo,hi; e[0].color=(*c1,1); e[1].color=(*c2,1)
    nt.links.new(tc.outputs['Object'],no.inputs[0]); nt.links.new(no.outputs[0],r.inputs[0]); nt.links.new(r.outputs[0],b.inputs['Base Color']); return m
# ---------- Szene
AUTO={}
GROESSE,MITTE,GRUNDLINIE=3.5,.08,3.15 # Kommazahlen
def raeumen(behalten):
    KUGEL.clear()
    weg=[o for o in bpy.data.objects if not(behalten and (o==AUTO.get('o') or o.parent==AUTO.get('o')))]
    for o in weg: bpy.data.objects.remove(o)
    if not behalten: AUTO.clear()
    bpy.ops.outliner.orphans_purge(do_recursive=True)
def zahl(grad,m,x=-.25,z=2.75,groesse=4.7,links=False):
    k=groesse/4.7; cu=bpy.data.curves.new('z','FONT'); cu.body=grad if links or groesse!=4.7 else str(grad).replace('-','\u2212')+'°'; cu.font=bpy.data.fonts.load(FONT,check_existing=True); cu.align_x='LEFT' if links else 'CENTER'; cu.size=groesse; cu.extrude=.22*k; cu.bevel_depth=.05*k; cu.bevel_resolution=4
    o=bpy.data.objects.new('z',cu); col.objects.link(o); o.location=(x,1.2,z); o.rotation_euler=(math.pi/2,0,0)
    dg=bpy.context.evaluated_depsgraph_get(); me=bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o2=bpy.data.objects.new('zahl',me); col.objects.link(o2); o2.matrix_world=o.matrix_world.copy(); o2.location=o.location; o2.rotation_euler=o.rotation_euler; bpy.data.objects.remove(o)
    me.materials.clear(); [me.materials.append(x) for x in m]
    for p in me.polygons: p.material_index=1 if abs(p.normal.z)<.6 else 0
    return o2
def zahlmat():
    a=pmat('ice',(.45,.80,1),.18,0,(.35,.75,1),.55); a.node_tree.nodes['Principled BSDF'].inputs['Transmission Weight'].default_value=0
    return a,pmat('side',(.03,.16,.5),.3)
HIMMEL={ # unten, Mitte, oben, Stärke
 ('tag','klar'):((.015,.10,.40),(.07,.33,.82),(.015,.13,.55)),('tag','wolkig'):((.018,.11,.38),(.09,.35,.76),(.025,.16,.52)),
 ('tag','bedeckt'):((.04,.075,.15),(.17,.25,.36),(.08,.13,.21)),('tag','regen'):((.025,.065,.14),(.11,.20,.31),(.05,.10,.18)),
 ('tag','starkregen'):((.018,.042,.09),(.07,.125,.20),(.03,.06,.11)),('tag','gewitter'):((.035,.03,.11),(.10,.09,.23),(.028,.028,.09)),
 ('tag','schnee'):((.05,.11,.28),(.17,.31,.58),(.08,.17,.38)),('tag','schneeregen'):((.03,.075,.17),(.13,.23,.38),(.06,.12,.23)),
 ('tag','hagel'):((.025,.065,.12),(.09,.18,.25),(.04,.09,.15)),('tag','nebel'):((.09,.14,.21),(.26,.34,.42),(.14,.20,.28)),('tag','wind'):((.012,.11,.30),(.07,.32,.58),(.02,.16,.42)),
 ('nacht','klar'):((.10,.08,.30),(.06,.09,.36),(.004,.01,.07)),('nacht','wolkig'):((.09,.08,.26),(.06,.09,.31),(.006,.012,.07)),
 ('nacht','bedeckt'):((.045,.05,.12),(.05,.065,.14),(.012,.018,.05)),('nacht','regen'):((.02,.045,.11),(.025,.06,.15),(.005,.013,.045)),
 ('nacht','starkregen'):((.012,.025,.07),(.015,.035,.09),(.003,.008,.028)),('nacht','gewitter'):((.045,.025,.12),(.06,.035,.17),(.010,.006,.05)),
 ('nacht','schnee'):((.13,.10,.32),(.10,.13,.42),(.008,.016,.09)),('nacht','schneeregen'):((.05,.06,.18),(.05,.08,.23),(.007,.014,.06)),
 ('nacht','hagel'):((.02,.045,.10),(.03,.065,.14),(.005,.013,.045)),('nacht','nebel'):((.07,.09,.16),(.09,.12,.21),(.025,.035,.08)),('nacht','wind'):((.03,.08,.20),(.03,.10,.27),(.004,.014,.07)),
}
def himmel(nacht,wetter):
    w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; nt=w.node_tree; bg=nt.nodes['Background']; L=nt.links.new
    tc=nt.nodes.new('ShaderNodeTexCoord'); se=nt.nodes.new('ShaderNodeSeparateXYZ'); cr=nt.nodes.new('ShaderNodeValToRGB'); L(tc.outputs['Window'],se.inputs[0]); L(se.outputs['Y'],cr.inputs[0])
    u,m,o=HIMMEL['nacht' if nacht else 'tag',wetter]; e=cr.color_ramp.elements; e[0].color=(*u,1); e[1].color=(*o,1); x=e.new(.46); x.color=(*m,1)
    e[0].position=.08
    lp=nt.nodes.new('ShaderNodeLightPath'); b2=nt.nodes.new('ShaderNodeBackground'); mx=nt.nodes.new('ShaderNodeMixShader'); L(cr.outputs[0],bg.inputs[0]); bg.inputs[1].default_value=.75 if nacht else 1
    truebe=wetter in('regen','starkregen','gewitter','hagel','schneeregen')
    b2.inputs[0].default_value=((.10,.14,.38,1) if nacht else (.62,.76,1,1)); b2.inputs[1].default_value=(.45 if truebe else .7) if nacht else (.75 if truebe or wetter=='bedeckt' else .85)
    L(lp.outputs['Is Camera Ray'],mx.inputs[0]); L(b2.outputs[0],mx.inputs[1]); L(bg.outputs[0],mx.inputs[2]); L(mx.outputs[0],nt.nodes['World Output'].inputs[0])
def beleuchtung(nacht,wetter):
    if nacht:
        k={'klar':1,'schnee':1,'wolkig':.85,'wind':.85,'bedeckt':.6,'nebel':.7}.get(wetter,.5)
        fl=lambda loc,e,g,c,z=(0,0,1):licht('AREA',loc,e*k,c,z,size=g)
        fl((-6,-5,9),900,3,(.62,.75,1)); fl((5,6,5),900,3,(.75,.45,1)); fl((0,3.5,4),500,3,(.3,.7,1),(0,1.0,4.0))
    else:
        s={'klar':4.6,'wolkig':4.0,'wind':3.6,'schnee':1.6,'nebel':1.0,'bedeckt':1.2}.get(wetter,.7)
        o=licht('SUN',(5,-7,10),s,(1,.90,.74) if s>3 else (.88,.94,1)); o.data.angle=.05 if s>3 else .9
        licht('AREA',(-6,-6,9),500 if s>3 else 750,(.80,.90,1),size=5)
def wolke(px,py,y,b,m,seed,hoehe=.55):
    r=random.Random(seed); c=ort(px,py,y); n=9
    for i in range(n):
        t=i/(n-1)*2-1; h=(1-t*t)
        kugel(c+Vector((t*b,r.uniform(-.25,.25)*b,h*b*.20*r.uniform(.6,1.3))),b*(.20+.23*h)*r.uniform(.85,1.12),m,(1,.9,hoehe/.55*.92))
    kugel(c+Vector((0,0,-b*.02)),b*.98,m,(1,.42,.20))
def baum(x,y,s,tree,trunk,snow,wind):
    r=random.Random(int(x*100+y*10)); z=H(x,y)-.05; bieg=lambda h:(.30*h**1.6*s if wind else 0); kipp=lambda h:(.34*h**.8 if wind else 0)
    zyl((x,y,z+.18*s),.075*s,.45*s,trunk,v=14)
    for i in range(4):
        rr=(.62-.13*i)*s; h=.62*s; zz=.50+.36*i; rot=(0,kipp(zz*.8),r.random()*3)
        def kg(r1,r2,d,dz,m,bev):
            o=kegel((x+bieg(zz),y,z+(zz+dz)*s),r1,r2,d,m,bev=bev); o.rotation_mode='XYZ'
            from mathutils import Matrix
            o.matrix_world=Matrix.Translation(o.location)@Matrix.Rotation(rot[1],4,'Y')@Matrix.Rotation(rot[2],4,'Z'); return o
        kg(rr,.03*s,h,0,tree,.02)
        if snow: kg(rr*.74,.02*s,h*.72,.118,snow,.03)
def huette(M,schnee,anlicht,wind):
    snow,wood,wood2,stone,warm,red=[M[k] for k in('snow','wood','wood2','stone','warm','red')]; dach=snow if schnee else M['ziegel']
    hx,hy=.55,-.35; W,D,HH=1.9,1.5,1.05; z0=.02; n=8
    wuerfel((hx,hy,z0+.06),(W+.14,D+.14,.22),stone,.03)
    for i in range(n):
        z=z0+.23+i*HH/n; r=HH/n/2*1.05
        for s in(-1,1):
            zyl((hx,hy+s*D/2,z),r,W+.26,wood2 if i%2 else wood,(0,math.pi/2,0),v=20); zyl((hx+s*W/2,hy,z+.02),r,D+.26,wood if i%2 else wood2,(math.pi/2,0,0),v=20)
    wuerfel((hx,hy,z0+.7),(W-.05,D-.05,HH),wood,0)
    top=z0+.18+HH; gh=.72; hw=W/2+.02; yy=D/2+.02; me=bpy.data.meshes.new('g')
    me.from_pydata([(-hw,-yy,0),(hw,-yy,0),(0,-yy,gh),(-hw,yy,0),(hw,yy,0),(0,yy,gh)],[],[(0,1,2),(4,3,5),(0,2,5,3),(1,4,5,2),(0,3,4,1)]); g=bpy.data.objects.new('g',me); g.location=(hx,hy,top); col.objects.link(g); fertig(g,wood2,0,False)
    ang=math.atan2(gh,hw); L=math.hypot(gh,hw)+.32
    for s in(-1,1):
        cx=hx+s*(hw/2+.10); cz=top+gh/2-.05; wuerfel((cx,hy,cz+.05),(L,D+.62,.07),wood,.01,(0,s*ang,0))
        if schnee: wuerfel((cx+s*.03,hy,cz+.19),(L+.02,D+.68,.22),snow,.10,(0,s*ang,0))
        else:
            for k in range(6): # Ziegelreihen
                t=(k+.5)/6-.5; d=Vector((math.cos(ang)*s,0,-math.sin(ang))); nn=Vector((math.sin(ang)*s,0,math.cos(ang)))
                wuerfel(Vector((cx,hy,cz+.05))+d*t*L+nn*(.075+.012*(k%2)),(L/6+.05,D+.68,.075),dach,.025,(0,s*(ang+.10),0))
    if not schnee: zyl((hx,hy,top+gh+.13),.085,D+.70,dach,(math.pi/2,0,0),.02,20)
    def fenster(x,y,z,vorn=True):
        q=(lambda dx,dy,dz,a,b,c,m,bv:wuerfel((x+dx,y+dy,z+dz),(a,b,c),m,bv)) if vorn else (lambda dx,dy,dz,a,b,c,m,bv:wuerfel((x+dy,y+dx,z+dz),(b,a,c),m,bv))
        q(0,0,0,.40,.04,.44,warm,0)
        for d in(-.2,0,.2): q(d,-.03,0,.035,.05,.50,wood,.005)
        for d in(-.23,0,.23): q(0,-.03,d,.46,.05,.035,wood,.005)
        if schnee: q(0,-.06,-.24,.54,.14,.06,snow,.028)
        else:
            q(0,-.08,-.27,.52,.15,.12,wood2,.02); r=random.Random(3)
            for i in range(11):
                p=(-.22+.044*i,-.09+r.uniform(-.04,.04),-.18+r.uniform(-.02,.03)); kugel((x+p[0],y+p[1],z+p[2]) if vorn else (x+p[1],y+p[0],z+p[2]),.042,(M['blute1'],M['blatt'],M['blute2'])[i%3])
        if vorn:
            for s in(-1,1): q(s*.33,-.02,0,.2,.04,.48,red,.01)
    fy=hy-D/2-.09; fenster(hx+.42,fy,z0+.78); wuerfel((hx-.42,fy,z0+.58),(.42,.06,.82),red,.01); wuerfel((hx-.42,fy-.04,z0+.80),(.22,.02,.22),warm,0)
    wuerfel((hx-.42,fy-.2,z0+.12),(.62,.34,.10),snow if schnee else stone,.045); fenster(hx-W/2-.09,hy+.05,z0+.78,False); zyl((hx,fy+.07,top+.30),.15,.06,warm,(math.pi/2,0,0))
    wuerfel((hx+.52,hy+.3,top+.72),(.27,.27,.75),stone,.02); wuerfel((hx+.52,hy+.3,top+1.13),(.34,.34,.12),snow if schnee else stone,.05)
    for dx,dz,r in((0,.26,.08),(.07,.44,.11),(.02,.66,.14)): kugel((hx+.52+(dz*1.5-.2 if wind else dx),hy+.3,top+1.1+(dz*.55+.08 if wind else dz)),r,M['smoke'])
    for i in range(9):
        t=i/8; x=hx-.42-1.0*t+.35*math.sin(t*4); y=fy-.42-1.75*t; zyl((x,y,H(x,y)+.005),.13+.02*(i%2),.05,stone,bev=.015,v=9)
STR=(.15,-.25,math.radians(22)) # Mitte und Drehung von Straße und Auto
def strasse(M):
    cx,cy,a=STR; d=Vector((math.sin(a),-math.cos(a))); q=Vector((math.cos(a),math.sin(a))); R=3.96
    def band(w0,w1,s0,s1,m,hoch,ns=90,nw=10):
        me=bpy.data.meshes.new('s'); V=[];F=[]
        for i in range(nw+1):
            w=w0+(w1-w0)*i/nw; b=Vector((cx,cy))+q*w; pr=b.dot(d); wu=math.sqrt(max(0,pr*pr-(b.dot(b)-R*R))); lo,hi=-pr-wu,-pr+wu
            if s0 is not None:
                if s0>hi-.12 or s1<lo+.12: return
                lo,hi=max(lo,s0),min(hi,s1)
            for j in range(ns+1): p=b+d*(lo+(hi-lo)*j/ns); V.append((p.x,p.y,boden_z(p.x,p.y)+hoch))
        for i in range(nw):
            for j in range(ns): k=i*(ns+1)+j; F.append((k,k+1,k+ns+2,k+ns+1))
        me.from_pydata(V,[],F); me.update(); o=bpy.data.objects.new('s',me); col.objects.link(o); o['insel']=1; fertig(o,m)
        if me.polygons[0].normal.z<0: me.flip_normals()
    band(-1.32,1.32,None,None,M['kante'],.022); band(-1.22,1.22,None,None,M['asphalt'],.036)
    for k in range(-7,8): band(-.045,.045,k*.62-.17,k*.62+.17,M['strich'],.048,8,1)
def autoszene(M,licht_an,schnee):
    strasse(M); key=(licht_an,schnee)
    if AUTO.get('key')!=key: AUTO.update(key=key,o=auto206.auto(licht_an,schnee))
    o=AUTO['o']; o.location=(STR[0],STR[1],.05); o.rotation_euler=(0,0,STR[2]); o.scale=(1.17,)*3
def laterne(x,y,M,an,schnee):
    z=H(x,y); zyl((x,y,z+.36),.025,.75,M['trunk'],v=10); wuerfel((x,y,z+.80),(.13,.13,.18),M['lampe'],.01); wuerfel((x,y,z+.92),(.2,.2,.07),M['snow'] if schnee else M['trunk'],.03)
    if an: licht('POINT',(x,y-.02,z+.8),14,(1,.55,.2),shadow_soft_size=.1)
def bauen(motiv,nacht,wetter,schnee):
    truebe=wetter in('bedeckt','regen','starkregen','gewitter','hagel','schneeregen','nebel'); an=nacht or truebe; nass=wetter in('regen','starkregen','gewitter','schneeregen'); wind=wetter=='wind'
    himmel(nacht,wetter); beleuchtung(nacht,wetter); rs=random.Random(4)
    M=dict(snow=pmat('snow',(.86,.92,1),.55),wood=pmat('wood',(.23,.09,.035),.45 if nass else .7),wood2=pmat('wood2',(.33,.14,.055),.45 if nass else .7),trunk=pmat('trunk',(.09,.04,.02),.9),
        stone=pmat('stone',(.16,.15,.19) if nacht or schnee else (.30,.29,.32),.35 if nass else .9),red=pmat('red',(.55,.03,.03),.4),smoke=pmat('smoke',(.8,.85,1),1),
        warm=pmat('warm',(1,.6,.2) if an else (.10,.17,.24),.5 if an else .12,0,(1,.48,.13),9 if nacht else 4 if an else 0),lampe=pmat('lampe',(1,.8,.5) if an else (.8,.85,.88),.4,0,(1,.48,.13),9 if an else 0),
        ziegel=pmat('ziegel',(.42,.10,.045),.3 if nass else .65),blatt=pmat('blatt',(.07,.22,.04),.6),blute1=pmat('b1',(.85,.03,.06),.5),blute2=pmat('b2',(.95,.42,.55),.5),
        tree=pmat('tree',(.03,.13,.10) if schnee or nacht else (.045,.20,.075),.45 if nass else .8),asphalt=pmat('asphalt',(.07,.072,.082),.16 if nass else .85),kante=pmat('kante',(.30,.28,.27),.8),strich=pmat('strich',(.85,.86,.88),.6))
    M['snow'].node_tree.nodes['Principled BSDF'].inputs['Subsurface Weight'].default_value=.25
    if schnee: rauschfarbe(M['asphalt'],(.20,.21,.25),(.76,.82,.92),1.5,.34,.66); rauschfarbe(M['strich'],(.55,.56,.6),(.80,.85,.93),2.2,.42,.55); M['kante']=M['snow']
    gras=M['snow'] if schnee else rauschfarbe(pmat('gras',(.1,.3,.05),.5 if nass else .85),(.075,.24,.035),(.16,.38,.06),1.6,.38,.64)
    fels=pmat('fels',(.11,.09,.16) if nacht or schnee else (.27,.18,.13),.95)
    scheibe(4,128,60,boden_z,gras)
    scheibe(3.93,64,18,lambda x,y:-.30-3.0*(1-(math.hypot(x,y)/3.93)**2.4)*(1+.18*math.sin(5*math.atan2(y,x))+.12*math.sin(9*math.atan2(y,x)+1)),fels,False)
    if motiv=='haus': huette(M,schnee,an,wind); lat=[(-.95,-1.75),(.55,-2.15)]; mann=(1.55,-2.0)
    else: autoszene(M,(7 if nacht else 3.5) if an else 0,1 if schnee else 0); lat=[(-1.25,-1.9),(2.0,.05)]; mann=(-2.05,-2.05)
    for x,y in lat: laterne(x,y,M,an,schnee)
    for x,y,s in((-2.55,.25,1.15),(-3.0,-.9,.8),(2.75,.35,1.25),(3.05,-.75,.78),(2.35,1.5,1.35),(-2.2,1.55,1.4),(-1.9,-1.15,.55),(2.45,-1.75,.6)): baum(x,y,s,M['tree'],M['trunk'],M['snow'] if schnee else None,wind)
    # frei ist, was nicht auf Haus, Weg oder Straße liegt
    def frei(x,y,rand=0):
        if math.hypot(x,y)>3.55: return False
        if motiv=='auto': cx,cy,a=STR; return abs((x-cx)*math.cos(a)+(y-cy)*math.sin(a))>1.45+rand
        return not(-.75-rand<x<1.85+rand and -1.5-rand<y<.75+rand) and not(-1.2-rand<x<.5+rand and -3.3<y<-1.3)
    def streu(n,seed,rand=0):
        r=random.Random(seed); o=[]
        while len(o)<n:
            x,y=r.uniform(-3.6,3.6),r.uniform(-3.6,3.6)
            if frei(x,y,rand): o.append((x,y,r))
        return o
    if schnee:
        x,y=mann; z=H(x,y); s=M['snow']; t=M['trunk']
        for h,r in((.24,.28),(.62,.20),(.92,.145)): kugel((x,y,z+h),r,s)
        zyl((x,y,z+1.05),.17,.02,t); zyl((x,y,z+1.15),.11,.2,t); kegel((x-.03,y-.2,z+.92),.03,0,.18,pmat('karotte',(.9,.25,.03)),(math.pi/2,0,0),32)
        for dx in(-.05,.05): kugel((x+dx,y-.13,z+.97),.018,t)
    else:
        halm=pmat('halm',(.10,.32,.05),.7)
        for x,y,r in streu(110,21):
            for k in range(3): kegel((x+r.uniform(-.05,.05),y+r.uniform(-.05,.05),H(x,y)+.05),.022,.002,r.uniform(.10,.18),halm,(r.uniform(-.3,.3),r.uniform(-.3,.3)+(.5 if wind else 0),0),5,0)
        fb=[pmat('f%d'%i,c,.5) for i,c in enumerate(((.95,.95,.98),(.95,.72,.05),(.85,.10,.30),(.45,.20,.85)))]
        for i,(x,y,r) in enumerate(streu(46,22)): zyl((x,y,H(x,y)+.06),.007,.14,halm,v=6); kugel((x,y,H(x,y)+.14),.042,fb[i%4],(1,1,.6))
        busch=pmat('busch',(.05,.21,.05),.8)
        for x,y in((mann[0]+.15,mann[1]),(2.9,-1.5) if motiv=='haus' else (-3.2,.75)):
            for dx,dy,r in((0,0,.26),(.24,.05,.19),(-.22,.03,.18),(.05,-.14,.17)): kugel((x+dx,y+dy,H(x,y)+r*.7),r,busch)
    if nass:
        pf=pmat('pfuetze',(.10,.16,.24) if not nacht else (.03,.05,.10),.03 if not nacht else .2,.0); pf.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.12 if nacht else 1
        ring=pmat('ring',(.75,.88,1),.2,0,(.6,.8,1),.25)
        pl=[(-1.75,-2.3,.62),(-.6,-2.95,.5),(1.5,-2.75,.55),(-2.6,-1.6,.42),(2.7,-.05,.4)] if motiv=='haus' else [(-2.5,-1.85,.5),(-1.9,-2.75,.42),(1.25,-2.9,.62),(.15,-2.55,.45),(2.9,-.9,.35)]
        for x,y,r in pl:
            o=zyl((x,y,H(x,y)+(.052 if motiv=='auto' and x>-.5 and x<2 else .022)),r,.012,pf,bev=0,v=40); o.scale=(1.25,.8,1); o.rotation_euler=(0,0,x)
        r=random.Random(9)
        for i in range(70 if wetter!='schneeregen' else 30):
            x,y=r.uniform(-3.4,3.4),r.uniform(-3.4,2)
            if math.hypot(x,y)>3.4 or (motiv=='haus' and -.6<x<1.7 and -1.3<y<.6): continue
            bpy.ops.mesh.primitive_torus_add(major_radius=r.uniform(.05,.11),minor_radius=.006,major_segments=24,minor_segments=6,location=(x,y,H(x,y)+.055)); fertig(bpy.context.object,ring)
    # Niederschlag
    flocke=pmat('flocke',(.86,.92,1),.55,0,(.7,.85,1),.0 if nacht else .5)
    if wetter=='schnee':
        r=random.Random(4)
        for i in range(260): kugel((r.uniform(-4.2,4.2),r.uniform(-3.5,2.6),r.uniform(.5,8 if nacht else 6.5)),r.uniform(.014,.040),flocke)
    if wetter=='schneeregen':
        r=random.Random(5)
        for i in range(150): kugel((r.uniform(-4.2,4.2),r.uniform(-3.5,2.6),r.uniform(.4,6.5)),r.uniform(.018,.042),flocke)
    if nass:
        tropf=pmat('tropfen',(.70,.86,1),.1,0,(.50,.75,1),.55 if nacht else .7); r=random.Random(6); n,l,sch={'regen':(330,.30,.10),'starkregen':(780,.52,.20),'gewitter':(520,.42,.24),'schneeregen':(170,.26,.12)}[wetter]
        for i in range(n):
            k=r.uniform(.7,1.25); kugel((r.uniform(-4.4,4.4),r.uniform(-3.6,2.8),r.uniform(.25,6.5)),1,tropf,(.011,.011,l*k/2),(0,sch,0))
    if wetter=='hagel':
        eis=pmat('eis',(.80,.90,1),.12,0,(.6,.8,1),.12 if nacht else .3); r=random.Random(7)
        for i in range(190): kugel((r.uniform(-4.2,4.2),r.uniform(-3.5,2.6),r.uniform(.4,6.5)),r.uniform(.035,.075),eis,(1,.92,.95),(r.random()*3,0,0))
        for x,y,q in streu(230,31): kugel((x,y,H(x,y)+.03),q.uniform(.03,.065),eis)
    # Himmelskörper und Wolken
    hell=lambda g:pmat('wolke',(g,g*1.03,g*1.10) if not nacht else (g*.55,g*.62,g*.95),1)
    if wetter in('klar','wolkig','wind') and not nacht:
        so=pmat('sonne',(.25,.09,.0),.6,0,(1,.40,.0),.55); px,py=(905,335) if wetter=='klar' else (880,335); c=ort(px,py,3.4); kugel(c,.60,so)
        qx=ort(px+10,py,3.4)-c; qx.normalize(); qz=ort(px,py-10,3.4)-c; qz.normalize()
        for i in range(12):
            a=2*math.pi*i/12; d=qx*math.cos(a)+qz*math.sin(a); kurve([c+d*.78,c+d*(1.02 if i%2 else 1.12)],.060,so)
    if nacht and wetter in('klar','wolkig','wind'):
        mo=pmat('mond',(1,.86,.55),.7,0,(1,.80,.42),1.3); P=[]
        for i in range(41): a=math.radians(-105+210*i/40); P.append((math.cos(a),math.sin(a)))
        ax,ay=P[-1]; cx=-.42; rr=math.hypot(ax-cx,ay); w0=math.atan2(ay,ax-cx)
        for i in range(1,40): a=w0-2*w0*i/40; P.append((cx+rr*math.cos(a),rr*math.sin(a)))
        dreh=math.radians(28); P=[ort(885+62*(x*math.cos(dreh)-y*math.sin(dreh)),335+62*(x*math.sin(dreh)+y*math.cos(dreh)),3.4) for x,y in P]
        bm=bmesh.new(); f=bm.faces.new([bm.verts.new(p) for p in P]); ex=bmesh.ops.extrude_face_region(bm,geom=[f]); bmesh.ops.translate(bm,verts=[v for v in ex['geom'] if isinstance(v,bmesh.types.BMVert)],vec=(0,.22,0)); bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
        me=bpy.data.meshes.new('mond'); bm.to_mesh(me); o=bpy.data.objects.new('mond',me); col.objects.link(o); o['y']=3.4; fertig(o,mo,.05,False)
        st=pmat('stern',(1,1,1),1,0,(.85,.92,1),4); r=random.Random(11)
        for i in range(130 if wetter=='klar' else 60):
            px,py=r.uniform(15,1065),r.uniform(20,1150)
            if math.hypot(px-895,py-335)>95: kugel(ort(px,py,6),r.choice((.012,.016,.022,.034)),st)
    if wetter=='wolkig': m=hell(.95); wolke(200,340,2.9,1.05,m,1); wolke(800,392,2.5,.95,m,2); wolke(560,285,3.6,.55,m,3)
    if wetter=='wind': m=hell(.92); wolke(230,330,2.9,.95,m,4,.42); wolke(650,300,3.4,.70,m,5,.40)
    if truebe and wetter!='nebel':
        g={'bedeckt':.72,'regen':.48,'starkregen':.27,'gewitter':.22,'hagel':.38,'schneeregen':.55}[wetter]; m=hell(g); m2=hell(g*.72)
        for i,(px,py,y,b) in enumerate(((120,300,3.0,1.25),(420,262,3.4,1.35),(720,275,3.2,1.30),(980,305,2.9,1.20),(270,350,2.4,.95),(600,335,2.6,1.0),(880,358,2.4,.95))): wolke(px,py,y,b,m2 if i<4 else m,20+i)
        if wetter=='bedeckt': pass
    if wetter=='gewitter':
        bl=pmat('blitz',(.3,.15,.0),.6,0,(1,.52,.0),.95)
        for (px,py,g,y) in((935,385,1,2.2),(105,385,.72,2.6)):
            F=[(0,0),(62,0),(34,120),(78,120),(-22,330),(8,175),(-40,175)]; P=[ort(px+a*g,py+b*g,y) for a,b in F]; bm=bmesh.new(); vs=[bm.verts.new(p) for p in P]; f=bm.faces.new(vs); ex=bmesh.ops.extrude_face_region(bm,geom=[f]); bmesh.ops.translate(bm,verts=[v for v in ex['geom'] if isinstance(v,bmesh.types.BMVert)],vec=(0,.16,0)); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); me=bpy.data.meshes.new('bl'); bm.to_mesh(me); o=bpy.data.objects.new('bl',me); col.objects.link(o); fertig(o,bl,.02,False); o['y']=y
            licht('POINT',ort(px,py+150*g,y-.5),420*g,(.80,.78,1),shadow_soft_size=.5)
    if wetter=='schnee' and not nacht: m=hell(.80); wolke(190,320,3.1,1.1,m,41); wolke(560,290,3.5,1.0,m,42); wolke(900,325,3.0,1.1,m,43)
    if wetter=='nebel':
        nb=bpy.data.materials.new('nebel'); nb.use_nodes=True; nt=nb.node_tree; nt.nodes.remove(nt.nodes['Principled BSDF']); L=nt.links.new; out=nt.nodes['Material Output']
        tr=nt.nodes.new('ShaderNodeBsdfTransparent'); em=nt.nodes.new('ShaderNodeEmission'); em.inputs[0].default_value=(.66,.75,.84,1) if not nacht else (.17,.21,.33,1); em.inputs[1].default_value=.8; mx=nt.nodes.new('ShaderNodeMixShader')
        lw=nt.nodes.new('ShaderNodeLayerWeight'); lw.inputs[0].default_value=.5; iv=nt.nodes.new('ShaderNodeMath'); iv.operation='SUBTRACT'; iv.inputs[0].default_value=1; po=nt.nodes.new('ShaderNodeMath'); po.operation='POWER'; po.inputs[1].default_value=2.2; mu=nt.nodes.new('ShaderNodeMath'); mu.operation='MULTIPLY'; mu.inputs[1].default_value=.34
        L(lw.outputs['Facing'],iv.inputs[1]); L(iv.outputs[0],po.inputs[0]); L(po.outputs[0],mu.inputs[0]); L(mu.outputs[0],mx.inputs[0]); L(tr.outputs[0],mx.inputs[1]); L(em.outputs[0],mx.inputs[2]); L(mx.outputs[0],out.inputs[0]); r=random.Random(13)
        for i in range(34):
            o=kugel((r.uniform(-4.6,4.6),r.uniform(-4.2,3.2),r.uniform(-.2,1.5)),r.uniform(1.0,1.9),nb,(1.25,.6,.34)); o.visible_shadow=False; o.visible_diffuse=o.visible_glossy=False
    if wind:
        st=pmat('bo',(.9,.95,1),.5,0,(.85,.93,1),.55 if nacht else .9)
        for (x0,y0,z0,l,k) in((-4.0,-2.6,1.15,3.6,.26),(-4.2,.9,2.35,3.4,.30),(.9,-2.9,.75,2.9,.22),(1.2,2.2,2.55,2.7,.24)):
            pts=[Vector((x0+l*t/40,y0,z0+.10*math.sin(t/40*5))) for t in range(41)]; e=pts[-1]
            for t in range(1,34): a=t/33*math.pi*1.75; kk=k*(1-t/60); pts.append(e+Vector((kk*math.sin(a),0,kk*(1-math.cos(a)))))
            nn=len(pts); kurve(pts,.022,st,[min(1,i/12)*(1 if i<nn-14 else max(.15,(nn-i)/14)) for i in range(nn)])
        r=random.Random(17); la=[pmat('l%d'%i,c,.6) for i,c in enumerate(((.55,.16,.02),(.70,.36,.03),(.12,.30,.04)))]
        for i in range(60): kugel((r.uniform(-4.2,4.2),r.uniform(-3.4,2.6),r.uniform(.3,5)),r.uniform(.05,.085),la[i%3],(1,.55,.10),(r.random()*6,r.random()*6,r.random()*6))
# ---------- Rendern
def einstellen():
    bpy.context.view_layer.update()
    c=bpy.data.cameras.new('c'); k=bpy.data.objects.new('c',c); col.objects.link(k); k.location=KAM; k.rotation_euler=(BLICK-KAM).to_track_quat('-Z','Y').to_euler(); c.sensor_fit='HORIZONTAL'; c.angle=WINKEL; sc.camera=k
    sc.render.engine='CYCLES'; p=bpy.context.preferences.addons['cycles'].preferences
    try:
        p.compute_device_type='OPTIX'; p.get_devices()
        for d in p.devices: d.use=d.type=='OPTIX'
        gpu=any(d.use for d in p.devices)
    except TypeError: gpu=False
    sc.cycles.device='GPU' if gpu else 'CPU'; sc.cycles.samples=SAMPLES; sc.cycles.use_denoising=True; sc.cycles.max_bounces=6; sc.cycles.transparent_max_bounces=40
    r=sc.render; r.resolution_x=1080; r.resolution_y=1920; r.resolution_percentage=PROZENT; r.image_settings.file_format='PNG'; r.border_min_x=0; r.border_max_x=1; r.border_min_y=.54; r.border_max_y=.78; r.use_crop_to_border=False
    sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'; sc.view_settings.exposure=.5
def rendern(name,frei):
    r=sc.render; r.film_transparent=frei; r.use_border=frei; r.image_settings.color_mode='RGBA' if frei else 'RGB'; r.filepath=f'{ZIEL}/{name}.png'; bpy.ops.render.render(write_still=True)
if ART=='szene':
    for name in ARGS[3:]:
        motiv,zeit,wetter,bo=name.split('_'); schnee=bo=='schnee'; assert wetter in WETTER; nacht=zeit=='nacht'
        an=nacht or wetter in('bedeckt','regen','starkregen','gewitter','hagel','schneeregen','nebel')
        raeumen(motiv=='auto' and AUTO.get('key')==((7 if nacht else 3.5) if an else 0,1 if schnee else 0))
        bauen(motiv,nacht,wetter,schnee); einstellen(); z=zahl(-3,zahlmat()); z.visible_camera=False; rendern(name,False)
        for o in sc.objects:
            if o.type in('MESH','CURVE') and (o.get('insel') or o.get('y',o.matrix_world.translation.y)>=.95): o.visible_camera=False
        rendern(name+'_v',True)
        if AUTO.get('o'):
            for o in AUTO['o'].children: o.visible_camera=True
elif ART in('ziffern','probe'):
    # Einzelne Zeichen in festen Abständen, damit szenenbild.js sie perspektivisch
    # richtig zu Kommazahlen zusammensetzt. Lage und Breiten stehen in ziffern_*.json.
    import json
    zeit,text=ARGS[3:5]; nacht=zeit=='nacht'; w='schnee' if nacht else 'wolkig'; himmel(nacht,w); beleuchtung(nacht,w); einstellen(); bpy.context.view_layer.update()
    X0,SCHRITT,PHASEN,ANZAHL=-4.5,.45,4,20
    def bild(p): c=sc.camera.matrix_world.inverted()@Vector(p); f=540/math.tan(WINKEL/2); return 540+f*c.x/-c.z,960-f*c.y/-c.z-HUB
    if ART=='probe': zahl(text,zahlmat(),MITTE,GRUNDLINIE,GROESSE); rendern(f'probe_{zeit}',True)
    else:
        alle=[]
        for zeichen in text:
            name={',':'komma','\u2212':'minus','°':'grad'}.get(zeichen,zeichen); zmat=zahlmat()
            for ph in range(PHASEN):
                os_=[]
                for k in range(ph,ANZAHL,PHASEN):
                    x=X0+k*SCHRITT; o=zahl(zeichen,zmat,x,GRUNDLINIE,GROESSE,True); os_.append(o); b=[bild(o.matrix_basis@v.co) for v in o.data.vertices]
                    kasten=[math.floor(min(p[0] for p in b))-3,math.floor(min(p[1] for p in b))-3,math.ceil(max(p[0] for p in b))+3,math.ceil(max(p[1] for p in b))+3]
                    if kasten[0]>=0 and kasten[2]<=1080: alle.append(dict(zeichen=zeichen,k=k,datei=f'{zeit}_z{name}_{ph}',kasten=kasten))
                rendern(f'{zeit}_z{name}_{ph}',True)
                for o in os_: bpy.data.objects.remove(o)
        json.dump(dict(x0=X0,schritt=SCHRITT,punkte=[[x,*bild((x,1.2,GRUNDLINIE))] for x in(-4,0,4)],bilder=alle),open(f'{ZIEL}/ziffern_{zeit}_{ord(text[0])}.json','w'))
else:
    zeit,von,bis=ARGS[3],int(ARGS[4]),int(ARGS[5]); nacht=zeit=='nacht'; w='schnee' if nacht else 'wolkig'; himmel(nacht,w); beleuchtung(nacht,w); einstellen()
    for g in range(von,bis+1): z=zahl(g,zahlmat()); rendern(f'{zeit}_{g}',True); bpy.data.objects.remove(z)
