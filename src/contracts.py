"""Shared data contracts & interfaces across engine, gameplay, magic, world, and UI."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Optional
import pygame


class WeaponType(str, Enum):
    DAGGER = "dagger"
    GREATSWORD = "greatsword"


class EnchantmentType(str, Enum):
    NONE = "none"
    EMBER = "ember"
    BLINK = "blink"
    GRAVITY = "gravity"
    AETHER = "aether"


class SpellId(str, Enum):
    LUMINOUS_QUILL = "luminous_quill"
    GALE_SIGIL = "gale_sigil"
    IRON_BRAMBLE = "iron_bramble"
    AEGIS_HALO = "aegis_halo"
    SUMMON_SUN = "summon_sun"
    SUMMON_MONSTROSITY = "summon_monstrosity"


class SpellTier(str, Enum):
    CANTRIP = "cantrip"
    ARCANE = "arcane"
    GRAND_FORBIDDEN = "grand_forbidden"


@dataclass
class LightSource:
    x: float
    y: float
    radius: float
    color: tuple[int, int, int] = (242, 234, 216)
    intensity: float = 0.85
    flicker: float = 0.0


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    size: float
    color: tuple[int, int, int]
    kind: str = "ink"  # "ink", "spark", "glyph", "ember", "ash", "solar", "abyss"
    gravity: float = 0.0
    angle: float = 0.0
    spin: float = 0.0


@dataclass
class AirSigilPlatform:
    rect: pygame.Rect
    remaining: float
    max_duration: float
    glyph_seed: int = 0


@dataclass
class Hitbox:
    rect: pygame.Rect
    damage: float
    knockback_x: float
    knockback_y: float
    source: str  # "player" or "enemy"
    enchantment: EnchantmentType = EnchantmentType.NONE
    spell_id: Optional[SpellId] = None
    remaining: float = 0.12
    hit_ids: set[int] = field(default_factory=set)
    piercing: bool = False
    is_crit: bool = False


@dataclass
class SpellProjectile:
    x: float
    y: float
    vx: float
    vy: float
    radius: float
    damage: float
    spell_id: SpellId
    remaining: float
    max_life: float
    source: str = "player"
    piercing: bool = False
    hit_ids: set[int] = field(default_factory=set)
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class SpellDefinition:
    id: SpellId
    name: str
    tier: SpellTier
    mana_cost: float
    cooldown: float
    description: str
    lore: str
    accent_color: tuple[int, int, int]
    quest_required: Optional[str] = None


@dataclass
class TomePickup:
    id: str
    title: str
    spell_id: Optional[SpellId]
    enchantment: Optional[EnchantmentType]
    quest_item: Optional[str]
    room_id: str
    x: float
    y: float
    lore_snippet: str
    collected: bool = False


@dataclass
class QuestObjective:
    id: str
    description: str
    required_count: int = 1
    current_count: int = 0

    @property
    def completed(self) -> bool:
        return self.current_count >= self.required_count


@dataclass
class Quest:
    id: str
    title: str
    giver: str
    summary: str
    objectives: list[QuestObjective]
    reward_spell: Optional[SpellId] = None
    reward_enchantment: Optional[EnchantmentType] = None
    active: bool = False
    completed: bool = False

    @property
    def is_ready_to_complete(self) -> bool:
        return all(o.completed for o in self.objectives)


@dataclass
class NPCData:
    id: str
    name: str
    title: str
    room_id: str
    x: float
    y: float
    dialogue_intro: list[str]
    dialogue_active: list[str]
    dialogue_complete: list[str]
    quest_id: Optional[str] = None
    talked: bool = False


@dataclass
class RoomPortal:
    rect: pygame.Rect
    target_room: str
    spawn_x: float
    spawn_y: float
    label: str = ""
