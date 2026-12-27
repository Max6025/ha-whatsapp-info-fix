"""Rendert die Bilder für das Szenenbild des Add-ons (Blender 5, Cycles).

Aufruf: blender -b -P szene_rendern.py -- SCHRIFT ZIELORDNER grund
        blender -b -P szene_rendern.py -- SCHRIFT ZIELORDNER -30 45
SCHRIFT ist Montserrat-Black. "grund" ergibt die Szene ohne Zahl, zwei Zahlen
ergeben die freigestellten Temperaturen dieses Bereichs.
"""
import bpy, math, random, sys
ARGS=sys.argv[sys.argv.index('--')+1:]
FONT,ZIEL=ARGS[0],ARGS[1]
random.seed(4)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
def mat(n,c,rough=.6,em=None,es=0,trans=0,sss=0):
    m=bpy.data.materials.new(n); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*c,1); b.inputs['Roughness'].default_value=rough
    if em: b.inputs['Emission Color'].default_value=(*em,1); b.inputs['Emission Strength'].default_value=es
    b.inputs['Transmission Weight'].default_value=trans
    b.inputs['Subsurface Weight'].default_value=sss
    return m
snow=mat('snow',(.86,.92,1),.55,sss=.25); wood=mat('wood',(.23,.09,.035),.7); wood2=mat('wood2',(.33,.14,.055),.7)
tree=mat('tree',(.03,.13,.10),.8); trunk=mat('trunk',(.09,.04,.02),.9); stone=mat('stone',(.16,.15,.19),.9)
rock=mat('rock',(.11,.09,.16),.95); warm=mat('warm',(1,.6,.2),.5,(1,.48,.13),9); red=mat('red',(.55,.03,.03),.4)
ice=mat('ice',(.45,.80,1),.18,(.35,.75,1),.55); side=mat('side',(.03,.16,.5),.3); smoke=mat('smoke',(.8,.85,1),1,sss=.5)
def fin(o,m,bev=0,seg=3,sm=True):
    o.data.materials.append(m)
    if bev:
        x=o.modifiers.new('b','BEVEL'); x.width=bev; x.segments=seg
    if sm:
        for p in o.data.polygons: p.use_smooth=True
    return o
def cube(loc,size,m,bev=.02,rot=(0,0,0)):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc,rotation=rot); o=bpy.context.object; o.scale=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); return fin(o,m,bev,3,False)
def cyl(loc,r,d,m,rot=(0,0,0),bev=0,v=48):
    bpy.ops.mesh.primitive_cylinder_add(radius=r,depth=d,location=loc,rotation=rot,vertices=v); return fin(bpy.context.object,m,bev,3,False)
def ball(loc,r,m,sc_=(1,1,1)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r,location=loc,segments=40,ring_count=20); o=bpy.context.object; o.scale=sc_; return fin(o,m)
# Insel
def H(x,y): return .10*math.sin(x*1.3+.5)*math.cos(y*1.1)+.05*math.sin(x*2.7+y*1.9)
bpy.ops.mesh.primitive_circle_add(vertices=96,radius=1,fill_type='NOTHING'); bpy.ops.object.delete()
import bmesh
def disc(R,n,rings,zf,m):
    me=bpy.data.meshes.new('d'); bm=bmesh.new(); prev=None; c=bm.verts.new((0,0,zf(0,0,0)))
    for i in range(1,rings+1):
        r=R*i/rings; ring=[]
        for k in range(n):
            a=2*math.pi*k/n; x,y=r*math.cos(a),r*math.sin(a); ring.append(bm.verts.new((x,y,zf(x,y,r/R))))
        for k in range(n):
            if prev: bm.faces.new((prev[k],ring[k],ring[(k+1)%n],prev[(k+1)%n]))
            else: bm.faces.new((c,ring[k],ring[(k+1)%n]))
        prev=ring
    bm.normal_update(); bm.to_mesh(me); o=bpy.data.objects.new('d',me); sc.collection.objects.link(o); return fin(o,m)
