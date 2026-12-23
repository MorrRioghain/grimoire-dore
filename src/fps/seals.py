"""Combat effects shared by both arena renderers."""
import math
import pygame
from src.contracts import EnchantmentType as Enchant
from src.fps.folio import ArenaPage as Page, SPELL_CATALOG


class SealMagic:
    def reset_seals(self):
        self.oath = self.blade_delay = 0.
        self.blades = 0
        self.fields = []

    def visible_foes(self, x, y, radius):
        return [e for e in self.enemies if not e.dead and math.hypot(x-e.x,y-e.y)<=radius
                and self.clear_path(x,y,e.x,e.y)]

    def burst(self, page, x, y, radius, damage, flame=False):
        from src.fps.arena_world import ExplosionBurst
        self.explosions.append(ExplosionBurst(x,y,radius,SPELL_CATALOG[page].accent_color,.44,.44))
        for e in self.visible_foes(x,y,radius):
            self._damage_enemy(e,damage*self.synergy.damage_mult,Enchant.EMBER if flame else Enchant.NONE)

    def cast_seal(self, page, dx, dy):
        from src.fps.arena_world import ExplosionBurst
        x,y = self.player_x,self.player_y
        color = SPELL_CATALOG[page].accent_color
        if page == Page.LUNGE:
            hit = set()
            for i in range(36):
                if self.is_blocked(x+.14*dx,y+.14*dy):
                    break
                x,y = x+.14*dx,y+.14*dy
                if i%8 == 0:
                    self.explosions.append(ExplosionBurst(x,y,1,color,.34,.34))
                for e in self.visible_foes(x,y,1.45):
                    if id(e) not in hit:
                        self._damage_enemy(e,62*self.synergy.damage_mult,Enchant.NONE,"+LUNGE")
                        hit.add(id(e))
            self.player_x,self.player_y = x,y
            self.invuln_timer = max(.32,self.invuln_timer)
            self.screen_flash_color,self.screen_flash_timer = color,.09
        elif page == Page.RIPOSTE:
            self.oath = 1.5
        elif page == Page.BLADES:
            self.blades,self.blade_delay = 5,.35
        elif page == Page.BLOOM:
            for _ in range(50):
                if self.is_blocked(x+.1*dx,y+.1*dy):
                    break
                x,y = x+.1*dx,y+.1*dy
            self.fields.append((page,x,y,1.,7))
        elif page == Page.STAR:
            for e in self.visible_foes(x,y,14):
                self.fields.append((page,e.x,e.y,1.2,1))

    def tick_seals(self, dt):
        from src.fps.arena_world import ArenaProjectile
        self.oath = max(0,self.oath-dt)
        if self.blades:
            self.blade_delay -= dt
            if self.blade_delay <= 0:
                x,y = self.player_x,self.player_y
                foes = self.visible_foes(x,y,14)
                if foes:
                    e = min(foes,key=lambda e: math.hypot(e.x-x,e.y-y))
                    a = math.atan2(e.y-y,e.x-x)
                    self.projectiles.append(ArenaProjectile(x,y,14*math.cos(a),14*math.sin(a),
                        27*self.synergy.damage_mult,.23,1.3,"player",(127,216,255),Page.BLADES,
                        homing=True, z=.32,scale=.82))
                self.blade_delay += .24
                self.blades -= 1
        keep = []
        for page,x,y,t,n in self.fields:
            t -= dt
            if t <= 0:
                if page == Page.STAR:
                    self.burst(page,x,y,2.6,122)
                else:
                    self.burst(page,x,y,4,64 if n==7 else 18)
                n -= 1
                t += .55
            if n:
                keep.append((page,x,y,t,n))
        self.fields = keep


def draw_seals(surface, world, project):
    w,h = surface.get_size()
    if world.oath:
        pygame.draw.arc(surface,(255,128,58),(w//2-60,h//2-60,120,120),0,math.tau*world.oath/1.5,4)
    for i in range(world.blades):
        a = (i-2)*.39
        x,y = w//2+math.sin(a)*155,h//2-math.cos(a)*125
        pygame.draw.polygon(surface,(124,212,255),[(x,y+22),(x-6,y),(x,y-14),(x+6,y)])
        pygame.draw.line(surface,(250,250,255),(x,y-12),(x,y+16),2)
    for page,x,y,t,n in world.fields:
        center = project(x,y)
        if center is None or not world.clear_path(world.player_x,world.player_y,x,y):
            continue
        cx,cy = center
        color = SPELL_CATALOG[page].accent_color
        r = min(92, max(9, 220/max(1,math.hypot(x-world.player_x,y-world.player_y))))
        pygame.draw.ellipse(surface,color,(cx-r,cy+r*.45,2*r,.55*r),2)
        if page == Page.STAR:
            tip = cy+r*.6-360*t*t
            pygame.draw.line(surface,color,(cx,tip-95),(cx,tip),5)
            pygame.draw.circle(surface,(250,229,255),(cx,tip),9)
        else:
            for j in range(8):
                a = math.tau*j/8+t
                pygame.draw.circle(surface,color,(cx+r*.44*math.cos(a),cy+r*.44*math.sin(a)),int(.23*r),2)
