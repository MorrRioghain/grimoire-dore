"""Render Vesper Chain from world-space endpoints in either arena camera."""
import math
import pygame


def draw_arcs(surface, arcs, project):
    for i, arc in enumerate(arcs):
        start = project(arc.x0, arc.y0) if i else (surface.get_width()*.22, surface.get_height()*.78)
        end = project(arc.x1, arc.y1)
        if start is None or end is None:
            continue
        a, b = pygame.Vector2(start), pygame.Vector2(end)
        points = [a]
        for step in range(1, 12):
            jitter = math.sin(arc.remaining*74+step*37.5)*12
            points.append(a.lerp(b, step/12) + pygame.Vector2(jitter*.53, jitter))
        points.append(b)
        width = max(2, round(7*arc.remaining/arc.max_life))
        pygame.draw.lines(surface, arc.color, False, points, width)
        pygame.draw.lines(surface, (237,249,255), False, points, 2)
        pygame.draw.circle(surface, arc.color, b, width*2, 2)