def edge(t): return -.45*max(0,(t-.9)/.1)**2.2
disc(4,128,60,lambda x,y,t:H(x,y)*(1-t**6)+edge(t),snow)
def rz(x,y,t):
    a=math.atan2(y,x); return -.30-3.0*(1-t**2.4)*(1+.18*math.sin(5*a)+.12*math.sin(9*a+1))
o=disc(3.93,64,18,rz,rock)
for p in o.data.polygons: p.use_smooth=False
# Huette
hx,hy=.55,-.35; W,D,HH=1.9,1.5,1.05; z0=.02
cube((hx,hy,z0+.06),(W+.14,D+.14,.22),stone,.03)
n=8
for i in range(n):
    z=z0+.23+i*HH/n; r=HH/n/2*1.05
    for s in(-1,1):
        cyl((hx,hy+s*D/2,z),r,W+.26,wood2 if i%2 else wood,(0,math.pi/2,0),v=20)
        cyl((hx+s*W/2,hy,z+.02),r,D+.26,wood if i%2 else wood2,(math.pi/2,0,0),v=20)
cube((hx,hy,z0+.7),(W-.05,D-.05,HH),wood,0)
top=z0+.18+HH; gh=.72
# Giebel (nach -y und +y gerichtet)
me=bpy.data.meshes.new('g'); hw=W/2+.02; yy=D/2+.02
v=[(-hw,-yy,0),(hw,-yy,0),(0,-yy,gh),(-hw,yy,0),(hw,yy,0),(0,yy,gh)]
me.from_pydata(v,[],[(0,1,2),(4,3,5),(0,2,5,3),(1,4,5,2),(0,3,4,1)]); g=bpy.data.objects.new('g',me); g.location=(hx,hy,top); sc.collection.objects.link(g); fin(g,wood2,0,1,False)
ang=math.atan2(gh,hw); L=math.hypot(gh,hw)+.32
for s in(-1,1):
    cx=hx+s*(hw/2+.10); cz=top+gh/2-.05
    cube((cx,hy,cz+.05),(L,D+.62,.07),wood,.01,(0,s*ang,0))
    cube((cx-.0+s*.03,hy,cz+.19),(L+.02,D+.68,.22),snow,.10,(0,s*ang,0))
# Fenster, Tuer (Vorderseite -y und Seite -x)
def win(x,y,z,front=True):
    if front:
        cube((x,y,z),(.40,.04,.44),warm,0); 
        for dx in(-.2,0,.2): cube((x+dx,y-.03,z),(.035,.05,.50),wood,.005)
        for dz in(-.23,0,.23): cube((x,y-.03,z+dz),(.46,.05,.035),wood,.005)
        cube((x,y-.06,z-.24),(.54,.14,.06),snow,.028)
        for s in(-1,1): cube((x+s*.33,y-.02,z),(.2,.04,.48),red,.01)
    else:
        cube((x,y,z),(.04,.44,.44),warm,0)
        for dy in(-.22,0,.22): cube((x-.03,y+dy,z),(.05,.035,.5),wood,.005)
        for dz in(-.23,0,.23): cube((x-.03,y,z+dz),(.05,.5,.035),wood,.005)
        cube((x-.06,y,z-.24),(.14,.58,.06),snow,.028)
