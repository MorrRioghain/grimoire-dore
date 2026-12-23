"""Act II architecture. Coordinates are half-open tile intervals."""
from collections import deque

CHAPTERS = [
    ("glass_tides", "V  /  Tideglass Causeway", (.62, 1.08, 1.31)),
    ("cinder_forge", "VI  /  Furnace of Saints", (1.38, .78, .55)),
    ("thorn_archive", "VII  /  Thornbound Archive", (.68, 1.19, .80)),
    ("night_court", "VIII  /  Court of the Last Star", (1.04, .80, 1.33)),
]
TINTS = {key: tint for key, _, tint in CHAPTERS}


def build_map(index):
    grid = [[0]*28 for _ in range(28)]
    def block(x, y, w, h, material):
        for row in grid[y:y+h]:
            row[x:x+w] = [material]*w
    trim = (5, 6, 4, 2)[index]
    for edge in (0,27):
        block(edge,0,1,28,trim)
        block(0,edge,28,1,trim)
    block(11,0,6,1,6)
    if index == 0:  # Three long approaches linked by transverse bridges
        for x in (6, 19):
            for y in (5, 12, 20):
                block(x,y,3,4,5)
        for x in (12,15):
            block(x,9,1,1,2)
            block(x,18,1,1,2)
    elif index == 1:  # Offset blast screens
        for i,y in enumerate((6,11,16,21)):
            block(1 if i%2 else 9,y,18,1,3)
            block(7 if i%2 else 19,y-1,2,3,6)
            block(12+i%2*4,y,3,1,0)
    elif index == 2:  # Four reading rooms around a crossing
        for x in (4,16):
            for y in (6,16):
                for dy in (0,6):
                    block(x,y+dy,8,1,4)
                block(x if x==4 else x+7,y,1,7,4)
                block(x+3,y+3,2,1,2)
    else:  # Broken concentric rings
        for y in range(2,26):
            for x in range(2,26):
                a,b = abs(x-13.5),abs(y-13.5)
                r = (a*a+b*b)**.5
                if 9.4<r<10.6 and min(a,b)>2 and abs(a-b)>1:
                    grid[y][x] = 5
                if 4.3<r<5.6 and min(a,b)>1:
                    grid[y][x] = 6
    return [''.join(map(str,row)) for row in grid]


def routes(grid, start):
    """One shortest-path field shared by all pursuing enemies."""
    todo = deque([start])
    parent = {start:start}
    while todo:
        x,y = todo.popleft()
        for cell in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
            if cell not in parent and not grid[cell[1],cell[0]]:
                parent[cell] = (x,y)
                todo.append(cell)
    return parent
