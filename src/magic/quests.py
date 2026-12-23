"""Storyline quests, objective tracking, and Grand Spell/Enchantment rewards."""

from __future__ import annotations

from typing import Any, Optional

from src.contracts import EnchantmentType, Quest, QuestObjective, SpellId


_NPC_QUEST_MAP: dict[str, str] = {
    "archivist_vael": "quest_archivist_tomes",
    "solar_anchorite": "quest_sol_invictus",
    "blind_engraver": "quest_abyssus",
    "the_blind_engraver": "quest_abyssus",
}


class QuestSystem:
    """Tracks storyline quests, progress notifications, and reward unlocking."""

    def __init__(self) -> None:
        self.quests: dict[str, Quest] = self._build_quests()
        self.notifications: list[tuple[str, float]] = []

    @staticmethod
    def _build_quests() -> dict[str, Quest]:
        return {
            "quest_archivist_tomes": Quest(
                id="quest_archivist_tomes",
                title="Pages of the Ash Nave",
                giver="Archivist Vael",
                summary=(
                    "Recover two lost grimoire tomes hidden across the Nave of Ash "
                    "and Sunken Scriptorium to restore the Blink Engraving."
                ),
                objectives=[
                    QuestObjective(
                        id="tome_collected",
                        description="Find lost grimoire tomes",
                        required_count=2,
                    )
                ],
                reward_spell=None,
                reward_enchantment=EnchantmentType.BLINK,
            ),
            "quest_sol_invictus": Quest(
                id="quest_sol_invictus",
                title="The Three Eclipsed Lenses",
                giver="Solar Anchorite",
                summary=(
                    "Collect two Solar Lenses from hidden shrines and vanquish the "
                    "Eclipse Warden atop the Belfry to unseal Sol Invictus."
                ),
                objectives=[
                    QuestObjective(
                        id="solar_lens",
                        description="Collect Solar Lenses from hidden shrines",
                        required_count=2,
                    ),
                    QuestObjective(
                        id="eclipse_warden",
                        description="Defeat the Eclipse Warden",
                        required_count=1,
                    ),
                ],
                reward_spell=SpellId.SUMMON_SUN,
                reward_enchantment=EnchantmentType.AETHER,
            ),
            "quest_abyssus": Quest(
                id="quest_abyssus",
                title="Covenant of the Deep Plate",
                giver="The Blind Engraver",
                summary=(
                    "Recover two Forbidden Plates from the Sunken Scriptorium and "
                    "Abyssal Ossuary, then shatter the Hollow Engraver to summon Abyssus."
                ),
                objectives=[
                    QuestObjective(
                        id="forbidden_plate",
                        description="Recover Forbidden Plates",
                        required_count=2,
                    ),
                    QuestObjective(
                        id="hollow_engraver",
                        description="Defeat the Hollow Engraver",
                        required_count=1,
                    ),
                ],
                reward_spell=SpellId.SUMMON_MONSTROSITY,
                reward_enchantment=EnchantmentType.GRAVITY,
            ),
        }

    def start_quest(self, quest_id: str) -> Optional[Quest]:
        quest = self.quests.get(quest_id)
        if quest is None or quest.completed:
            return quest
        if not quest.active:
            quest.active = True
            self.add_notification(f"Quest Started: {quest.title}")
        return quest

    def record_event(
        self,
        event_type: str,
        target_id: str,
        spell_system: Any = None,
        weapon_system: Any = None,
    ) -> list[str]:
        """Advance matching objectives for an event and auto-complete ready quests."""
        notes: list[str] = []
        norm_target = (target_id or "").strip().lower()

        if event_type == "npc_talked":
            mapped_qid = _NPC_QUEST_MAP.get(norm_target, target_id)
            quest = self.quests.get(mapped_qid)
            if quest is not None and not quest.completed:
                if not quest.active:
                    self.start_quest(quest.id)
                    notes.append(f"Quest Started: {quest.title}")
                if quest.is_ready_to_complete:
                    if self.try_complete_quest(
                        quest.id,
                        spell_system=spell_system,
                        weapon_system=weapon_system,
                    ):
                        notes.append(self._completion_text(quest))
            return notes

        for quest in self.quests.values():
            if quest.completed:
                continue

            progressed = False
            for obj in quest.objectives:
                if obj.completed:
                    continue
                if self._matches_objective(event_type, norm_target, obj):
                    obj.current_count = min(obj.required_count, obj.current_count + 1)
                    progressed = True
                    msg = (
                        f"{quest.title}: {obj.description} "
                        f"({obj.current_count}/{obj.required_count})"
                    )
                    if quest.active:
                        self.add_notification(msg, duration=3.0)
                        notes.append(msg)

            if progressed and quest.active and quest.is_ready_to_complete:
                if self.try_complete_quest(
                    quest.id,
                    spell_system=spell_system,
                    weapon_system=weapon_system,
                ):
                    notes.append(self._completion_text(quest))

        return notes

    @staticmethod
    def _matches_objective(
        event_type: str, norm_target: str, obj: QuestObjective
    ) -> bool:
        obj_id = obj.id.lower()
        if event_type == "tome_collected" and obj_id == "tome_collected":
            return True
        if event_type in ("item_collected", "enemy_killed", "tome_collected"):
            if norm_target == obj_id or norm_target.startswith(obj_id):
                return True
        return False

    @staticmethod
    def _completion_text(quest: Quest) -> str:
        rewards: list[str] = []
        if quest.reward_spell is not None:
            rewards.append(quest.reward_spell.value.replace("_", " ").title())
        if quest.reward_enchantment is not None:
            rewards.append(f"{quest.reward_enchantment.value.title()} Enchantment")
        reward_str = f" — Unlocked: {', '.join(rewards)}" if rewards else ""
        return f"Quest Complete: {quest.title}{reward_str}"

    def try_complete_quest(
        self,
        quest_id: str,
        spell_system: Any = None,
        weapon_system: Any = None,
    ) -> bool:
        quest = self.quests.get(quest_id)
        if quest is None or quest.completed or not quest.is_ready_to_complete:
            return False

        quest.completed = True
        quest.active = False

        if quest.reward_spell is not None and spell_system is not None:
            spell_system.unlock_spell(quest.reward_spell)
        if quest.reward_enchantment is not None and weapon_system is not None:
            weapon_system.unlock_enchantment(quest.reward_enchantment)

        self.add_notification(self._completion_text(quest), duration=4.5)
        return True

    def get_active_quests(self) -> list[Quest]:
        return [q for q in self.quests.values() if q.active and not q.completed]

    def get_completed_quests(self) -> list[Quest]:
        return [q for q in self.quests.values() if q.completed]

    def add_notification(self, text: str, duration: float = 3.5) -> None:
        if duration <= 0.0:
            return
        self.notifications.append((text, duration))

    def update(self, dt: float) -> None:
        updated: list[tuple[str, float]] = []
        for text, remaining in self.notifications:
            rem = remaining - dt
            if rem > 0.0:
                updated.append((text, rem))
        self.notifications = updated
