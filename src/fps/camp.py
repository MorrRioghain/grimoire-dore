"""The lantern market, a safe stop between gates."""
import math
import random
import pygame

from src.fps.isaac_items import GEAR
from src.fps.folio import RELIC_TIERS, TIERS
from src.fps.pilgrimage import COST

GOLD = (246,191,94)
IVORY = (254,235,191)
INK = (16,14,24)
CARDS = [pygame.Rect(67+388*i,437,370,153) for i in range(3)]
NEXT = pygame.Rect(442,636,396,52)


def draw_camp(game):
    s, w, t = game.screen, game.world, game.time_s
    rng = random.Random(88)
    def label(text, x, y, font=game._font_md, color=IVORY):
        a = font.render(text, True, color)
        s.blit(a, a.get_rect(center=(x,y)))
    s.fill((11,13,27))
    for r in range(355,0,-5):
        k = 1-r/355
        pygame.draw.circle(s, (15+int(123*k*k),17+int(50*k*k),32+int(18*k)), (640,364),r)
    for _ in range(125):
        pygame.draw.circle(s,(106,100,110),(rng.randrange(1280),rng.randrange(300)),1)
    for side in (-1,1):
        for i in range(10):
            x = 640+side*(145+i*62)
            y = rng.randrange(82,280)
            pygame.draw.polygon(s,(19,20,33),[(x-65,405),(x,y),(x+65,405)])
            pygame.draw.line(s,(37,39,60),(x,y),(x+side*42,405),2)
        x = 640+side*386
        # Two market tents, stitched seams and hooded traders.
        hue = (105,38,42) if side<0 else (37,71,82)
        pygame.draw.polygon(s,hue,[(x-244,404),(x,122),(x+244,404)])
        for i in (-2,-1,0,1,2):
            pygame.draw.line(s,(185,120,70),(x,122),(x+i*119,404),2)
        pygame.draw.polygon(s,INK,[(x-123,404),(x,175),(x+123,404)])
        x -= side*83
        pygame.draw.polygon(s,(43,33,48),[(x-80,402),(x-34,266),(x+34,266),(x+76,402)])
        pygame.draw.circle(s,hue,(x,254),43)
        pygame.draw.ellipse(s,INK,(x-31,232,62,58))
        for dx in (-10,10):
            pygame.draw.ellipse(s,GOLD,(x+dx-2,254,5,10))
        pygame.draw.lines(s,GOLD,False,[(x-32,294),(x,326),(x+32,294)],3)
        pygame.draw.circle(s,GOLD,(x,326),6)
        pygame.draw.line(s,(152,100,59),(x-side*68,394),(x-side*68,234),6)
        pygame.draw.circle(s,GOLD,(x-side*68,228),10)
    pygame.draw.ellipse(s,INK,(-200,360,1680,570))
    for i in range(15):
        a = math.tau*i/15
        pygame.draw.ellipse(s,(83,54,55),(625+90*math.cos(a),371+18*math.sin(a),32,17))
    for i in range(50):
        phase = (t*.83+i*.137)%1
        x = 640+int((1-phase)*rng.uniform(-54,54)+9*math.sin(i+phase*10))
        y = 376-int(phase*rng.randrange(85,165))
        pygame.draw.circle(s,((244,87,28),GOLD,IVORY)[i%3],(x,y),max(1,int(18*(1-phase)**2)))
    label("THE LANTERN MARKET",640,48,game._font_lg,GOLD)
    label(f"Gate {w.layer_index+1} cleared     /     {w.gold} gold     /     [I] Equip & upgrade    [M] Map",640,91)
    label("Mara   /   Curios",337,406)
    label("Oren   /   Relics",943,406)
    for i,rect in enumerate(CARDS):
        item = w.stock[i]
        rarity = RELIC_TIERS[item.id]
        cost = COST[rarity]
        color = TIERS[rarity]
        pygame.draw.rect(s,(31,25,34),rect)
        pygame.draw.rect(s,GOLD if rect.collidepoint(pygame.mouse.get_pos()) else (105,80,60),rect,2)
        spr = game.renderer._item_sprites.get(item.id)
        if spr:
            s.blit(pygame.transform.smoothscale(spr,(46,46)),(rect.x+14,rect.y+10))
        label(item.name,rect.centerx+21,467,game._font_md,color)
        label(item.tagline,rect.centerx,509,game._font_sm)
        offer = "Sold" if i in w.sold else f"[{i+1}]  {cost} gold"
        label(GEAR[item.id][0]+"   /   "+offer,rect.centerx,555,game._font_md,GOLD if cost<=w.gold else (184,141,126))
    label(game.market_msg,640,612,game._font_sm)
    pygame.draw.rect(s,(82,43,29),NEXT)
    pygame.draw.rect(s,GOLD,NEXT,2)
    label(f"[Enter]   Rest and enter stage {w.layer_index+2}",640,662)