fy=hy-D/2-.09
win(hx+.42,fy,z0+.78); cube((hx-.42,fy,z0+.58),(.42,.06,.82),red,.01); cube((hx-.42,fy-.04,z0+.80),(.22,.02,.22),warm,0)
cube((hx-.42,fy-.2,z0+.12),(.62,.34,.10),snow,.045)
win(hx-W/2-.09,hy+.05,z0+.78,False)
cyl((hx,fy+.07,top+.30),.15,.06,warm,(math.pi/2,0,0)); 
cube((hx+.52,hy+.3,top+.72),(.27,.27,.75),stone,.02); cube((hx+.52,hy+.3,top+1.13),(.34,.34,.12),snow,.05)
for i,(dx,dz,r) in enumerate([(0,.26,.08),(.07,.44,.11),(.02,.66,.14)]): ball((hx+.52+dx,hy+.3,top+1.1+dz),r,smoke)
# Baeume
def baum(x,y,s):
    z=H(x,y)-.05; cyl((x,y,z+.18*s),.075*s,.45*s,trunk,v=14)
    for i in range(4):
        r=(.62-.13*i)*s; h=.62*s; zz=z+(.50+.36*i)*s
        bpy.ops.mesh.primitive_cone_add(radius1=r,radius2=.03*s,depth=h,location=(x,y,zz),vertices=11,rotation=(0,0,random.random()*3)); fin(bpy.context.object,tree,.02,2,False)
        bpy.ops.mesh.primitive_cone_add(radius1=r*.74,radius2=.02*s,depth=h*.72,location=(x,y,zz+h*.19),vertices=11,rotation=(0,0,random.random()*3)); fin(bpy.context.object,snow,.03,2,False)
for x,y,s in[(-2.55,.25,1.15),(-3.0,-.9,.8),(2.75,.35,1.25),(3.05,-.75,.78),(2.35,1.5,1.35),(-2.2,1.55,1.4),(-1.9,-1.15,.55),(2.35,-1.75,.6)]: baum(x,y,s)
# Weg, Laterne, Schneemann
for i in range(9):
    t=i/8; x=hx-.42-1.0*t+.35*math.sin(t*4); y=fy-.42-1.75*t; cyl((x,y,H(x,y)+.005),.13+.02*(i%2),.05,stone,bev=.015,v=9)
for x,y in[(-.95,-1.75),(.55,-2.15)]:
    z=H(x,y); cyl((x,y,z+.36),.025,.75,trunk,v=10); cube((x,y,z+.80),(.13,.13,.18),warm,.01); cube((x,y,z+.92),(.2,.2,.07),snow,.03)
    bpy.ops.object.light_add(type='POINT',location=(x,y-.02,z+.8)); l=bpy.context.object.data; l.energy=14; l.color=(1,.55,.2); l.shadow_soft_size=.1
sx,sy=1.55,-2.0; z=H(sx,sy); ball((sx,sy,z+.24),.28,snow); ball((sx,sy,z+.62),.20,snow); ball((sx,sy,z+.92),.145,snow); cyl((sx,sy,z+1.05),.17,.02,trunk); cyl((sx,sy,z+1.15),.11,.2,trunk)
bpy.ops.mesh.primitive_cone_add(radius1=.03,radius2=0,depth=.18,location=(sx-.03,sy-.2,z+.92),rotation=(math.pi/2,0,0)); fin(bpy.context.object,mat('kar',(.9,.25,.03)))
for dx in(-.05,.05): ball((sx+dx,sy-.13,z+.97),.018,trunk)
# Zahl aus Eis
SCHRIFT=bpy.data.fonts.load(FONT)
def zahl(grad):
    bpy.ops.object.text_add(location=(-.25,1.2,2.75),rotation=(math.pi/2,0,0)); t=bpy.context.object
    t.data.body=str(grad).replace('-','\u2212')+'°'; t.data.font=SCHRIFT; t.data.align_x='CENTER'
    t.data.size=4.7; t.data.extrude=.22; t.data.bevel_depth=.05; t.data.bevel_resolution=4; t.data.materials.append(ice)
    bpy.ops.object.select_all(action='DESELECT'); t.select_set(True); bpy.context.view_layer.objects.active=t
    bpy.ops.object.convert(target='MESH'); t=bpy.context.object; t.data.materials.append(side)
    for p in t.data.polygons:
        if abs(p.normal.z)<.6: p.material_index=1
    return t
for x,y in[(-.6,1.05),(.9,1.1),(-1.3,1.15),(1.6,1.1),(.2,1.0)]: ball((x,y,.02),.42,snow,(1.3,.7,.45))
# Schneeflocken
for i in range(150):
    ball((random.uniform(-4.2,4.2),random.uniform(-3.5,2.5),random.uniform(.6,7.2)),random.uniform(.012,.034),snow)
