"""Y-up, forward +Z. Ring profiles for pleated cloth and repoussé armour."""
import math
import numpy as np
import trimesh

# Channels are material IDs, carried in the unused triplanar UV slot.
CLOTH, GOLD, VOID, LIGHT, BONE, STEEL = range(1, 7)
KINDS = ("ink_wraith", "hollow_engraver", "eclipse_warden")


def effigy(kind):
    vertices, triangles, materials = [], [], []
    warden = kind == "eclipse_warden"
    ghost = kind == "ink_wraith"
    n = 24

    def loft(mat, x, z, rings, tilt=0, pleat=0):
        """Stack elliptical cross-sections (height, width radius, depth radius)."""
        start = len(vertices)
        for j, (y, rx, rz) in enumerate(rings):
            for i in range(n):
                a = math.tau*i/n
                r = 1 + pleat*math.cos(8*a)
                dx = rx*r*math.sin(a)
                dy = y - rings[0][0]
                vertices.append((x + dx*math.cos(tilt) + dy*math.sin(tilt),
                                 y - dx*math.sin(tilt) + dy*(math.cos(tilt)-1),
                                 z + rz*r*math.cos(a)))
                materials.append(mat)
                if j:
                    k = start + (j-1)*n
                    u, v = k+i, k+(i+1)%n
                    triangles.extend(((u, v, u+n), (v, v+n, u+n)))
        top = start + (len(rings)-1)*n
        for i in range(1, n-1):
            triangles.extend(((start, start+i+1, start+i), (top, top+i, top+i+1)))

    def gem(mat, x, y, z, w, h, d, angle=0):
        loft(mat, x, z, [(y-h, .002, .002), (y, w, d), (y+h, .002, .002)], angle)

    hem = .39 if warden else (.23 if ghost else .46)
    floor = .38 if warden else .03
    loft(CLOTH, 0, 0, [(floor, hem, .25), (.56,.28,.21), (.91,.21,.16),
                       (1.27,.34,.20), (1.40,.17,.14)], pleat=.12)
    for y, r, d in [(floor+.035, hem-.01,.245), (.90,.24,.195), (.97,.25,.196)]:
        loft(GOLD,0,0,[(y,r,d),(y+.026,r,d)], pleat=.12)
    # Mantle and overlapping gorget, with a luminous reliquary at the sternum.
    for j in range(3):
        y = 1.03+j*.10
        loft(STEEL if warden else CLOTH,0,0,[(y,.24+j*.035,.213),(y+.14,.32+j*.03,.225)])
        loft(GOLD,0,0,[(y,.25+j*.035,.22),(y+.024,.27+j*.035,.228)])
    gem(GOLD,0,1.21,.24,.105,.19,.065)
    gem(LIGHT,0,1.21,.30,.056,.115,.034)
    loft(STEEL if warden else CLOTH,0,.02,[(1.35,.15,.16),(1.52,.203,.204),
         (1.69,.168,.166),(1.83 if ghost else 1.75,.015,.012)])
    gem(VOID,0,1.53,.192,.166,.19,.074)
    if warden:
        loft(GOLD,0,.025,[(1.59,.209,.217),(1.63,.209,.217)])
        gem(GOLD,0,1.51,.267,.026,.146,.014)
        halo = trimesh.creation.annulus(r_min=.466,r_max=.5,height=.048,sections=56)
        halo.apply_translation([0,1.43,-.23])
        triangles.extend(halo.faces + len(vertices))
        vertices.extend(halo.vertices)
        materials.extend([GOLD]*len(halo.vertices))
        for i in range(-6,7):
            a = i*math.pi/12
            gem(GOLD,.46*math.sin(a),1.43+.46*math.cos(a)+.10,-.23,.032,.10 if i%2 else .15,.03,a)
    for side in (-1,1):
        gem(LIGHT,side*.068,1.54,.249,.045,.019,.025)
        if warden:
            loft(STEEL,side*.177,.01,[(0,.15,.215),(.11,.14,.215),(.18,.10,.11),(.5,.139,.14)])
            gem(GOLD,side*.177,.31,.15,.071,.18,.03)
        else:
            # Swept, segmented antlers or trailing tendrils.
            for i in range(3):
                if ghost:
                    gem(CLOTH,side*(.14+i*.076),.33+i*.06,.02,.069,.33,.078,side*.19)
                else:
                    loft(BONE,side*(.13+i*.047),-.02,[(1.55,.069,.078),(1.72,.042,.051),
                         (2.06-i*.07,.004,.003)],side*(.21+i*.22))
        x = side*.387
        loft(STEEL if warden else CLOTH,x,.04,[(.76,.13,.17),(1.16,.10,.13),(1.34,.15,.17)],-side*.066)
        for j in range(2):
            y = 1.22+j*.094
            loft(GOLD,x,0,[(y,.20,.222),(y+.034,.205,.221)])
            loft(STEEL if warden else CLOTH,x,0,[(y+.032,.205,.22),(y+.125,.12,.149),(y+.15,.05,.06)])
        gem(BONE if not warden else STEEL,x,.777,.155,.106,.156,.124)
        if not warden:
            for i in range(3):
                gem(BONE,x+side*(i-1)*.052,.65,.221,.025,.119,.03,side*.12)
        if not ghost and (side==1 or not warden):
            # The Warden bears a single sunblade. The Engraver wields opposed burins.
            loft(GOLD,x,.282,[(.57,.038,.038),(.96,.038,.038)])
            loft(GOLD,x,.282,[(.90,.185,.043),(.953,.143,.044)])
            gem(STEEL if warden else BONE,x,1.40 if warden else 1.23,.282,.073,.49 if warden else .31,.044,0 if warden else side*.5)
    mesh = trimesh.Trimesh(np.array(vertices), np.array(triangles), process=False)
    mesh.metadata["material"] = np.asarray(materials)
    return mesh


def portrait(kind):
    """Bake a frontal view once for the software renderer's camera-facing enemies."""
    import pygame

    mesh = effigy(kind)
    v = mesh.vertices
    scale = 490 / np.ptp(v[:,1])
    width = int(np.max(np.abs(v[:,0]))*scale)*2+8
    canvas = pygame.Surface((width, 500), pygame.SRCALPHA)
    xy = np.column_stack([width/2+v[:,0]*scale, 495-(v[:,1]-v[:,1].min())*scale])
    colors = np.array([[0,0,0],[61,53,94],[232,161,76],[11,8,21],[255,244,145],
                       [222,205,171],[105,118,148]])
    if kind == "hollow_engraver":
        colors[CLOTH] = (103,39,64)
    material = mesh.metadata["material"][mesh.faces[:,0]]
    lighting = .55+.56*np.clip(mesh.face_normals @ [-.43,.64,.69],0,1)
    lighting[material==LIGHT] = 1
    tint = np.clip(colors[material]*lighting[:,None],0,255).astype(int).tolist()
    points = xy[mesh.faces].tolist()
    for face in np.argsort(v[mesh.faces,2].mean(axis=1)):
        pygame.draw.polygon(canvas, tint[face], points[face])
    return pygame.transform.smoothscale(canvas,(width//2,250))
