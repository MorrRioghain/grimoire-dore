"""Interconnected Metroidvania rooms and world graph for Grimoire Doré."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
import pygame

from src.config import PALETTE, TILE_SIZE
from src.contracts import (
    LightSource,
    NPCData,
    RoomPortal,
    SpellId,
    TomePickup,
)
from src.world.enemies import Enemy


@dataclass
class Room:
    id: str
    title: str
    subtitle: str
    bounds: pygame.Rect
    spawn_point: tuple[float, float]
    ambient_darkness: int = 165
    solid_rects: list[pygame.Rect] = field(default_factory=list)
    oneway_rects: list[pygame.Rect] = field(default_factory=list)
    tile_visuals: list[tuple[pygame.Rect, str]] = field(default_factory=list)
    portals: list[RoomPortal] = field(default_factory=list)
    enemies: list[Enemy] = field(default_factory=list)
    tomes: list[TomePickup] = field(default_factory=list)
    npcs: list[NPCData] = field(default_factory=list)
    lights: list[LightSource] = field(default_factory=list)
    props: list[dict] = field(default_factory=list)

    def active_boss(self) -> Optional[Enemy]:
        for enemy in self.enemies:
            if enemy.is_boss and not enemy.dead:
                return enemy
        return None


def _add_solid(room: Room, x: int, y: int, w: int, h: int, tile_kind: str = "stone") -> None:
    rect = pygame.Rect(x, y, w, h)
    room.solid_rects.append(rect)
    room.tile_visuals.append((rect, tile_kind))


def _add_oneway(room: Room, x: int, y: int, w: int, h: int = 18, tile_kind: str = "platform") -> None:
    rect = pygame.Rect(x, y, w, h)
    room.oneway_rects.append(rect)
    room.tile_visuals.append((rect, tile_kind))


def _add_decor(room: Room, x: int, y: int, w: int, h: int, tile_kind: str) -> None:
    room.tile_visuals.append((pygame.Rect(x, y, w, h), tile_kind))


def _add_prop(
    room: Room,
    kind: str,
    x: float,
    y: float,
    anchor: str = "bottom",
    flip: bool = False,
    layer: str = "bg",
) -> None:
    room.props.append(
        {"kind": kind, "x": float(x), "y": float(y), "anchor": anchor, "flip": flip, "layer": layer}
    )


def _build_nave_of_ash() -> Room:
    w, h = 2304, 960
    room = Room(
        id="nave_of_ash",
        title="Nave of Ash",
        subtitle="Cathedral of the First Etching",
        bounds=pygame.Rect(0, 0, w, h),
        spawn_point=(220.0, 740.0),
        ambient_darkness=148,
    )

    # Perimeter walls, floor, ceiling
    _add_solid(room, 0, h - 96, w, 96, "stone")
    _add_solid(room, 0, 0, w, 48, "stone")
    _add_solid(room, 0, 0, 48, h, "stone")
    _add_solid(room, w - 48, 0, 48, h, "stone")

    # Gothic pillars (decorative depth)
    for px in (360, 780, 1220, 1660, 2020):
        _add_decor(room, px, 220, 44, h - 316, "pillar")

    # Central sanctuary dais & altar
    _add_solid(room, 540, 790, 240, 74, "stone")
    _add_decor(room, 628, 742, 64, 48, "altar")

    # Stepped choir balconies (designed for jump / glyph-dash / air-sigil verticality)
    _add_oneway(room, 320, 670, 190)
    _add_oneway(room, 580, 560, 220)
    _add_oneway(room, 900, 650, 240)
    _add_oneway(room, 1180, 530, 220)
    _add_oneway(room, 1490, 630, 230)
    _add_oneway(room, 1790, 520, 210)

    # High transept ledge holding Gale Sigil tome (reachable via air-sigil / wall-kick)
    _add_solid(room, 960, 355, 290, 32, "stone")
    _add_oneway(room, 760, 430, 150)

    # Upper-left Belfry vestibule
    _add_solid(room, 48, 360, 280, 32, "stone")
    _add_oneway(room, 390, 460, 160)

    # NPC: Archivist Vael
    room.npcs.append(
        NPCData(
            id="archivist_vael",
            name="Archivist Vael",
            title="Keeper of the Ash Nave",
            room_id="nave_of_ash",
            x=440.0,
            y=864.0,
            dialogue_intro=[
                "Ah, an apprentice of the Pointed Brim... The cathedral's plates are cracking.",
                "Seek two lost spell tomes across the Nave and Scriptorium, and I shall etch the Blink glyph upon your steel.",
                "Remember: press C in mid-air to ink a temporary Air Sigil beneath your boots!",
            ],
            dialogue_active=[
                "One tome rests high upon the Nave's upper arch; another lies drowned in the Sunken Scriptorium to the east.",
                "Use Shift to Glyph-Dash and C to conjure an Air Sigil platform.",
            ],
            dialogue_complete=[
                "Magnificent penmanship. Your blade now carries the Blink sigil—strike through shadow as ink through vellum.",
            ],
            quest_id="quest_archivist_tomes",
        )
    )

    # Tome: Gale Sigil on high ledge
    room.tomes.append(
        TomePickup(
            id="tome_gale_sigil",
            title="Folio of the Gale Sigil",
            spell_id=SpellId.GALE_SIGIL,
            enchantment=None,
            quest_item=None,
            room_id="nave_of_ash",
            x=1095.0,
            y=318.0,
            lore_snippet="Etched with swirling burin spirals; summons an updraft that lifts both cloak and foe.",
        )
    )

    # Enemies
    room.enemies.extend(
        [
            Enemy("ink_wraith", 1040.0, 680.0),
            Enemy("censer_knight", 1560.0, 790.0),
            Enemy("ink_wraith", 1840.0, 460.0),
        ]
    )

    # Portals
    room.portals.extend(
        [
            RoomPortal(
                rect=pygame.Rect(w - 112, h - 220, 64, 124),
                target_room="sunken_scriptorium",
                spawn_x=150.0,
                spawn_y=790.0,
                label="Sunken Scriptorium ->",
            ),
            RoomPortal(
                rect=pygame.Rect(58, 236, 64, 124),
                target_room="belfry_of_eclipses",
                spawn_x=220.0,
                spawn_y=1410.0,
                label="<- Belfry of Eclipses",
            ),
        ]
    )

    # Warm cathedral chiaroscuro lights
    room.lights.extend(
        [
            LightSource(260.0, 740.0, 260.0, PALETTE["solar_gold"], 0.85, 0.08),
            LightSource(660.0, 720.0, 310.0, PALETTE["solar_white"], 0.92, 0.05),
            LightSource(1100.0, 315.0, 220.0, PALETTE["glyph_silver"], 0.85, 0.06),
            LightSource(1620.0, 760.0, 260.0, PALETTE["solar_gold"], 0.80, 0.09),
            LightSource(2160.0, 760.0, 220.0, PALETTE["glyph_silver"], 0.78, 0.05),
            LightSource(130.0, 290.0, 230.0, PALETTE["solar_gold"], 0.82, 0.07),
        ]
    )

    # Curated Gustave Dore / Trench Crusade architectural props
    floor_y = h - 96
    _add_prop(room, "candelabra", 150, floor_y)
    _add_prop(room, "ossuary_alcove", 295, floor_y)
    _add_prop(room, "candelabra", 510, floor_y)
    _add_prop(room, "candelabra", 812, floor_y)
    _add_prop(room, "iron_gate", 980, floor_y)
    _add_prop(room, "rubble", 1140, floor_y)
    _add_prop(room, "ossuary_alcove", 1360, floor_y, flip=True)
    _add_prop(room, "candelabra", 1510, floor_y)
    _add_prop(room, "iron_gate", 1760, floor_y)
    _add_prop(room, "rubble", 1920, floor_y, flip=True)
    _add_prop(room, "candelabra", 2100, floor_y)
    for bx in (260, 660, 1080, 1480, 1880):
        _add_prop(room, "banner", bx, 48, anchor="top")
    return room


def _build_sunken_scriptorium() -> Room:
    w, h = 2208, 1008
    room = Room(
        id="sunken_scriptorium",
        title="Sunken Scriptorium",
        subtitle="Flooded Stacks of the Ink Sea",
        bounds=pygame.Rect(0, 0, w, h),
        spawn_point=(150.0, 790.0),
        ambient_darkness=168,
    )

    # Perimeter
    _add_solid(room, 0, h - 96, w, 96, "stone")
    _add_solid(room, 0, 0, w, 48, "stone")
    _add_solid(room, 0, 0, 48, h, "stone")
    _add_solid(room, w - 48, 0, 48, h, "stone")

    # Tall library pillars
    for px in (420, 880, 1340, 1800):
        _add_decor(room, px, 180, 40, h - 276, "pillar")

    # Sunken ink-vault dividers (wall-kick friendly columns)
    _add_solid(room, 620, 680, 48, 232, "stone")
    _add_solid(room, 1120, 600, 48, 312, "stone")
    _add_solid(room, 1560, 660, 48, 252, "stone")

    # Library mezzanine shelves
    _add_oneway(room, 260, 740, 240)
    _add_oneway(room, 440, 590, 240)
    _add_oneway(room, 730, 660, 260)
    _add_oneway(room, 820, 460, 240)
    _add_oneway(room, 1210, 560, 250)
    _add_oneway(room, 1320, 380, 220)
    _add_oneway(room, 1660, 620, 240)
    _add_oneway(room, 1740, 430, 260)

    # Hidden upper shrine for Solar Lens #1
    _add_solid(room, 1760, 280, 240, 28, "stone")
    _add_decor(room, 1852, 232, 56, 48, "altar")

    # NPC: The Blind Engraver
    room.npcs.append(
        NPCData(
            id="blind_engraver",
            name="The Blind Engraver",
            title="Scribe of the Deep Plate",
            room_id="sunken_scriptorium",
            x=340.0,
            y=912.0,
            dialogue_intro=[
                "Hush... listen to the burin scratching beneath the ink tide.",
                "Bring me the two Forbidden Plates—one sealed in these flooded stacks, one in the Abyssal Ossuary—and silence the Hollow Engraver.",
                "Do so, and I shall unseal Abyssus, Leviathan of the Deep Plate, for your grimoire.",
            ],
            dialogue_active=[
                "Two Forbidden Plates and the Hollow Engraver's defeat. The crypt door lies to the far east.",
            ],
            dialogue_complete=[
                "The Deep Plate trembles! Abyssus answers your quill, and Gravity bends to your blade.",
            ],
            quest_id="quest_abyssus",
        )
    )

    # Pickups: Iron Bramble tome, Solar Lens #1, Forbidden Plate #1
    room.tomes.extend(
        [
            TomePickup(
                id="tome_iron_bramble",
                title="Codex of Iron Bramble",
                spell_id=SpellId.IRON_BRAMBLE,
                enchantment=None,
                quest_item=None,
                room_id="sunken_scriptorium",
                x=930.0,
                y=420.0,
                lore_snippet="Crosshatched briars of wrought iron that burst along stone floors.",
            ),
            TomePickup(
                id="item_solar_lens_1",
                title="Eclipsed Solar Lens I",
                spell_id=None,
                enchantment=None,
                quest_item="solar_lens",
                room_id="sunken_scriptorium",
                x=1880.0,
                y=240.0,
                lore_snippet="A smoked-quartz lens cut to focus starlight into a miniature sun.",
            ),
            TomePickup(
                id="item_forbidden_plate_1",
                title="Forbidden Copperplate I",
                spell_id=None,
                enchantment=None,
                quest_item="forbidden_plate",
                room_id="sunken_scriptorium",
                x=1425.0,
                y=340.0,
                lore_snippet="Acid-bitten copper depicting a tentacled leviathan coiled beneath the world.",
            ),
        ]
    )

    # Enemies
    room.enemies.extend(
        [
            Enemy("ink_wraith", 840.0, 580.0),
            Enemy("gargoyle", 1280.0, 420.0),
            Enemy("censer_knight", 1720.0, 840.0),
        ]
    )

    # Portals
    room.portals.extend(
        [
            RoomPortal(
                rect=pygame.Rect(58, h - 220, 64, 124),
                target_room="nave_of_ash",
                spawn_x=2110.0,
                spawn_y=790.0,
                label="<- Nave of Ash",
            ),
            RoomPortal(
                rect=pygame.Rect(w - 112, h - 220, 64, 124),
                target_room="abyssal_ossuary",
                spawn_x=130.0,
                spawn_y=790.0,
                label="Abyssal Ossuary ->",
            ),
        ]
    )

    room.lights.extend(
        [
            LightSource(340.0, 820.0, 250.0, PALETTE["abyss_violet"], 0.82, 0.06),
            LightSource(930.0, 420.0, 220.0, PALETTE["glyph_silver"], 0.84, 0.05),
            LightSource(1425.0, 340.0, 230.0, PALETTE["abyss_crimson"], 0.85, 0.08),
            LightSource(1880.0, 240.0, 260.0, PALETTE["solar_gold"], 0.92, 0.05),
            LightSource(2080.0, 810.0, 220.0, PALETTE["abyss_crimson"], 0.78, 0.07),
        ]
    )

    # Scriptorium chained grimoire bookshelves, archive candelabras, and iron gates
    floor_y = h - 96
    for sx in (230, 500, 790, 1010, 1270, 1470, 1690, 1930):
        _add_prop(room, "bookshelf", sx, floor_y, flip=(sx % 40 == 0))
    for cx in (360, 910, 1380, 1820):
        _add_prop(room, "candelabra", cx, floor_y)
    _add_prop(room, "iron_gate", 1640, floor_y)
    _add_prop(room, "rubble", 710, floor_y)
    for bx in (420, 1140, 1780):
        _add_prop(room, "banner", bx, 48, anchor="top")
    return room


def _build_belfry_of_eclipses() -> Room:
    w, h = 1680, 1584
    room = Room(
        id="belfry_of_eclipses",
        title="Belfry of Eclipses",
        subtitle="Spire of the Blinded Sun",
        bounds=pygame.Rect(0, 0, w, h),
        spawn_point=(220.0, 1410.0),
        ambient_darkness=155,
    )

    # Perimeter
    _add_solid(room, 0, h - 96, w, 96, "stone")
    _add_solid(room, 0, 0, w, 48, "stone")
    _add_solid(room, 0, 0, 48, h, "stone")
    _add_solid(room, w - 48, 0, 48, h, "stone")

    # Vertical chimney walls for wall-kicking & air-sigils
    _add_solid(room, 460, 960, 48, 360, "stone")
    _add_solid(room, 1140, 840, 48, 420, "stone")

    # Ascending platforms up the bell tower
    _add_oneway(room, 160, 1340, 220)
    _add_oneway(room, 540, 1230, 220)
    _add_oneway(room, 840, 1120, 220)
    _add_oneway(room, 560, 1000, 210)
    _add_oneway(room, 220, 900, 220)
    _add_oneway(room, 540, 790, 240)
    _add_oneway(room, 920, 710, 240)
    _add_oneway(room, 1260, 620, 240)

    # Upper boss sanctuary floor (full arena at y = 500)
    _add_solid(room, 180, 500, 1320, 36, "stone")
    _add_oneway(room, 320, 360, 210)
    _add_oneway(room, 1150, 360, 210)
    _add_decor(room, 810, 452, 60, 48, "altar")

    # NPC: Solar Anchorite
    room.npcs.append(
        NPCData(
            id="solar_anchorite",
            name="Solar Anchorite",
            title="Watcher of the Three Lenses",
            room_id="belfry_of_eclipses",
            x=340.0,
            y=1488.0,
            dialogue_intro=[
                "The Sun was blotted from the sky by an iron engraving plate.",
                "Gather the two Eclipsed Solar Lenses and vanquish the Eclipse Warden atop this belfry.",
                "Then I shall teach you Sol Invictus—to call down a living miniature Sun!",
            ],
            dialogue_active=[
                "One Solar Lens glints in the Sunken Scriptorium's high shrine; the second rests on this tower's eastern ledge, below the Warden.",
            ],
            dialogue_complete=[
                "Behold the golden plate! Sol Invictus burns in your grimoire, and Aether sings in your strikes.",
            ],
            quest_id="quest_sol_invictus",
        )
    )

    # Pickups: Aegis Halo tome & Solar Lens #2
    room.tomes.extend(
        [
            TomePickup(
                id="tome_aegis_halo",
                title="Hymnal of the Aegis Halo",
                spell_id=SpellId.AEGIS_HALO,
                enchantment=None,
                quest_item=None,
                room_id="belfry_of_eclipses",
                x=310.0,
                y=860.0,
                lore_snippet="Orbiting rings of silver filigree that parry darkness and sear encroaching foes.",
            ),
            TomePickup(
                id="item_solar_lens_2",
                title="Eclipsed Solar Lens II",
                spell_id=None,
                enchantment=None,
                quest_item="solar_lens",
                room_id="belfry_of_eclipses",
                x=1380.0,
                y=580.0,
                lore_snippet="Warm to the touch; its concentric grooves mirror the belfry's bronze bells.",
            ),
        ]
    )

    # Enemies & Boss
    room.enemies.extend(
        [
            Enemy("gargoyle", 780.0, 1020.0),
            Enemy("gargoyle", 980.0, 620.0),
            Enemy("eclipse_warden", 840.0, 340.0),
        ]
    )

    # Portal back to Nave of Ash
    room.portals.append(
        RoomPortal(
            rect=pygame.Rect(58, h - 220, 64, 124),
            target_room="nave_of_ash",
            spawn_x=170.0,
            spawn_y=290.0,
            label="<- Nave of Ash",
        )
    )

    room.lights.extend(
        [
            LightSource(340.0, 1400.0, 260.0, PALETTE["solar_gold"], 0.85, 0.06),
            LightSource(310.0, 860.0, 220.0, PALETTE["glyph_silver"], 0.82, 0.05),
            LightSource(1380.0, 580.0, 250.0, PALETTE["solar_gold"], 0.90, 0.06),
            LightSource(840.0, 340.0, 380.0, PALETTE["solar_white"], 0.95, 0.07),
        ]
    )

    # Belfry colossal suspended bronze eclipse bells, banners, and arena candelabras
    floor_y = h - 96
    _add_prop(room, "candelabra", 260, floor_y)
    _add_prop(room, "iron_gate", 460, floor_y)
    _add_prop(room, "rubble", 680, floor_y)
    _add_prop(room, "candelabra", 940, floor_y)
    _add_prop(room, "ossuary_alcove", 1180, floor_y)
    _add_prop(room, "bell", 540, 48, anchor="top")
    _add_prop(room, "bell", 1120, 48, anchor="top")
    _add_prop(room, "bell", 840, 620, anchor="top")
    for bx in (320, 840, 1360):
        _add_prop(room, "banner", bx, 48, anchor="top")
    return room


def _build_abyssal_ossuary() -> Room:
    w, h = 2112, 960
    room = Room(
        id="abyssal_ossuary",
        title="Abyssal Ossuary",
        subtitle="Crypt of the Hollow Burin",
        bounds=pygame.Rect(0, 0, w, h),
        spawn_point=(130.0, 790.0),
        ambient_darkness=182,
    )

    # Perimeter
    _add_solid(room, 0, h - 96, w, 96, "stone")
    _add_solid(room, 0, 0, w, 48, "stone")
    _add_solid(room, 0, 0, 48, h, "stone")
    _add_solid(room, w - 48, 0, 48, h, "stone")

    # Bone-carved pillars
    for px in (360, 740, 1140, 1580, 1920):
        _add_decor(room, px, 200, 44, h - 296, "pillar")

    # Crypt ledges & boss arena platforms
    _add_oneway(room, 280, 710, 220)
    _add_oneway(room, 540, 580, 220)
    _add_solid(room, 480, 410, 240, 28, "stone")
    _add_decor(room, 572, 362, 56, 48, "altar")

    # Boss arena flanking ledges
    _add_oneway(room, 1020, 680, 210)
    _add_oneway(room, 1480, 680, 210)
    _add_oneway(room, 1240, 540, 220)

    # Pickup: Forbidden Plate #2
    room.tomes.append(
        TomePickup(
            id="item_forbidden_plate_2",
            title="Forbidden Copperplate II",
            spell_id=None,
            enchantment=None,
            quest_item="forbidden_plate",
            room_id="abyssal_ossuary",
            x=600.0,
            y=370.0,
            lore_snippet="The final etched seal—its ink weeps upward toward the ceiling vault.",
        )
    )

    # Enemies & Boss
    room.enemies.extend(
        [
            Enemy("censer_knight", 620.0, 790.0),
            Enemy("ink_wraith", 840.0, 520.0),
            Enemy("hollow_engraver", 1420.0, 760.0),
        ]
    )

    # Portal back to Sunken Scriptorium
    room.portals.append(
        RoomPortal(
            rect=pygame.Rect(58, h - 220, 64, 124),
            target_room="sunken_scriptorium",
            spawn_x=2010.0,
            spawn_y=840.0,
            label="<- Sunken Scriptorium",
        )
    )

    room.lights.extend(
        [
            LightSource(180.0, 780.0, 240.0, PALETTE["abyss_violet"], 0.80, 0.06),
            LightSource(600.0, 370.0, 250.0, PALETTE["abyss_crimson"], 0.90, 0.08),
            LightSource(1350.0, 740.0, 360.0, PALETTE["abyss_crimson"], 0.92, 0.09),
            LightSource(1350.0, 520.0, 240.0, PALETTE["abyss_violet"], 0.78, 0.07),
        ]
    )

    # Abyssal Ossuary skull alcoves, spiked iron gates, candelabras, and crypt banners
    floor_y = h - 96
    for ox in (260, 640, 960, 1320, 1680):
        _add_prop(room, "ossuary_alcove", ox, floor_y, flip=(ox % 80 == 0))
    for gx in (450, 1140, 1840):
        _add_prop(room, "iron_gate", gx, floor_y)
    for cx in (190, 820, 1220, 1560, 1960):
        _add_prop(room, "candelabra", cx, floor_y)
    _add_prop(room, "rubble", 1040, floor_y)
    _add_prop(room, "rubble", 1480, floor_y, flip=True)
    for bx in (360, 920, 1440, 1820):
        _add_prop(room, "banner", bx, 48, anchor="top")
    return room


class World:
    """Manages all 4 interconnected Metroidvania rooms and transitions."""

    def __init__(self) -> None:
        self.rooms: dict[str, Room] = {
            "nave_of_ash": _build_nave_of_ash(),
            "sunken_scriptorium": _build_sunken_scriptorium(),
            "belfry_of_eclipses": _build_belfry_of_eclipses(),
            "abyssal_ossuary": _build_abyssal_ossuary(),
        }
        self.current_room_id: str = "nave_of_ash"
        self.visited_rooms: set[str] = {"nave_of_ash"}
        self.portal_cooldown: float = 0.0

    @property
    def current_room(self) -> Room:
        return self.rooms[self.current_room_id]

    def get_room(self, room_id: str) -> Room:
        return self.rooms[room_id]

    def update(self, dt: float) -> None:
        if self.portal_cooldown > 0.0:
            self.portal_cooldown = max(0.0, self.portal_cooldown - dt)

    def change_room(
        self,
        room_id: str,
        spawn_x: Optional[float] = None,
        spawn_y: Optional[float] = None,
    ) -> tuple[float, float]:
        if room_id not in self.rooms:
            raise KeyError(f"Unknown room_id: {room_id}")
        self.current_room_id = room_id
        self.visited_rooms.add(room_id)
        self.portal_cooldown = 0.55
        room = self.rooms[room_id]
        sx = room.spawn_point[0] if spawn_x is None else spawn_x
        sy = room.spawn_point[1] if spawn_y is None else spawn_y
        return (sx, sy)

    def check_portals(self, player_rect: pygame.Rect) -> Optional[RoomPortal]:
        if self.portal_cooldown > 0.0:
            return None
        for portal in self.current_room.portals:
            if player_rect.colliderect(portal.rect):
                return portal
        return None

    def find_nearby_npc(
        self, player_rect: pygame.Rect, radius: float = 92.0
    ) -> Optional[NPCData]:
        px, py = player_rect.centerx, player_rect.centery
        best: Optional[NPCData] = None
        best_d = radius
        for npc in self.current_room.npcs:
            d = ((npc.x - px) ** 2 + (npc.y - py) ** 2) ** 0.5
            if d <= best_d:
                best = npc
                best_d = d
        return best

    def collect_nearby_tomes(self, player_rect: pygame.Rect) -> list[TomePickup]:
        collected: list[TomePickup] = []
        pickup_box = player_rect.inflate(24, 24)
        for tome in self.current_room.tomes:
            if tome.collected:
                continue
            tome_rect = pygame.Rect(int(tome.x - 16), int(tome.y - 16), 32, 32)
            if pickup_box.colliderect(tome_rect):
                tome.collected = True
                collected.append(tome)
        return collected

    def all_tomes(self) -> list[TomePickup]:
        result: list[TomePickup] = []
        for room in self.rooms.values():
            result.extend(room.tomes)
        return result

    def all_bosses(self) -> list[Enemy]:
        result: list[Enemy] = []
        for room in self.rooms.values():
            for enemy in room.enemies:
                if enemy.is_boss:
                    result.append(enemy)
        return result