# Licht
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; nt=w.node_tree; bg=nt.nodes['Background']
tc=nt.nodes.new('ShaderNodeTexCoord'); sep=nt.nodes.new('ShaderNodeSeparateXYZ'); cr=nt.nodes.new('ShaderNodeValToRGB')
nt.links.new(tc.outputs['Window'],sep.inputs[0]); nt.links.new(sep.outputs['Y'],cr.inputs[0]); nt.links.new(cr.outputs[0],bg.inputs[0])
cr.color_ramp.elements[0].color=(.13,.10,.32,1); cr.color_ramp.elements[1].color=(.008,.016,.09,1); e=cr.color_ramp.elements.new(.42); e.color=(.10,.13,.42,1)
bg.inputs[1].default_value=.75
def area(loc,e,size,c,tgt=(0,0,1)):
    bpy.ops.object.light_add(type='AREA',location=loc); o=bpy.context.object; o.data.energy=e; o.data.size=size; o.data.color=c
    from mathutils import Vector
    o.rotation_euler=(Vector(tgt)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
area((-6,-5,9),900,3,(.62,.75,1)); area((5,6,5),900,3,(.75,.45,1)); area((0,3.5,4),500,3,(.3,.7,1),(0,1.0,4.0))
from mathutils import Vector
bpy.ops.object.camera_add(location=(-4.6,-15.5,7.4)); c=bpy.context.object; tgt=Vector((0,0,1.6)); c.rotation_euler=(tgt-c.location).to_track_quat('-Z','Y').to_euler(); c.data.sensor_fit='HORIZONTAL'; c.data.angle=math.radians(30.5); sc.camera=c
c.data.dof.use_dof=False
cy=bpy.context.preferences.addons['cycles'].preferences
try:
    cy.compute_device_type='OPTIX'; cy.get_devices()
    for d in cy.devices: d.use=d.type=='OPTIX'
    GPU=any(d.use for d in cy.devices)
except TypeError: GPU=False
sc.render.engine='CYCLES'; sc.cycles.device='GPU' if GPU else 'CPU'; sc.cycles.samples=64; sc.cycles.use_denoising=True; sc.cycles.max_bounces=6
sc.render.resolution_x=1080; sc.render.resolution_y=1920; sc.render.resolution_percentage=100
sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'; sc.view_settings.exposure=.5
sc.render.image_settings.file_format='PNG'
if ARGS[2]=='grund':
    # Die Zahl bleibt für die Kamera unsichtbar, wirft aber Licht und Schatten.
    zahl(-3).visible_camera=False
    sc.render.filepath=f'{ZIEL}/grund.png'; bpy.ops.render.render(write_still=True)
    # Vordergrund allein: alles vor der Zahl, für Zahlen mit Nachkommastellen.
    bpy.context.view_layer.update()
    for o in sc.objects:
        if o.type in('MESH','CURVE') and (max(o.dimensions)>5 or o.matrix_world.translation.y>=.95): o.visible_camera=False
    sc.render.film_transparent=True; sc.render.image_settings.color_mode='RGBA'
    sc.render.filepath=f'{ZIEL}/haus_nacht_schnee_schnee_v.png'; bpy.ops.render.render(write_still=True)
else:
    # Alles außer der Zahl ist Aussparung, damit Flocken davor frei bleiben.
    for o in sc.objects: o.is_holdout=True
    sc.render.film_transparent=True; sc.render.image_settings.color_mode='RGBA'
    sc.render.use_border=True; sc.render.use_crop_to_border=False
    sc.render.border_min_x=0; sc.render.border_max_x=1; sc.render.border_min_y=.54; sc.render.border_max_y=.78
    for grad in range(int(ARGS[2]),int(ARGS[3])+1):
        t=zahl(grad); sc.render.filepath=f'{ZIEL}/{grad}.png'; bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(t)
