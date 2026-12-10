"""Small, deterministic, rules-grounded Cardcade Engine 0.7 foundation.

This module deliberately implements only the rules surface it can represent honestly.  It is
separate from the preserved Engine 0.1--0.6 heuristic simulator.
"""

from __future__ import annotations

import random
import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from enum import Enum
from hashlib import sha256
from itertools import permutations
from pathlib import Path
from typing import Literal, Protocol

from tmnt_design_studio.aura07 import AuraMixin
from tmnt_design_studio.card_data import CardDataCatalog
from tmnt_design_studio.card_interpreter07 import (
    ActivatedAbilityProgram,
    ActivatedEffectKind,
    CardInterpreter,
    CastKind,
    DamageTargetKind,
    DiscardDrawProgram,
    HandBottomDrawProgram,
    ScryProgram,
    SneakProgram,
    StrikeApplicability,
    StrikeKeyword,
    TokenCreationProgram,
    TokenDefinition,
)
from tmnt_design_studio.conformance07 import (
    AuthoritativeOpportunityContext,
    ConformanceStopRecord,
    OpportunityWitness,
    SemanticOccurrence,
    fragment_digest,
    opportunity_context_key,
    semantic_key,
)
from tmnt_design_studio.food_search07 import FoodSearchMixin
from tmnt_design_studio.jury_rig07 import JuryRigMixin
from tmnt_design_studio.krang_refill07 import KrangRefillMixin
from tmnt_design_studio.mana_ledger07 import (
    FloatingManaLedger,
    ManaPaymentPlan,
    ManaSpendingContext,
    PaymentAllocation,
)
from tmnt_design_studio.mill_three07 import MillThreeMixin
from tmnt_design_studio.pilot_input_v2 import (
    DiscardDrawViewV2,
    GameViewV2,
    HandBottomDrawViewV2,
    PriorityViewV2,
    ScryViewV2,
    decision_context,
    describe_card,
    pilot_view,
    priority_view,
)
from tmnt_design_studio.vigilante07 import VigilanteMixin

ENGINE_VERSION = "cardcade-0.9.0-alpha.1"

Zone = Literal["library", "hand", "stack", "battlefield", "graveyard", "exile", "former"]


class TurnStep(Enum):
    SETUP = "setup"
    UNTAP = "untap"
    UPKEEP = "upkeep"
    DRAW = "draw"
    PRECOMBAT_MAIN = "precombat_main"
    BEGINNING_OF_COMBAT = "beginning_of_combat"
    DECLARE_ATTACKERS = "declare_attackers"
    DECLARE_BLOCKERS = "declare_blockers"
    COMBAT_DAMAGE = "combat_damage"
    END_OF_COMBAT = "end_of_combat"
    POSTCOMBAT_MAIN = "postcombat_main"
    END_STEP = "end_step"
    CLEANUP = "cleanup"


class TurnPhase(Enum):
    SETUP = "setup"
    BEGINNING = "beginning"
    PRECOMBAT_MAIN = "precombat_main"
    COMBAT = "combat"
    POSTCOMBAT_MAIN = "postcombat_main"
    ENDING = "ending"


class CombatDamageStepKind(Enum):
    NONE = "none"
    FIRST_STRIKE = "first_strike"
    REGULAR = "regular"
    COMPLETE = "complete"


STEP_PHASE = {
    TurnStep.SETUP: TurnPhase.SETUP,
    TurnStep.UNTAP: TurnPhase.BEGINNING,
    TurnStep.UPKEEP: TurnPhase.BEGINNING,
    TurnStep.DRAW: TurnPhase.BEGINNING,
    TurnStep.PRECOMBAT_MAIN: TurnPhase.PRECOMBAT_MAIN,
    TurnStep.BEGINNING_OF_COMBAT: TurnPhase.COMBAT,
    TurnStep.DECLARE_ATTACKERS: TurnPhase.COMBAT,
    TurnStep.DECLARE_BLOCKERS: TurnPhase.COMBAT,
    TurnStep.COMBAT_DAMAGE: TurnPhase.COMBAT,
    TurnStep.END_OF_COMBAT: TurnPhase.COMBAT,
    TurnStep.POSTCOMBAT_MAIN: TurnPhase.POSTCOMBAT_MAIN,
    TurnStep.END_STEP: TurnPhase.ENDING,
    TurnStep.CLEANUP: TurnPhase.ENDING,
}


def phase_for_step(step: TurnStep | str) -> str:
    """Return the engine's canonical phase for one authenticated turn step."""
    resolved = step if isinstance(step, TurnStep) else TurnStep(step)
    return STEP_PHASE[resolved].value


NEXT_STEP = {
    TurnStep.SETUP: TurnStep.UNTAP,
    TurnStep.UNTAP: TurnStep.UPKEEP,
    TurnStep.UPKEEP: TurnStep.DRAW,
    TurnStep.DRAW: TurnStep.PRECOMBAT_MAIN,
    TurnStep.PRECOMBAT_MAIN: TurnStep.BEGINNING_OF_COMBAT,
    TurnStep.BEGINNING_OF_COMBAT: TurnStep.DECLARE_ATTACKERS,
    TurnStep.DECLARE_ATTACKERS: TurnStep.DECLARE_BLOCKERS,
    TurnStep.DECLARE_BLOCKERS: TurnStep.COMBAT_DAMAGE,
    TurnStep.COMBAT_DAMAGE: TurnStep.END_OF_COMBAT,
    TurnStep.END_OF_COMBAT: TurnStep.POSTCOMBAT_MAIN,
    TurnStep.POSTCOMBAT_MAIN: TurnStep.END_STEP,
    TurnStep.END_STEP: TurnStep.CLEANUP,
    TurnStep.CLEANUP: TurnStep.UNTAP,
}


class ActionKind(Enum):
    PLAY_LAND = "play_land"
    CAST = "cast"
    ACTIVATE_ABILITY = "activate_ability"
    PASS_PRIORITY = "pass_priority"
    DECLARE_ATTACKERS = "declare_attackers"
    DECLARE_BLOCKERS = "declare_blockers"
    PASS = "pass"


@dataclass(frozen=True)
class ActionOption:
    """Immutable, identity-only input a pilot may select but never execute itself."""

    kind: ActionKind
    player_index: int
    object_id: str | None = None
    target_id: str | None = None
    cost_object_id: str | None = None
    oracle_fragment: str | None = None
    attacker_ids: tuple[str, ...] = ()
    blocks: tuple[tuple[str, str], ...] = ()
    priority_epoch: int | None = None
    choice_ids: tuple[str, ...] = ()
    mana_followups: tuple[str, ...] = ()
    uses_restricted_mana: bool = False
    restricted_mana_ability: bool = False


@dataclass(frozen=True)
class PriorityState:
    """Authoritative bounded 1v1 priority window, with or without a Stack object."""

    epoch: int
    player_index: int
    consecutive_passes: tuple[int, ...] = ()
    resolution_pending: bool = False


@dataclass(frozen=True)
class ManaRequirement:
    """The represented total mana cost after construction, before payment."""

    generic: int
    colored: tuple[str, ...]

    @property
    def total(self) -> int:
        return self.generic + len(self.colored)


@dataclass(frozen=True)
class PaymentPlan:
    """An immutable proposed payment using authoritative mana-source runtime IDs."""

    player_index: int
    card_object_id: str
    requirement: ManaRequirement
    source_ids: tuple[str, ...]
    floating_colors: tuple[str, ...] = ()
    mana_payment: ManaPaymentPlan | None = None


@dataclass(frozen=True)
class SpellPaymentEvidence:
    """Authenticated bridge from exact payment lots to an actual cast event."""

    payment_id: str
    card_object_id: str
    spell_object_id: str
    spell_event_id: str
    controller: int
    card_oracle_id: str
    card_type_line: str
    spending_context: ManaSpendingContext
    requirement: ManaRequirement
    land_source_ids: tuple[str, ...]
    mana_allocations: tuple[PaymentAllocation, ...]


@dataclass(frozen=True)
class SneakPaymentPlan:
    """A proposed fixed Sneak payment using only authoritative runtime IDs."""

    player_index: int
    card_object_id: str
    returned_attacker_id: str
    requirement: ManaRequirement
    mana_source_ids: tuple[str, ...]
    defending_player: int
    oracle_fragment: str


@dataclass(frozen=True)
class SneakEvidence:
    """Immutable announcement-through-resolution evidence for one Sneak spell."""

    card_name: str
    hand_object_id: str
    controller: int
    turn: int
    step: str
    oracle_fragment: str
    mana_requirement: ManaRequirement
    mana_source_ids: tuple[str, ...]
    returned_attacker_id: str
    returned_hand_id: str
    defending_player: int
    stack_object_id: str
    priority_epoch: int
    resolved_object_id: str | None = None
    entered_tapped: bool | None = None
    entered_attacking: bool | None = None


@dataclass(frozen=True)
class ActivationPaymentPlan:
    """A proposed bounded activation payment using authoritative IDs."""

    player_index: int
    source_id: str
    oracle_fragment: str
    requirement: ManaRequirement
    mana_source_ids: tuple[str, ...]
    tap_source: bool
    sacrifice_source: bool
    counter_target_id: str | None = None
    payment_id: str = ""
    mana_payment: ManaPaymentPlan | None = None


@dataclass(frozen=True)
class ActivationEvidence:
    """Immutable evidence for one announced and resolved activated ability."""

    stack_object_id: str
    source_id: str
    controller: int
    oracle_fragment: str
    mana_source_ids: tuple[str, ...]
    tap_source: bool
    resolved: bool
    cost_target_id: str | None = None
    payment_id: str | None = None
    mana_requirement: ManaRequirement | None = None
    mana_allocations: tuple[PaymentAllocation, ...] = ()


@dataclass(frozen=True)
class FoodActivationEvidence:
    """Immutable announcement-through-resolution evidence for canonical Food use."""

    source_id: str
    source_name: str
    source_type_line: str
    source_owner: int
    controller: int
    source_was_token: bool
    oracle_fragment: str
    turn: int
    step: str
    source_zone_before: str
    mana_requirement: ManaRequirement
    mana_source_ids: tuple[str, ...]
    source_tapped_before: bool
    tap_paid: bool
    sacrifice_paid: bool
    sacrificed_destination_id: str
    sacrificed_destination_zone: str
    stack_object_id: str
    priority_epoch: int
    resolved: bool
    priority_passes: tuple[int, ...] = ()
    resolution_permitted: bool = False
    life_before: int | None = None
    life_after: int | None = None
    amount_gained: int | None = None
    final_source_disposition: str = "graveyard"


class RulesEventKind(Enum):
    SPELL_CAST = "spell_cast"
    CREATURE_ENTERED = "creature_entered"
    PERMANENT_ENTERED = "permanent_entered"
    CREATURE_DIED = "creature_died"
    TOKENS_CREATED = "tokens_created"
    LIFE_GAINED = "life_gained"
    ATTACKERS_DECLARED = "attackers_declared"
    DAMAGE_DEALT = "damage_dealt"
    COMBAT_DAMAGE_TO_PLAYER = "combat_damage_to_player"
    SCRIED = "scried"
    HAND_BOTTOM_DRAW = "hand_bottom_draw"
    DISCARD_DRAW = "discard_draw"
    VIGILANTE_UPKEEP = "vigilante_upkeep"
    PERMANENT_LEFT = "permanent_left"
    CLASS_LEVEL_ADVANCED = "class_level_advanced"
    BEGINNING_OF_COMBAT = "beginning_of_combat"
    BEGINNING_OF_END_STEP = "beginning_of_end_step"


class TriggerEffect(Enum):
    ALLIANCE_PT = "alliance_pt"
    ALLIANCE_COUNTER = "alliance_counter"
    ALLIANCE_MODAL = "alliance_modal"
    LIFE_GAIN_COUNTER = "life_gain_counter"
    ATTACK_PT = "attack_pt"
    SNEAK_ETB_CONDITION = "sneak_etb_condition"
    CREATE_TOKEN = "create_token"
    DEAL_DAMAGE = "deal_damage"
    APRIL_END_STEP_DRAW = "april_end_step_draw"
    SCRY = "scry"
    DISCARD_DRAW = "discard_draw"
    ETB_KRANG_REFILL = "etb_krang_refill"
    ETB_MILL_THREE = "etb_mill_three"
    ETB_JURY_RIG = "etb_jury_rig"
    ETB_VIGILANTE = "etb_vigilante"
    VIGILANTE_DISCARD = "vigilante_discard"
    ETB_FOOD_SEARCH = "etb_food_search"
    ETB_DRAW_DISCARD = "etb_draw_discard"
    COMBAT_DAMAGE_DRAW_DISCARD = "combat_damage_draw_discard"
    ETB_MILL_DRAW_DISCARD = "etb_mill_draw_discard"
    CLASS_LEVEL_TWO_RECOVERY = "class_level_two_recovery"
    DOES_MACHINES_LEVEL_THREE = "does_machines_level_three"
    LTB_MUTAGEN = "ltb_mutagen"
    DIES_DRAW = "dies_draw"
    ETB_DRAIN_GAIN_SCRY = "etb_drain_gain_scry"
    ETB_SELF_LIFE_GAIN = "etb_self_life_gain"
    PERMANENT_LEFT_SELF_COUNTER = "permanent_left_self_counter"
    ETB_ARTIFACT_DRAW = "etb_artifact_draw"
    ETB_TAP_STUN = "etb_tap_stun"
    ALLIANCE_TEMPORARY_KEYWORD_CHOICE = "alliance_temporary_keyword_choice"
    ROCK_SOLDIERS_ETB_DESTROY = "rock_soldiers_etb_destroy"
    ARTIFACT_ENTRY_SELF_COUNTER = "artifact_entry_self_counter"
    SHREDDER_DEATHTOUCH = "shredder_deathtouch"
    PARAMECIA_EXILE_CHOICE = "paramecia_exile_choice"
    PARAMECIA_REFLEXIVE_RETURN = "paramecia_reflexive_return"
    RAPHAEL_ALLIANCE_EXILE = "raphael_alliance_exile"
    RAPHAEL_ATTACK_PLAY = "raphael_attack_play"


class TemporaryKeyword(Enum):
    FLYING = "flying"
    MENACE = "menace"
    HASTE = "haste"
    DEATHTOUCH = "deathtouch"
    REACH = "reach"


@dataclass(frozen=True)
class RulesEvent:
    event_id: str
    kind: RulesEventKind
    player_index: int
    subject_ids: tuple[str, ...]
    source_id: str | None = None
    target_player: int | None = None
    amount: int | None = None
    turn: int = 0
    step: str = "setup"
    active_player: int = 0
    battlefield_authority: tuple[tuple[str, int], ...] = ()
    battlefield_characteristics: tuple[tuple[str, int, str], ...] = ()
    last_known_battlefield: tuple[tuple[str, int, str, bool], ...] = ()
    card_oracle_id: str | None = None
    card_type_line: str | None = None


@dataclass(frozen=True)
class RulesEventEvidence:
    """Independent immutable trust anchor for one original authoritative rules event."""

    event_id: str
    event_cursor: int
    kind: RulesEventKind
    player_index: int
    subject_ids: tuple[str, ...]
    source_id: str | None
    target_player: int | None
    amount: int | None
    turn: int
    step: str
    active_player: int
    battlefield_authority: tuple[tuple[str, int], ...]
    battlefield_characteristics: tuple[tuple[str, int, str], ...]
    last_known_battlefield: tuple[tuple[str, int, str, bool], ...]
    card_oracle_id: str | None = None
    card_type_line: str | None = None


@dataclass(frozen=True)
class DamageTransaction:
    """A fully specified proposal validated before authoritative damage mutation."""

    controller: int
    source: CardObject | StackObject | Permanent
    target_kind: DamageTargetKind
    amount: int
    oracle_fragment: str
    target: Permanent | None = None
    target_player: int | None = None
    trigger_id: str | None = None


@dataclass(frozen=True)
class ScryOption:
    """One immutable legal ordering; IDs are top-first and bottom-first respectively."""

    top_ids: tuple[str, ...]
    bottom_ids: tuple[str, ...]


@dataclass(frozen=True)
class ScryView:
    """Private immutable choice view, separate from the public game view and library."""

    player_index: int
    requested: int
    cards: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class ScryEvidence:
    """Typed committed Scry evidence; ordering uses the same top/bottom convention."""

    event_id: str
    player_index: int
    requested: int
    inspected_ids: tuple[str, ...]
    top_ids: tuple[str, ...]
    bottom_ids: tuple[str, ...]
    source_card: str
    oracle_fragment: str
    source_id: str | None = None


@dataclass(frozen=True)
class EtbDrainGainScryEvidence:
    """Immutable facts for the bounded ETB drain/gain followed by Scry transaction."""

    event_id: str
    stack_object_id: str
    source_id: str
    source_card: str
    controller: int
    opponent: int
    oracle_fragment: str
    turn: int
    step: str
    opponent_life_before: int
    opponent_life_after: int
    controller_life_before: int
    controller_life_after: int
    scry_event_id: str | None
    terminal_after_life_loss: bool


@dataclass(frozen=True)
class HandBottomDrawOption:
    """One immutable optional hand-card selection; ``None`` declines the action."""

    card_id: str | None


@dataclass(frozen=True)
class HandBottomDrawView:
    """Private immutable hand view for the bounded filtering choice."""

    player_index: int
    cards: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class HandBottomDrawPlan:
    """Validated instruction-point choice plus immutable authoritative pre-state."""

    choice: HandBottomDrawOption
    selected: CardObject | None
    offered_choice_ids: tuple[str | None, ...]
    pre_hand_ids: tuple[str, ...]
    pre_library_ids: tuple[str, ...]


@dataclass(frozen=True)
class HandBottomDrawEvidence:
    """Immutable before/after facts for one resolved optional filter instruction."""

    event_id: str
    player_index: int
    source_id: str
    oracle_fragment: str
    offered_choice_ids: tuple[str | None, ...]
    pre_hand_ids: tuple[str, ...]
    pre_library_ids: tuple[str, ...]
    selected_hand_id: str | None
    library_bottom_id: str | None
    movement_succeeded: bool
    conditional_draw_performed: bool
    drawn_library_id: str | None
    drawn_hand_id: str | None
    post_hand_ids: tuple[str, ...]
    post_library_ids: tuple[str, ...]
    declined: bool


@dataclass(frozen=True)
class DiscardDrawOption:
    """One immutable optional discard selection; ``None`` declines."""

    card_id: str | None


@dataclass(frozen=True)
class DiscardDrawView:
    """Private immutable hand view at triggered-ability resolution."""

    player_index: int
    cards: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class DiscardDrawPlan:
    choice: DiscardDrawOption
    selected: CardObject | None
    offered_choice_ids: tuple[str | None, ...]
    pre_hand_ids: tuple[str, ...]
    pre_library_ids: tuple[str, ...]
    pre_graveyard_ids: tuple[str, ...]


@dataclass(frozen=True)
class DiscardDrawEvidence:
    """Immutable evidence for optional Discard followed by conditional Draw."""

    event_id: str
    player_index: int
    attack_provenance: AttackTriggerProvenance
    stack_object_id: str
    source_id: str
    oracle_fragment: str
    offered_choice_ids: tuple[str | None, ...]
    pre_hand_ids: tuple[str, ...]
    pre_library_ids: tuple[str, ...]
    pre_graveyard_ids: tuple[str, ...]
    selected_hand_id: str | None
    discarded_graveyard_id: str | None
    movement_succeeded: bool
    conditional_draw_performed: bool
    pre_draw_top_id: str | None
    drawn_hand_id: str | None
    post_hand_ids: tuple[str, ...]
    post_library_ids: tuple[str, ...]
    post_graveyard_ids: tuple[str, ...]
    declined: bool


@dataclass(frozen=True)
class AttackTriggerProvenance:
    """Immutable attack-event facts carried by one Action #10 transaction."""

    event_id: str
    event_kind: RulesEventKind
    event_player_index: int
    subject_ids: tuple[str, ...]
    attacker_id: str
    controller: int
    turn: int
    step: str
    active_player: int


@dataclass(frozen=True)
class CombatDamageAssignment:
    """One immutable combat-damage assignment within an authoritative damage step."""

    source_id: str
    target_id: str | None
    target_player: int | None
    amount: int
    role: Literal[
        "first_strike",
        "double_strike_first",
        "regular",
        "double_strike_second",
    ]
    trample: bool = False
    lethal_required: int | None = None


@dataclass(frozen=True)
class TrampleDamageEvidence:
    """Immutable before/after facts for one bounded Trample assignment result."""

    attacker_id: str
    blocker_id: str | None
    damage_step: CombatDamageStepKind
    attacker_power: int
    blocker_toughness: int | None
    blocker_marked_damage_before: int | None
    lethal_required: int
    blocker_damage_assigned: int
    player_damage_assigned: int
    defending_player: int
    defending_life_before: int
    defending_life_after: int
    blocker_marked_damage_after: int | None
    blocker_survived: bool


@dataclass(frozen=True)
class LifelinkEvidence:
    """Immutable damage-result facts for one source's Lifelink life gain."""

    event_id: str
    source_id: str
    controller: int
    amount: int
    combat: bool
    damage_step: CombatDamageStepKind | None
    target_ids: tuple[str, ...]
    target_players: tuple[int, ...]
    life_before: int
    life_after: int


@dataclass(frozen=True)
class CombatDamageStepEvidence:
    """Typed evidence for one completed first-strike or regular damage step."""

    kind: CombatDamageStepKind
    sequence: int
    total_steps: int
    assignments: tuple[CombatDamageAssignment, ...]
    removed_before_next_step: tuple[str, ...]
    trample_results: tuple[TrampleDamageEvidence, ...] = ()


@dataclass(frozen=True)
class TemporaryKeywordEffect:
    keyword: StrikeKeyword | TemporaryKeyword
    duration: Literal["until_end_of_turn"]
    source_id: str
    oracle_fragment: str
    timestamp: tuple[int, int] = (0, 0)


@dataclass(frozen=True)
class TriggerInstance:
    trigger_id: str
    controller: int
    source_id: str
    source_card: CardFact
    oracle_fragment: str
    effect: TriggerEffect
    event: RulesEvent


@dataclass(frozen=True)
class PublicObjectView:
    object_id: str
    name: str
    controller: int
    power: int | None
    toughness: int | None
    tapped: bool
    damage: int
    is_token: bool = False


@dataclass(frozen=True)
class GameView:
    turn: int
    active_player: int
    phase: str
    step: str
    life: tuple[int, int]
    hands: tuple[tuple[tuple[str, str, int, bool], ...], ...]
    battlefields: tuple[tuple[PublicObjectView, ...], ...]


@dataclass(frozen=True)
class CardFact:
    name: str
    mana_cost: str
    mana_value: int
    type_line: str
    oracle_text: str = ""
    power: int | None = None
    toughness: int | None = None
    keywords: tuple[str, ...] = ()
    oracle_id: str = ""

    @property
    def is_land(self) -> bool:
        return "Land" in self.type_line

    @property
    def is_creature(self) -> bool:
        return "Creature" in self.type_line


@dataclass
class PowerToughnessModifier:
    power: int
    toughness: int
    duration: Literal["persistent", "until_end_of_turn"]
    source_card: str
    oracle_fragment: str
    created_turn: int
    created_order: int = 0
    derived_static: bool = False
    source_object_id: str | None = None


class CharacteristicLayer(Enum):
    COPY = 1
    CONTROL = 2
    TEXT = 3
    TYPE = 4
    COLOR = 5
    ABILITY = 6
    POWER_TOUGHNESS = 7


class PowerToughnessSubLayer(Enum):
    CHARACTERISTIC_DEFINING = "7a"
    SET_BASE = "7b"
    MODIFY = "7c"
    SWITCH = "7d"


class CharacteristicOperation(Enum):
    SET = "set"
    ADD = "add"
    SWITCH = "switch"


@dataclass(frozen=True)
class CharacteristicEffect:
    effect_id: str
    layer: CharacteristicLayer
    sublayer: PowerToughnessSubLayer | None
    operation: CharacteristicOperation
    power: int = 0
    toughness: int = 0
    timestamp: tuple[int, int] = (0, 0)
    depends_on: tuple[str, ...] = ()
    source_card: str = ""


def _ordered_characteristic_effects(
    effects: list[CharacteristicEffect],
) -> list[CharacteristicEffect]:
    """Order by layer/sublayer, then declared dependencies and stable timestamps."""
    sublayer_order = {value: index for index, value in enumerate(PowerToughnessSubLayer)}
    groups: dict[tuple[int, int], list[CharacteristicEffect]] = {}
    for effect in effects:
        key = (
            effect.layer.value,
            -1 if effect.sublayer is None else sublayer_order[effect.sublayer],
        )
        groups.setdefault(key, []).append(effect)
    ordered: list[CharacteristicEffect] = []
    for key in sorted(groups):
        remaining = list(groups[key])
        resolved: set[str] = set()
        group_ids = {effect.effect_id for effect in remaining}
        while remaining:
            ready = [
                effect
                for effect in remaining
                if not (set(effect.depends_on) & group_ids) - resolved
            ]
            if not ready:
                raise ValueError("cyclic characteristic-effect dependency")
            ready.sort(key=lambda effect: (effect.timestamp, effect.effect_id))
            effect = ready[0]
            ordered.append(effect)
            resolved.add(effect.effect_id)
            remaining.remove(effect)
    return ordered


@dataclass(eq=False)
class CardObject:
    """One authoritative runtime incarnation of an immutable card definition."""

    object_id: str
    card: CardFact | TokenDefinition
    owner: int
    controller: int
    zone: Zone
    is_token: bool = False

    @property
    def rules_card(self):
        return self.card

    @property
    def name(self) -> str:
        return self.card.name

    @property
    def mana_cost(self) -> str:
        return self.card.mana_cost

    @property
    def mana_value(self) -> int:
        return self.card.mana_value

    @property
    def type_line(self) -> str:
        return self.card.type_line

    @property
    def oracle_text(self) -> str:
        return self.card.oracle_text

    @property
    def keywords(self) -> tuple[str, ...]:
        return self.card.keywords

    @property
    def is_land(self) -> bool:
        return self.card.is_land

    @property
    def is_creature(self) -> bool:
        return self.card.is_creature

    @property
    def power(self) -> int | None:
        return self.card.power

    @property
    def toughness(self) -> int | None:
        return self.card.toughness


@dataclass(eq=False)
class StackObject:
    """One authoritative spell incarnation with announcement-time choices locked in."""

    object_id: str
    card: CardFact
    owner: int
    controller: int
    cast_kind: CastKind
    target_id: str | None = None
    sneak_returned_attacker_id: str | None = None
    sneak_returned_hand_id: str | None = None
    sneak_defending_player: int | None = None
    sneak_oracle_fragment: str | None = None
    cast_from_graveyard: bool = False
    finality_on_entry: bool = False
    cast_from_raphael: bool = False
    sneak_mana_source_ids: tuple[str, ...] = ()
    zone: Zone = "stack"

    @property
    def rules_card(self):
        return self.card

    @property
    def name(self) -> str:
        return self.card.name


@dataclass(eq=False)
class TriggeredAbilityObject:
    """One authoritative triggered ability on the stack, independent of its source."""

    object_id: str
    controller: int
    source_id: str
    source_card: CardFact
    oracle_fragment: str
    effect: TriggerEffect
    event: RulesEvent
    trigger_id: str | None = None
    zone: Zone = "stack"
    target_id: str | None = None
    target_ids: tuple[str, ...] = ()
    target_player: int | None = None

    @property
    def owner(self) -> int:
        return self.controller


@dataclass(frozen=True)
class StunTargetSelection:
    """Frozen trigger, source, and target incarnation anchors at stack placement."""

    ability: TriggeredAbilityObject
    trigger: TriggerInstance
    source: Permanent
    target: Permanent | None
    target_id: str | None
    offered_ids: tuple[str, ...]
    target_card: CardFact | TokenDefinition | None
    event_cursor: int


@dataclass(eq=False)
class ActivatedAbilityObject:
    """An authoritative activated ability on the stack, independent of its source."""

    object_id: str
    controller: int
    source_id: str
    source_card: CardFact | TokenDefinition
    oracle_fragment: str
    program: ActivatedAbilityProgram
    mana_source_ids: tuple[str, ...]
    tap_source: bool
    sacrifice_source: bool = False
    sacrificed_destination_id: str | None = None
    discarded_destination_id: str | None = None
    target_ids: tuple[str, ...] = ()
    choice_ids: tuple[str, ...] = ()
    cost_target_id: str | None = None
    cost_target_card: CardFact | TokenDefinition | None = None
    cost_target_object: Permanent | None = None
    zone: Zone = "stack"

    @property
    def owner(self) -> int:
        return self.controller


@dataclass(eq=False)
class Permanent:
    object_id: str
    card: CardFact | TokenDefinition
    owner: int
    controller: int
    zone: Zone = "battlefield"
    tapped: bool = False
    summoning_sick: bool = True
    entered_battlefield_turn: int = 0
    damage: int = 0
    counters: dict[str, int] = field(default_factory=dict)
    pt_modifiers: list[PowerToughnessModifier] = field(default_factory=list)
    characteristic_effects: list[CharacteristicEffect] = field(default_factory=list)
    temporary_keyword_effects: list[TemporaryKeywordEffect] = field(default_factory=list)
    is_token: bool = False
    type_line_override: str | None = None
    class_level: int | None = None
    attached_to: str | None = None
    attachment_timestamp: tuple[int, int] = (0, 0)
    entered_timestamp: tuple[int, int] = (0, 0)
    ability_loss_timestamp: tuple[int, int] | None = None
    aura_creature_type: str | None = None
    aura_effect_ids: tuple[str, ...] = ()
    aura_attack_restrictions: tuple[tuple[str, str], ...] = ()

    @property
    def rules_card(self):
        """Evaluated intrinsic abilities; printed card facts remain immutable for history."""
        if self.ability_loss_timestamp is None:
            return self.card
        return replace(self.card, oracle_text="", keywords=())

    @property
    def active_temporary_keyword_effects(self):
        return tuple(
            effect
            for effect in self.temporary_keyword_effects
            if self.ability_loss_timestamp is None or effect.timestamp > self.ability_loss_timestamp
        )

    def __post_init__(self) -> None:
        if self.class_level is None and "Class" in self.card.type_line:
            self.class_level = 1

    @property
    def type_line(self) -> str:
        """The permanent's current authoritative type line on the battlefield."""
        current = (
            self.card.type_line if self.type_line_override is None else self.type_line_override
        )
        if self.aura_creature_type is not None and "Creature" in current:
            types, _, subtypes = current.partition(" — ")
            # Preserve represented noncreature subtypes on multi-type permanents.
            retained = [
                s
                for s in subtypes.split()
                if s
                in {
                    "Equipment",
                    "Vehicle",
                    "Fortification",
                    "Food",
                    "Clue",
                    "Treasure",
                    "Mutagen",
                    "Blood",
                    "Map",
                    "Powerstone",
                }
            ]
            return types + " — " + " ".join([*retained, self.aura_creature_type])
        return current

    @property
    def is_creature(self) -> bool:
        return "Creature" in self.type_line

    @property
    def printed_power(self) -> int:
        if self.card.power is None and self.is_creature:
            return 0
        assert self.card.power is not None
        return self.card.power

    @property
    def printed_toughness(self) -> int:
        if self.card.toughness is None and self.is_creature:
            return 0
        assert self.card.toughness is not None
        return self.card.toughness

    def counter_delta(self) -> tuple[int, int]:
        plus = self.counters.get("+1/+1", 0)
        minus = self.counters.get("-1/-1", 0)
        return plus - minus, plus - minus

    @property
    def power(self) -> int:
        return self.evaluate_power_toughness()[0]

    @property
    def toughness(self) -> int:
        return self.evaluate_power_toughness()[1]

    def evaluate_power_toughness(self) -> tuple[int, int]:
        counter_power, counter_toughness = self.counter_delta()
        effects = list(self.characteristic_effects)
        if counter_power or counter_toughness:
            effects.append(
                CharacteristicEffect(
                    f"{self.object_id}:counters",
                    CharacteristicLayer.POWER_TOUGHNESS,
                    PowerToughnessSubLayer.MODIFY,
                    CharacteristicOperation.ADD,
                    counter_power,
                    counter_toughness,
                    (-1, -1),
                    source_card="counters",
                )
            )
        effects.extend(
            CharacteristicEffect(
                f"{self.object_id}:modifier:{index}",
                CharacteristicLayer.POWER_TOUGHNESS,
                PowerToughnessSubLayer.MODIFY,
                CharacteristicOperation.ADD,
                modifier.power,
                modifier.toughness,
                (modifier.created_turn, modifier.created_order),
                source_card=modifier.source_card,
            )
            for index, modifier in enumerate(self.pt_modifiers)
        )
        power, toughness = self.printed_power, self.printed_toughness
        for effect in _ordered_characteristic_effects(effects):
            if effect.layer is not CharacteristicLayer.POWER_TOUGHNESS:
                continue
            if effect.operation is CharacteristicOperation.SET:
                power, toughness = effect.power, effect.toughness
            elif effect.operation is CharacteristicOperation.ADD:
                power += effect.power
                toughness += effect.toughness
            elif effect.operation is CharacteristicOperation.SWITCH:
                power, toughness = toughness, power
        return power, toughness


@dataclass
class PlayerState:
    name: str
    library: list[CardObject]
    hand: list[CardObject] = field(default_factory=list)
    battlefield: list[Permanent] = field(default_factory=list)
    graveyard: list[CardObject] = field(default_factory=list)
    exile: list[CardObject] = field(default_factory=list)
    life: int = 20
    lands_played: int = 0
    lost: bool = False
    loss_reason: str | None = None
    failed_draw_pending: bool = False


class StateBasedAction(Protocol):
    """One reusable state-based check applied until the game state stabilizes."""

    name: str

    def apply(self, game: Game) -> bool: ...


@dataclass(frozen=True)
class LethalDamageStateBasedAction:
    name: str = "lethal_damage"

    def apply(self, game: Game) -> bool:
        lethal = tuple(
            permanent
            for player in game.players
            for permanent in player.battlefield
            if permanent.card.is_creature and permanent.damage >= permanent.toughness
        )
        if lethal:
            game.put_permanents_into_graveyard(lethal, state_based_action=self.name)
        return bool(lethal)


@dataclass(frozen=True)
class FailedDrawStateBasedAction:
    """CR 704.5b: lose after failing to draw since the previous SBA check."""

    name: str = "failed_draw"

    def apply(self, game: Game) -> bool:
        changed = False
        for index, player in enumerate(game.players):
            if not player.failed_draw_pending:
                continue
            player.failed_draw_pending = False
            if not player.lost:
                player.lost = True
                player.loss_reason = "draw_from_empty_library"
                game.winner = 1 - index
                game.log(
                    "player_lost",
                    player=player.name,
                    reason=player.loss_reason,
                    state_based_action=self.name,
                )
            changed = True
        return changed


@dataclass(frozen=True)
class LegendRuleStateBasedAction:
    name: str = "legend_rule"

    def apply(self, game: Game) -> bool:
        changed = False
        for player_index, player in enumerate(game.players):
            groups: dict[str, list[Permanent]] = {}
            for permanent in player.battlefield:
                if "Legendary" in permanent.card.type_line:
                    groups.setdefault(permanent.card.name, []).append(permanent)
            for name, permanents in groups.items():
                if len(permanents) < 2:
                    continue
                choices = tuple(permanent.object_id for permanent in permanents)
                keep_id = game.legend_rule_chooser(player_index, choices)
                keep = next(
                    (permanent for permanent in permanents if permanent.object_id == keep_id), None
                )
                if keep is None:
                    raise ValueError("legend-rule chooser must return one of the listed permanents")
                game.log(
                    "legend_rule_choice",
                    player=player.name,
                    card=name,
                    kept_battlefield_index=player.battlefield.index(keep),
                    moved_to_graveyard=len(permanents) - 1,
                )
                leaving = tuple(permanent for permanent in permanents if permanent is not keep)
                game.put_permanents_into_graveyard(leaving, state_based_action=self.name)
                changed = True
        return changed


@dataclass(frozen=True)
class TokenCeasesStateBasedAction:
    """CR 704.5d: a token in a zone other than the battlefield ceases to exist."""

    name: str = "token_ceases"

    def apply(self, game: Game) -> bool:
        changed = False
        for player in game.players:
            for zone_name in ("library", "hand", "graveyard", "exile"):
                zone = getattr(player, zone_name)
                for obj in list(zone):
                    if isinstance(obj, CardObject) and obj.is_token:
                        zone.remove(obj)
                        obj.zone = "former"
                        game.log(
                            "token_ceased",
                            object_id=obj.object_id,
                            token=obj.card.name,
                            owner=game.players[obj.owner].name,
                            previous_zone=zone_name,
                            state_based_action=self.name,
                        )
                        changed = True
        return changed


DEFAULT_STATE_BASED_ACTIONS: tuple[StateBasedAction, ...] = (
    FailedDrawStateBasedAction(),
    LegendRuleStateBasedAction(),
    LethalDamageStateBasedAction(),
    TokenCeasesStateBasedAction(),
)


@dataclass(frozen=True)
class RNGRecord:
    sequence: int
    domain: str
    operation: str
    result: tuple[int, ...] | int
    state_before: str
    state_after: str


class DeterministicRNG:
    """Game-owned, auditable, serializable deterministic randomness service."""

    def __init__(self, seed: int):
        self.seed = seed
        self._random = random.Random(seed)
        self.records: list[RNGRecord] = []

    @staticmethod
    def _digest(state: object) -> str:
        return sha256(repr(state).encode("utf-8")).hexdigest()

    @property
    def state_digest(self) -> str:
        return self._digest(self._random.getstate())

    def export_state(self) -> tuple:
        """Return the JSON-serializable Python RNG state accepted by `restore_state`."""
        return self._random.getstate()

    def restore_state(self, state: tuple | list) -> None:
        """Restore an exported state without inventing a randomness consumption."""
        if not isinstance(state, (tuple, list)) or len(state) != 3:
            raise ValueError("invalid deterministic RNG state")

        def tuples(value):
            if isinstance(value, list):
                return tuple(tuples(item) for item in value)
            if isinstance(value, tuple):
                return tuple(tuples(item) for item in value)
            return value

        try:
            self._random.setstate(tuples(state))
        except (TypeError, ValueError) as error:
            raise ValueError("invalid deterministic RNG state") from error
        self.records.clear()

    def shuffled(self, values: list, *, domain: str) -> list:
        """Return the exact `random.shuffle` permutation and record its state transition."""
        if not domain:
            raise ValueError("RNG consumption requires a domain")
        indexed = list(enumerate(values))
        before = self.state_digest
        self._random.shuffle(indexed)
        after = self.state_digest
        permutation = tuple(index for index, _value in indexed)
        self.records.append(
            RNGRecord(
                len(self.records) + 1,
                domain,
                "shuffle",
                permutation,
                before,
                after,
            )
        )
        return [value for _index, value in indexed]

    def randrange(self, stop: int, *, domain: str) -> int:
        """Consume one bounded random integer with auditable state evidence."""
        if not domain or not isinstance(stop, int) or isinstance(stop, bool) or stop <= 0:
            raise ValueError("RNG randrange requires a positive bound and domain")
        before = self.state_digest
        result = self._random.randrange(stop)
        after = self.state_digest
        self.records.append(
            RNGRecord(len(self.records) + 1, domain, "randrange", result, before, after)
        )
        return result


class Game(
    AuraMixin, FoodSearchMixin, VigilanteMixin, JuryRigMixin, MillThreeMixin, KrangRefillMixin
):
    """Two-player deterministic game state and the supported legal transitions."""

    def __init__(
        self,
        decks: tuple[list[CardFact], list[CardFact]],
        names=("A", "B"),
        seed=1,
        *,
        state_based_actions: tuple[StateBasedAction, ...] = DEFAULT_STATE_BASED_ACTIONS,
        legend_rule_chooser=None,
        counter_target_chooser=None,
        alliance_mode_chooser=None,
        temporary_keyword_chooser=None,
        stun_target_chooser=None,
        scry_chooser=None,
        hand_bottom_draw_chooser=None,
        discard_draw_chooser=None,
        draw_discard_chooser=None,
        class_recovery_chooser=None,
        does_machines_target_chooser=None,
        food_search_chooser=None,
        jury_rig_chooser=None,
        paramecia_exile_chooser=None,
        paramecia_target_chooser=None,
        raphael_exile_chooser=None,
        raphael_play_chooser=None,
        interpreter: CardInterpreter | None = None,
        damage_target_chooser=None,
    ):
        self.rng = DeterministicRNG(seed)
        shuffled: list[list[CardFact]] = []
        for owner, deck in enumerate(decks):
            shuffled.append(self.rng.shuffled(list(deck), domain=f"opening_library:{owner}"))
        self._next_object_number = 1
        self._objects: dict[
            str,
            CardObject | StackObject | TriggeredAbilityObject | ActivatedAbilityObject | Permanent,
        ] = {}
        self.stack: list[StackObject | TriggeredAbilityObject | ActivatedAbilityObject] = []
        self.priority_state: PriorityState | None = None
        self._priority_resolution_in_progress = False
        self._next_priority_epoch = 1
        self._response_exposure_keys: set[tuple[int, str, str]] = set()
        self.pending_triggers: list[TriggerInstance] = []
        self._triggers: dict[str, TriggerInstance] = {}
        self._next_event_number = 1
        self._rules_events: dict[str, RulesEvent] = {}
        self._rules_event_evidence: list[RulesEventEvidence] = []
        self._next_semantic_occurrence_number = 1
        self._next_opportunity_witness_number = 1
        self._next_opportunity_context_number = 1
        self.semantic_occurrences: list[SemanticOccurrence] = []
        self.opportunity_witnesses: list[OpportunityWitness] = []
        self.opportunity_contexts: list[AuthoritativeOpportunityContext] = []
        self.conformance_stop_records: list[ConformanceStopRecord] = []
        self._next_trigger_number = 1
        self._next_effect_number = 1
        self._static_team_contributions: dict[tuple[str, str, str], tuple[int, int, str, str]] = {}
        self._init_mill_three()
        self._init_krang_refill()
        self.players = [PlayerState(names[i], []) for i in range(2)]
        self._krang_refill_zones = tuple((p, p.library, p.hand) for p in self.players)
        self._mill_three_zones = tuple((p, p.library, p.graveyard) for p in self.players)
        for owner, cards in enumerate(shuffled):
            self.players[owner].library.extend(
                self._create_card_object(card, owner, "library") for card in cards
            )
        self._turn = 0
        self._active_player = 0
        self._step = TurnStep.SETUP
        self._combat_attackers: tuple[str, ...] = ()
        self._combat_blocks: tuple[tuple[str, str], ...] = ()
        self._attackers_declared = False
        self._blockers_declared = False
        self._combat_damage_resolved = False
        self._combat_damage_step_kind = CombatDamageStepKind.NONE
        self._combat_damage_step_number = 0
        self._combat_damage_total_steps = 0
        self._first_damage_qualified_ids: tuple[str, ...] = ()
        self._first_double_strike_ids: tuple[str, ...] = ()
        self._regular_damage_initial_ids: tuple[str, ...] = ()
        self._defer_attacker_step_transition = False
        self.winner: int | None = None
        self.events: list[dict[str, object]] = []
        self._artifact_entries_this_turn: list[tuple[int, int, str]] = []
        self.floating_mana = FloatingManaLedger()
        self.spell_payment_evidence: list[SpellPaymentEvidence] = []
        self.scry_evidence: list[ScryEvidence] = []
        self.etb_drain_gain_scry_evidence: list[EtbDrainGainScryEvidence] = []
        self._stun_selections: dict[str, StunTargetSelection] = {}
        self._rock_soldiers_targets: dict[str, str | None] = {}
        self._shredder_targets: dict[
            str, tuple[Permanent | None, CardFact | None, tuple[str, ...]]
        ] = {}
        self._stun_history: list[tuple[int, tuple[tuple[str, object], ...]]] = []
        self.hand_bottom_draw_evidence: list[HandBottomDrawEvidence] = []
        self.discard_draw_evidence: list[DiscardDrawEvidence] = []
        self._ltb_mutagen_departures = {}
        self._ltb_mutagen_enqueued: set[tuple[str, str, str]] = set()
        self._ltb_mutagen_anchors = {}
        self._ltb_mutagen_consumed: set[str] = set()
        self._paramecia_departures = {}
        self._raphael_linked_exile = {}
        self._raphael_permissions = {}
        self._init_vigilante()
        self._init_jury_rig(jury_rig_chooser)
        self._food_search_history = []
        self._food_search_anchors = {}
        self._food_search_sources = {}
        self._food_search_consumed = set()
        self._food_search_choice_active = False
        self.food_search_chooser = food_search_chooser or (lambda _view, options: options[0])
        self._draw_discard_anchors = {}
        self._draw_discard_sources = {}
        self._draw_discard_consumed: set[str] = set()
        self._combat_draw_discard_anchors = {}
        self._combat_draw_discard_consumed: set[str] = set()
        self._mill_draw_discard_anchors = {}
        self._mill_draw_discard_sources = {}
        self._mill_draw_discard_consumed: set[str] = set()
        self._class_recovery_targets = {}
        self._does_machines_targets = {}
        self.class_recovery_chooser = class_recovery_chooser or (
            lambda _player_index, _source_id, offered: tuple(offered[:2])
        )
        self.does_machines_target_chooser = does_machines_target_chooser or (
            lambda _player_index, _source_id, offered: offered[0]
        )
        self._mandatory_discard_choice_active = False
        self.draw_discard_chooser = draw_discard_chooser or (lambda _view, options: options[0])
        self.combat_damage_evidence: list[CombatDamageStepEvidence] = []
        self.lifelink_evidence: list[LifelinkEvidence] = []
        self.activation_evidence: list[ActivationEvidence] = []
        self.food_activation_evidence: list[FoodActivationEvidence] = []
        self.sneak_evidence: list[SneakEvidence] = []
        self.limitations: set[str] = set()
        self.state_based_actions = state_based_actions
        self.interpreter = interpreter or CardInterpreter()
        self.legend_rule_chooser = legend_rule_chooser or (
            lambda _player_index, object_ids: object_ids[0]
        )
        self.counter_target_chooser = counter_target_chooser or (
            lambda _player_index, _source_id, object_ids: object_ids[0]
        )
        self.counter_spell_target_chooser = lambda _player_index, _source_id, object_ids: (
            object_ids[0]
        )
        self.alliance_mode_chooser = alliance_mode_chooser or (
            lambda _player_index, _source_id, modes: modes[0]
        )
        self.temporary_keyword_chooser = temporary_keyword_chooser or (
            lambda _player_index, _source_id, choices: choices[0]
        )
        self.stun_target_chooser = stun_target_chooser or (
            lambda _controller, _source_id, options: options[0]
        )
        self.scry_chooser = scry_chooser or (
            lambda view, options: next(
                option
                for option in options
                if option.top_ids == tuple(object_id for object_id, _name in view.cards)
                and not option.bottom_ids
            )
        )
        self.hand_bottom_draw_chooser = hand_bottom_draw_chooser or (
            lambda _view, options: next(option for option in options if option.card_id is None)
        )
        self.discard_draw_chooser = discard_draw_chooser or (
            lambda _view, options: next(option for option in options if option.card_id is None)
        )
        self.paramecia_exile_chooser = paramecia_exile_chooser or (
            lambda _controller, _source_id: True
        )
        self.paramecia_target_chooser = paramecia_target_chooser or (
            lambda _controller, _source_id, options: options[0] if options else None
        )
        self.damage_target_chooser = damage_target_chooser or (
            lambda controller, _source_id, offered: f"player:{1 - controller}"
        )
        self.raphael_exile_chooser = raphael_exile_chooser or (lambda _controller, _source_id: True)
        self.raphael_play_chooser = raphael_play_chooser or (
            lambda _controller, _source_id, options: options[0] if options else None
        )
        self.alliance_modes_chosen: dict[str, set[str]] = {}
        for player in self.players:
            self.draw(player, 7, setup=True)
        self.log("game_started", seed=seed, starting_player=names[0])

    @property
    def turn(self) -> int:
        return self._turn

    @property
    def active_player(self) -> int:
        return self._active_player

    @property
    def step(self) -> TurnStep:
        return self._step

    @property
    def phase(self) -> str:
        return phase_for_step(self._step)

    @property
    def terminal(self) -> bool:
        """Whether the game has ended, including simultaneous loss with no winner."""
        return self.winner is not None or any(player.lost for player in self.players)

    def _allocate_object_id(self) -> str:
        object_id = f"object-{self._next_object_number:06d}"
        self._next_object_number += 1
        return object_id

    def _register(
        self,
        obj: CardObject | StackObject | TriggeredAbilityObject | ActivatedAbilityObject | Permanent,
    ) -> CardObject | StackObject | TriggeredAbilityObject | ActivatedAbilityObject | Permanent:
        if getattr(self, "_jury_rig_choice_active", False):
            raise ValueError("Jury-Rig chooser cannot register authoritative objects")
        if getattr(self, "_food_search_choice_active", False):
            raise ValueError("Food search chooser cannot register authoritative objects")
        if obj.object_id in self._objects:
            raise ValueError(f"duplicate runtime object ID: {obj.object_id}")
        self._objects[obj.object_id] = obj
        if isinstance(obj, Permanent):
            obj.entered_timestamp = self._effect_timestamp()
        self._mill_three_register(obj)
        self._krang_refill_register(obj)
        return obj

    def _create_card_object(self, card: CardFact, owner: int, zone: Zone) -> CardObject:
        if zone not in {"library", "hand", "graveyard", "exile"}:
            raise ValueError(f"card object cannot be created in {zone}")
        return self._register(CardObject(self._allocate_object_id(), card, owner, owner, zone))  # type: ignore[return-value]

    def create_permanent(
        self,
        card: CardFact,
        owner: int,
        *,
        controller: int | None = None,
        tapped: bool = False,
        summoning_sick: bool = True,
    ) -> Permanent:
        """Create, register, and authoritatively place a setup battlefield object."""
        permanent = Permanent(
            self._allocate_object_id(),
            card,
            owner,
            owner if controller is None else controller,
            tapped=tapped,
            summoning_sick=summoning_sick,
            entered_battlefield_turn=self.turn,
        )
        self._register(permanent)
        self.players[permanent.controller].battlefield.append(permanent)
        self._record_artifact_entry(permanent)
        return permanent

    def _record_artifact_entry(self, permanent: Permanent) -> None:
        if "Artifact" not in permanent.type_line:
            return
        self._artifact_entries_this_turn.append(
            (self.turn, permanent.controller, permanent.object_id)
        )
        self.log(
            "artifact_entered_battlefield",
            object_id=permanent.object_id,
            controller=permanent.controller,
            type_line=permanent.type_line,
        )

    def create_tokens(
        self,
        creator_index: int,
        program: TokenCreationProgram,
        *,
        controller: int | None = None,
        source_card: str,
        oracle_fragment: str,
        source_id: str | None = None,
    ) -> tuple[Permanent, ...]:
        """Atomically create one deterministic batch of Oracle-derived token permanents."""
        if creator_index not in range(2):
            raise ValueError("token creator is invalid")
        destination_controller = creator_index if controller is None else controller
        if destination_controller not in range(2):
            raise ValueError("token controller is invalid")
        if source_id is not None and source_id not in self._objects:
            raise ValueError("token source identity is not authoritative")
        if not isinstance(program, TokenCreationProgram) or not program.executable:
            raise ValueError("token creation program is not executable")
        assert program.definition is not None and program.quantity is not None
        definition = program.definition
        if definition.is_creature and (definition.power is None or definition.toughness is None):
            raise ValueError("creature token definition requires power and toughness")
        if not definition.is_creature and (
            definition.power is not None or definition.toughness is not None
        ):
            raise ValueError("noncreature token definition cannot have power or toughness")

        starting_number = self._next_object_number
        created: list[Permanent] = []
        try:
            for _ in range(program.quantity):
                token = Permanent(
                    self._allocate_object_id(),
                    definition,
                    destination_controller,
                    destination_controller,
                    tapped=program.tapped,
                    summoning_sick=definition.is_creature,
                    entered_battlefield_turn=self.turn,
                    is_token=True,
                )
                self._register(token)
                self.players[destination_controller].battlefield.append(token)
                created.append(token)
        except Exception:
            for token in created:
                if token in self.players[destination_controller].battlefield:
                    self.players[destination_controller].battlefield.remove(token)
                self._objects.pop(token.object_id, None)
            self._next_object_number = starting_number
            raise

        object_ids = tuple(token.object_id for token in created)
        event = self._new_rules_event(
            RulesEventKind.TOKENS_CREATED,
            destination_controller,
            object_ids,
        )
        self.log(
            "tokens_created",
            event_id=event.event_id,
            creator=self.players[creator_index].name,
            controller=self.players[destination_controller].name,
            token=definition.name,
            quantity=program.quantity,
            object_ids=list(object_ids),
            source_card=source_card,
            source_id=source_id,
            oracle_fragment=oracle_fragment,
        )
        for token in created:
            self._record_artifact_entry(token)
        creatures = tuple(token for token in created if token.card.is_creature)
        if creatures:
            self._process_creatures_entered_triggers(creatures)
        self.refresh_static_pt_modifiers()
        self.check_state_based_actions()
        return tuple(created)

    def place_on_battlefield(self, permanent: Permanent) -> None:
        """Place a newly registered test/setup object in its authoritative battlefield zone."""
        if self._objects.get(permanent.object_id) is not permanent:
            raise ValueError("unregistered runtime object")
        if self._identity_contains(self.players[permanent.controller].battlefield, permanent):
            return
        if any(self._identity_contains(zone, permanent) for zone in self._all_zone_lists()):
            raise ValueError("runtime object already occupies a zone")
        self.players[permanent.controller].battlefield.append(permanent)
        self._record_artifact_entry(permanent)

    def set_hand_for_testing(self, owner: int, cards: list[CardFact]) -> list[CardObject]:
        """Replace a hand for deterministic rule-test setup, outside gameplay transitions."""
        player = self.players[owner]
        for obj in player.hand:
            obj.zone = "former"
        player.hand.clear()
        player.hand.extend(self._create_card_object(card, owner, "hand") for card in cards)
        return player.hand

    @staticmethod
    def _identity_contains(zone: list, obj: object) -> bool:
        return any(candidate is obj for candidate in zone)

    def _all_zone_lists(self) -> list[list]:
        return [self.stack] + [
            zone
            for player in self.players
            for zone in (
                player.library,
                player.hand,
                player.battlefield,
                player.graveyard,
                player.exile,
            )
        ]

    def _authoritative_container(
        self,
        obj: CardObject | StackObject | TriggeredAbilityObject | ActivatedAbilityObject | Permanent,
    ) -> list:
        if obj.zone == "stack":
            return self.stack
        holder = obj.controller if obj.zone == "battlefield" else obj.owner
        if obj.zone == "former":
            raise ValueError("former object no longer occupies an authoritative zone")
        return getattr(self.players[holder], obj.zone)

    def is_authoritative(
        self,
        obj: CardObject | StackObject | TriggeredAbilityObject | ActivatedAbilityObject | Permanent,
        zone: Zone,
    ) -> bool:
        if zone == "former" or self._objects.get(obj.object_id) is not obj or obj.zone != zone:
            return False
        return self._identity_contains(self._authoritative_container(obj), obj)

    def _battlefield_authority_snapshot(self) -> tuple[tuple[str, int], ...]:
        return tuple(
            (permanent.object_id, permanent.controller)
            for player in self.players
            for permanent in player.battlefield
        )

    def _battlefield_characteristics_snapshot(self) -> tuple[tuple[str, int, str], ...]:
        """Freeze evaluated type/controller facts for authoritative battlefield permanents."""
        return tuple(
            (permanent.object_id, permanent.controller, permanent.type_line)
            for player in self.players
            for permanent in player.battlefield
        )

    def _permanent_left_trigger_sources(
        self,
    ) -> tuple[tuple[Permanent, str], ...]:
        sources: list[tuple[Permanent, str]] = []
        for player in self.players:
            for permanent in player.battlefield:
                for fragment in self.interpreter.fragments(permanent.rules_card):
                    coverage = self.interpreter.permanent_left_self_counter_semantic_coverage(
                        permanent.card, fragment
                    )
                    if coverage is not None and coverage.fully_supported:
                        sources.append((permanent, fragment))
        return tuple(sources)

    def move_object(
        self,
        obj: CardObject | StackObject | Permanent,
        destination: Literal["library", "hand", "stack", "battlefield", "graveyard", "exile"],
        *,
        controller: int | None = None,
        cast_kind: CastKind | None = None,
        target_id: str | None = None,
        summoning_sick: bool = True,
        cast_from_graveyard: bool = False,
        finality_on_entry: bool = False,
        cast_from_raphael: bool = False,
        reason: str | None = None,
        library_position: Literal["top", "bottom"] | None = None,
        _departure_authority: tuple[tuple[str, int], ...] | None = None,
        _departure_sources: tuple[tuple[Permanent, str], ...] | None = None,
    ) -> CardObject | StackObject | Permanent:
        """Validate then atomically create the destination-zone incarnation of ``obj``."""
        if self._jury_rig_choice_active:
            raise ValueError("Jury-Rig chooser cannot move authoritative objects")
        if self._food_search_choice_active:
            raise ValueError("Food search chooser cannot move authoritative objects")
        if self._mandatory_discard_choice_active:
            raise ValueError("discard/Draw chooser cannot move authoritative objects")
        if self._objects.get(obj.object_id) is not obj:
            raise ValueError("unregistered runtime object")
        if obj.zone == "former":
            raise ValueError("former object cannot move")
        source = self._authoritative_container(obj)
        if not self._identity_contains(source, obj):
            raise ValueError("object is not in its declared source zone")
        if sum(self._identity_contains(zone, obj) for zone in self._all_zone_lists()) != 1:
            raise ValueError("object must occupy exactly one authoritative zone")
        if destination == obj.zone:
            raise ValueError("same-zone movement is not supported")
        if isinstance(obj, CardObject) and obj.is_token and obj.zone != "battlefield":
            raise ValueError("a nonbattlefield token must cease before it can move again")
        if destination == "stack" and getattr(obj, "is_token", False):
            raise ValueError("a token cannot move to the stack")
        if controller is not None and (
            destination not in {"battlefield", "stack"} or controller not in range(2)
        ):
            raise ValueError("destination controller is invalid")
        if destination == "stack" and (controller is None or cast_kind is None):
            raise ValueError("stack movement requires controller and cast program")
        if destination != "stack" and (
            cast_kind is not None
            or target_id is not None
            or cast_from_graveyard
            or finality_on_entry
        ):
            raise ValueError("stack metadata is valid only for stack movement")
        if library_position is not None and destination != "library":
            raise ValueError("library position is valid only for library movement")

        source_zone = obj.zone
        departure_authority = None
        departure_sources = None
        departure_last_known = None
        ltb_mutagen_fragments = ()
        if source_zone == "battlefield" and destination != "battlefield":
            assert isinstance(obj, Permanent)
            departure_authority = (
                self._battlefield_authority_snapshot()
                if _departure_authority is None
                else _departure_authority
            )
            departure_sources = (
                self._permanent_left_trigger_sources()
                if _departure_sources is None
                else _departure_sources
            )
            departure_last_known = (
                obj.object_id,
                obj.controller,
                obj.type_line,
                obj.is_creature,
            )
            ltb_mutagen_fragments = tuple(
                fragment
                for fragment in self.interpreter.fragments(obj.rules_card)
                if self.interpreter.ltb_mutagen_semantic_coverage(obj.card, fragment) is not None
            )
            for fragment in ltb_mutagen_fragments:
                coverage = self.interpreter.ltb_mutagen_semantic_coverage(obj.card, fragment)
                assert coverage is not None
                self._register_semantic_occurrence(
                    obj, obj.controller, fragment, coverage.limitations
                )
        new_id = self._allocate_object_id()
        destination_controller = obj.owner if controller is None else controller
        if destination == "battlefield":
            replacement: CardObject | StackObject | Permanent = Permanent(
                new_id,
                obj.card,
                obj.owner,
                destination_controller,
                summoning_sick=summoning_sick,
                entered_battlefield_turn=self.turn,
                is_token=getattr(obj, "is_token", False),
            )
            destination_container = self.players[destination_controller].battlefield
        elif destination == "stack":
            assert controller is not None and cast_kind is not None
            replacement = StackObject(
                new_id,
                obj.card,
                obj.owner,
                controller,
                cast_kind,
                target_id,
                cast_from_graveyard=cast_from_graveyard,
                finality_on_entry=finality_on_entry,
                cast_from_raphael=cast_from_raphael,
            )
            destination_container = self.stack
        else:
            replacement = CardObject(
                new_id,
                obj.card,
                obj.owner,
                obj.owner,
                destination,
                is_token=getattr(obj, "is_token", False),
            )
            destination_container = getattr(self.players[obj.owner], destination)

        # No mutation occurs before every validation and destination construction succeeds.
        source_index = next(index for index, candidate in enumerate(source) if candidate is obj)
        source.pop(source_index)
        if destination == "library" and library_position == "bottom":
            destination_container.insert(0, replacement)
        else:
            destination_container.append(replacement)
        obj.zone = "former"
        self._register(replacement)
        self.log(
            "zone_changed",
            card=obj.card.name,
            owner=self.players[obj.owner].name,
            source_object_id=obj.object_id,
            destination_object_id=replacement.object_id,
            source_zone=source_zone,
            destination_zone=destination,
            reason=reason,
            library_position=library_position,
        )
        if isinstance(replacement, Permanent):
            self._record_artifact_entry(replacement)
        if departure_authority is not None:
            assert departure_sources is not None and departure_last_known is not None
            qualifying_sources = tuple(
                (watcher, fragment)
                for watcher, fragment in departure_sources
                if watcher.object_id != obj.object_id
            )
            if qualifying_sources or ltb_mutagen_fragments:
                departure_record = tuple(self.events[-1].items())
                event = self._new_rules_event(
                    RulesEventKind.PERMANENT_LEFT,
                    departure_last_known[1],
                    (obj.object_id,),
                    source_id=obj.object_id,
                    battlefield_authority=departure_authority,
                    last_known_battlefield=(departure_last_known,)
                    + tuple(
                        (
                            watcher.object_id,
                            watcher.controller,
                            watcher.type_line,
                            watcher.is_creature,
                        )
                        for watcher, _fragment in qualifying_sources
                    ),
                )
                for fragment in ltb_mutagen_fragments:
                    key = (obj.object_id, event.event_id, fragment)
                    self._ltb_mutagen_departures[key] = (
                        obj,
                        obj.card,
                        event,
                        replacement,
                        departure_record,
                    )
                    self._enqueue_trigger(event, obj, fragment, TriggerEffect.LTB_MUTAGEN)
                for watcher, fragment in qualifying_sources:
                    self._enqueue_trigger(
                        event,
                        watcher,
                        fragment,
                        TriggerEffect.PERMANENT_LEFT_SELF_COUNTER,
                    )
        if source_zone == "battlefield" and destination != "battlefield":
            for occurrence in tuple(self.semantic_occurrences):
                watcher = self._objects.get(occurrence.object_id)
                fragment = occurrence.oracle_fragment
                self_departure = occurrence.object_id == obj.object_id and bool(
                    re.search(r"leaves the battlefield|\bdies\b", fragment)
                )
                controlled_departure = (
                    isinstance(watcher, Permanent)
                    and self.is_authoritative(watcher, "battlefield")
                    and watcher.controller == obj.controller
                    and bool(
                        re.search(
                            r"Whenever (?:a|another) (?:creature|permanent|artifact) you control "
                            r"(?:leaves the battlefield|is put into a graveyard from the "
                            r"battlefield)",
                            fragment,
                        )
                    )
                )
                another_departure = (
                    isinstance(watcher, Permanent)
                    and self.is_authoritative(watcher, "battlefield")
                    and watcher.object_id != obj.object_id
                    and fragment.startswith("Whenever another permanent leaves the battlefield,")
                )
                if self_departure or controlled_departure or another_departure:
                    self._new_opportunity_context(
                        "permanent_departed",
                        controller=occurrence.controller,
                        source_id=occurrence.object_id,
                        subject_ids=(obj.object_id,),
                        facts=(
                            ("destination_zone", destination),
                            ("source_zone", source_zone),
                        ),
                    )
        if source_zone == "battlefield":
            self.refresh_static_pt_modifiers()
        return replacement

    def change_controller(self, permanent: Permanent, controller: int) -> None:
        """Change control without changing owner or runtime object identity."""
        if controller not in range(2):
            raise ValueError("controller is invalid")
        if not self.is_authoritative(permanent, "battlefield"):
            raise ValueError("permanent is not on the battlefield")
        if controller == permanent.controller:
            return
        source = self.players[permanent.controller].battlefield
        source_index = next(
            index for index, candidate in enumerate(source) if candidate is permanent
        )
        source.pop(source_index)
        self.players[controller].battlefield.append(permanent)
        old_controller = permanent.controller
        permanent.controller = controller
        self.log(
            "controller_changed",
            object_id=permanent.object_id,
            card=permanent.card.name,
            owner=self.players[permanent.owner].name,
            old_controller=self.players[old_controller].name,
            controller=self.players[controller].name,
        )

    def log(self, event: str, **details: object) -> None:
        self.events.append(
            {
                "turn": self.turn,
                "phase": self.phase,
                "step": self.step.value,
                "event": event,
                **details,
            }
        )

    def unsupported(
        self, card: CardFact, reason: str, *, player_index: int, oracle_fragment: str
    ) -> None:
        player = self.players[player_index]
        message = f"{card.name}: {oracle_fragment}: {reason}"
        self.limitations.add(message)
        self.log(
            "unsupported_semantics",
            card=card.name,
            oracle_fragment=oracle_fragment,
            player=player.name,
            reason=reason,
        )

    def report_unsupported_abilities(
        self,
        player_index: int,
        card: CardFact,
        *,
        source: CardObject | Permanent,
    ) -> None:
        """Report each unresolved Oracle line without interpreting or combining its meaning."""
        grouped: dict[str, list[str]] = {}
        for fragment, reason in self.interpreter.unsupported_fragments(card):
            grouped.setdefault(fragment, []).append(reason)
            self.unsupported(
                card,
                reason,
                player_index=player_index,
                oracle_fragment=fragment,
            )
        for fragment, reasons in grouped.items():
            occurrence = self._register_semantic_occurrence(
                source, player_index, fragment, tuple(sorted(set(reasons)))
            )
            self._witness_from_existing_events(occurrence)

    def _witness_resolved_unsupported_instructions(self, source: CardObject) -> None:
        """Mark the instruction point of an actually resolved unsupported spell."""
        if not self.is_authoritative(source, "graveyard"):
            raise ValueError("resolved-instruction evidence requires its graveyard object")
        for occurrence in tuple(self.semantic_occurrences):
            if occurrence.object_id != source.object_id:
                continue
            instruction_context = self._new_opportunity_context(
                "instruction_reached",
                controller=source.controller,
                source_id=source.object_id,
                subject_ids=(source.object_id,),
                facts=(
                    ("fragment_hash", occurrence.fragment_hash),
                    ("fragment_index", str(occurrence.fragment_index)),
                    ("instruction_source_zone", "graveyard"),
                    ("occurrence_id", occurrence.occurrence_id),
                    ("semantic_key", occurrence.semantic_key),
                ),
            )
            if self._unconstrained_creature_target_shape(occurrence.oracle_fragment):
                candidates = tuple(
                    permanent.object_id
                    for player in self.players
                    for permanent in player.battlefield
                    if permanent.card.is_creature
                )
                if candidates:
                    self._new_opportunity_context(
                        "target_choice_available",
                        controller=source.controller,
                        source_id=source.object_id,
                        subject_ids=candidates,
                        facts=(
                            ("candidate_kind", "battlefield_creature"),
                            ("instruction_context_id", instruction_context.context_id),
                            ("instruction_occurrence_id", occurrence.occurrence_id),
                        ),
                    )

    def _register_semantic_occurrence(
        self,
        source: CardObject | Permanent,
        controller: int,
        fragment: str,
        limitations: tuple[str, ...],
    ) -> SemanticOccurrence:
        if not self.is_authoritative(source, source.zone):
            raise ValueError("semantic presence requires an authoritative runtime object")
        fragments = self._semantic_fragments(source.card)
        try:
            fragment_index = fragments.index(fragment)
        except ValueError as error:
            raise ValueError("semantic presence fragment is not authoritative") from error
        key = semantic_key(source.card.oracle_id, 0, fragment_index, fragment)
        prior = next(
            (
                item
                for item in self.semantic_occurrences
                if item.object_id == source.object_id and item.semantic_key == key
            ),
            None,
        )
        if prior is not None:
            return prior
        occurrence = SemanticOccurrence(
            f"semantic-{self._next_semantic_occurrence_number:06d}",
            key,
            source.card.oracle_id,
            0,
            fragment_index,
            fragment_digest(fragment),
            source.object_id,
            controller,
            source.zone,
            fragment,
            limitations,
            self.turn,
            self.phase,
            self.step.value,
            self._next_event_number - 1,
        )
        self._next_semantic_occurrence_number += 1
        self.semantic_occurrences.append(occurrence)
        self.log(
            "semantic_present",
            occurrence_id=occurrence.occurrence_id,
            semantic_key=key,
            object_id=source.object_id,
            oracle_fragment=fragment,
            limitations=list(limitations),
        )
        return occurrence

    def _semantic_fragments(self, card: CardFact) -> tuple[str, ...]:
        """Authoritative Oracle lines plus normalized keyword facts absent from the text."""
        fragments = self.interpreter.fragments(card)
        return fragments + tuple(keyword for keyword in card.keywords if keyword not in fragments)

    def _new_opportunity_context(
        self,
        context_kind: str,
        *,
        controller: int,
        source_id: str,
        subject_ids: tuple[str, ...],
        facts: tuple[tuple[str, str], ...] = (),
        event_id: str | None = None,
        stack_object_id: str | None = None,
    ) -> AuthoritativeOpportunityContext:
        """Freeze one bounded rules context without executing its unsupported semantic."""
        if controller not in range(2) or source_id not in self._objects:
            raise ValueError("opportunity context source/controller is invalid")
        if any(subject_id not in self._objects for subject_id in subject_ids):
            raise ValueError("opportunity context contains a fabricated subject")
        if tuple(sorted(facts)) != facts or len({key for key, _value in facts}) != len(facts):
            raise ValueError("opportunity context facts must be unique and sorted")
        required_facts = {
            "activation_available": {
                "mana_required",
                "source_tap_required",
                "source_tapped",
                "timing",
            },
            "permanent_departed": {"destination_zone", "source_zone"},
            "artifact_dependency": {
                "affected_object_id",
                "artifact_count",
                "counted_artifact_ids",
                "excluded_source_id",
                "predicate",
            },
            "stack_response": {"response_cost", "target_is_creature"},
            "target_choice_available": {
                "candidate_kind",
                "instruction_context_id",
                "instruction_occurrence_id",
            },
            "replacement_evaluation": {"counter_type", "quantity"},
            "instruction_reached": {
                "fragment_hash",
                "fragment_index",
                "instruction_source_zone",
                "occurrence_id",
                "semantic_key",
            },
        }
        if (
            context_kind not in required_facts
            or {key for key, _value in facts} != required_facts[context_kind]
        ):
            raise ValueError("opportunity context lacks its required reconstructive facts")
        if event_id is not None and event_id not in self._rules_events:
            raise ValueError("opportunity context event is not authoritative")
        if stack_object_id is not None and not any(
            item.object_id == stack_object_id for item in self.stack
        ):
            raise ValueError("opportunity context stack object is not authoritative")
        prior = next(
            (
                item
                for item in self.opportunity_contexts
                if (
                    item.context_kind,
                    item.turn,
                    item.step,
                    item.source_id,
                    item.subject_ids,
                    item.facts,
                    item.event_id,
                    item.stack_object_id,
                )
                == (
                    context_kind,
                    self.turn,
                    self.step.value,
                    source_id,
                    subject_ids,
                    facts,
                    event_id,
                    stack_object_id,
                )
            ),
            None,
        )
        if prior is not None:
            return prior
        context_id = f"context-{self._next_opportunity_context_number:06d}"
        state_fingerprint = self.authoritative_state_fingerprint()
        subject_zones = tuple(self._objects[item].zone for item in subject_ids)
        context = AuthoritativeOpportunityContext(
            context_id=context_id,
            context_key=opportunity_context_key(
                context_id,
                context_kind,
                self.turn,
                self.phase,
                self.step.value,
                self.active_player,
                controller,
                source_id,
                subject_ids,
                subject_zones,
                facts,
                event_id,
                stack_object_id,
                state_fingerprint,
            ),
            context_kind=context_kind,
            turn=self.turn,
            phase=self.phase,
            step=self.step.value,
            active_player=self.active_player,
            controller=controller,
            source_id=source_id,
            subject_ids=subject_ids,
            subject_zones=subject_zones,
            facts=facts,
            event_id=event_id,
            stack_object_id=stack_object_id,
            state_fingerprint=state_fingerprint,
        )
        self._next_opportunity_context_number += 1
        self.opportunity_contexts.append(context)
        bound_occurrence_id = dict(facts).get("instruction_occurrence_id") or dict(facts).get(
            "occurrence_id"
        )
        for occurrence in tuple(self.semantic_occurrences):
            if occurrence.object_id == source_id and (
                bound_occurrence_id is None or occurrence.occurrence_id == bound_occurrence_id
            ):
                self._witness_from_context(occurrence, context)
        return context

    def _witness_from_context(
        self, occurrence: SemanticOccurrence, context: AuthoritativeOpportunityContext
    ) -> None:
        fragment = occurrence.oracle_fragment
        matches = {
            "activation_available": ":" in fragment,
            "permanent_departed": bool(
                re.search(r"leaves the battlefield|\bdies\b|put into a graveyard", fragment)
            ),
            "artifact_dependency": self._artifact_entry_dependency_shape(
                fragment, self._objects[occurrence.object_id].card.name
            ),
            "stack_response": bool(re.match(r"^Counter target (?:noncreature )?spell", fragment)),
            "target_choice_available": self._unconstrained_creature_target_shape(fragment),
            "replacement_evaluation": bool(
                re.search(r"\bwould\b|\binstead\b", fragment, re.IGNORECASE)
            ),
            "instruction_reached": occurrence.object_id in context.subject_ids,
        }
        if matches.get(context.context_kind, False):
            self._record_opportunity(
                occurrence,
                cause_kind="authoritative_context",
                cause_id=context.context_id,
                cause_subject_ids=context.subject_ids,
            )

    @staticmethod
    def _artifact_entry_dependency_shape(fragment: str, source_name: str) -> bool:
        """Return only artifact predicates reconstructed by one controlled artifact entry."""
        return Game._artifact_dependency_mode(fragment, source_name) is not None

    @staticmethod
    def _artifact_dependency_mode(fragment: str, source_name: str) -> str | None:
        if re.match(r"^Whenever an artifact you control enters,", fragment):
            return "artifact_entry_trigger"
        if re.fullmatch(
            re.escape(source_name) + r" gets [^.]+ for each other artifact you control\.",
            fragment,
        ):
            return "self_other_artifact_count"
        return None

    @staticmethod
    def _unconstrained_creature_target_shape(fragment: str) -> bool:
        """Return only one unconstrained battlefield-creature target instruction."""
        lowered = fragment.lower()
        if len(re.findall(r"\btarget\b", lowered)) != 1 or "target creature" not in lowered:
            return False
        incompatible = (
            "when ",
            "whenever ",
            "at the beginning",
            "if ",
            "artifact",
            "enchantment",
            "player",
            "spell",
            "target card",
            "creature card",
            "graveyard",
            "you control",
            "opponent controls",
            "with flying",
            "mana value",
            "power ",
            "toughness",
            "another target",
            "other target",
            "up to",
            "one or more",
            "and/or",
            "two target",
            "target permanent",
            "any target",
            "choose a ",
            ":",
        )
        return not any(marker in lowered for marker in incompatible)

    def _record_opportunity(
        self,
        occurrence: SemanticOccurrence,
        *,
        cause_kind: str,
        cause_id: str,
        cause_subject_ids: tuple[str, ...],
    ) -> OpportunityWitness:
        facts = self._validate_opportunity_applicability(
            occurrence,
            cause_kind=cause_kind,
            cause_id=cause_id,
            cause_subject_ids=cause_subject_ids,
        )
        opportunity_key = fragment_digest(
            "|".join((occurrence.occurrence_id, cause_kind, cause_id))
        )
        prior = next(
            (
                item
                for item in self.opportunity_witnesses
                if item.opportunity_key == opportunity_key
            ),
            None,
        )
        if prior is not None:
            return prior
        witness = OpportunityWitness(
            f"opportunity-{self._next_opportunity_witness_number:06d}",
            opportunity_key,
            occurrence.occurrence_id,
            occurrence.semantic_key,
            occurrence.object_id,
            facts[1],
            occurrence.oracle_fragment,
            self.turn,
            self.phase,
            self.step.value,
            cause_kind,
            cause_id,
            cause_subject_ids,
            facts[0],
            facts[1],
            facts[2],
            facts[3],
        )
        self._next_opportunity_witness_number += 1
        self.opportunity_witnesses.append(witness)
        self.log(
            "semantic_opportunity_witnessed",
            witness_id=witness.witness_id,
            opportunity_key=opportunity_key,
            occurrence_id=occurrence.occurrence_id,
            semantic_key=occurrence.semantic_key,
            object_id=occurrence.object_id,
            oracle_fragment=occurrence.oracle_fragment,
            cause_kind=cause_kind,
            cause_id=cause_id,
            cause_subject_ids=list(cause_subject_ids),
        )
        return witness

    @staticmethod
    def _event_number(event_id: str) -> int:
        try:
            prefix, number = event_id.split("-", 1)
            if prefix != "event":
                raise ValueError
            return int(number)
        except (TypeError, ValueError) as error:
            raise ValueError("opportunity event identity is malformed") from error

    def _validate_opportunity_applicability(
        self,
        occurrence: SemanticOccurrence,
        *,
        cause_kind: str,
        cause_id: str,
        cause_subject_ids: tuple[str, ...],
        historical: OpportunityWitness | None = None,
    ) -> tuple[str, int, tuple[str, ...], str | None]:
        """Validate source and cause applicability for one supported witness shape."""
        source = self._objects.get(occurrence.object_id)
        if not isinstance(source, (CardObject, Permanent)):
            raise ValueError("opportunity source identity is not registered")
        fragments = self._semantic_fragments(source.card)
        if (
            occurrence.fragment_index >= len(fragments)
            or fragments[occurrence.fragment_index] != occurrence.oracle_fragment
            or fragment_digest(occurrence.oracle_fragment) != occurrence.fragment_hash
        ):
            raise ValueError("opportunity fragment does not match authoritative card data")

        live = historical is None
        if live and occurrence.controller != source.controller:
            raise ValueError("opportunity source controller is not authoritative")
        source_zone = source.zone if live else historical.source_zone
        source_controller = source.controller if live else historical.source_controller
        subject_zones = (
            tuple(self._objects[subject_id].zone for subject_id in cause_subject_ids)
            if live and all(subject_id in self._objects for subject_id in cause_subject_ids)
            else (() if live else historical.cause_subject_zones)
        )
        if len(subject_zones) != len(cause_subject_ids):
            raise ValueError("opportunity references a nonexistent subject")

        fragment = occurrence.oracle_fragment
        event_kind: str | None = None
        if cause_kind == "rules_event":
            event = self._rules_events.get(cause_id)
            if event is None or event.subject_ids != cause_subject_ids:
                raise ValueError("opportunity references a fabricated or mismatched event")
            event_kind = event.kind.value
            if historical is not None and (
                historical.turn != event.turn
                or historical.step != event.step
                or historical.cause_event_kind != event_kind
            ):
                raise ValueError("opportunity event provenance is inconsistent")
            battlefield_authority = dict(event.battlefield_authority)
            if battlefield_authority.get(occurrence.object_id) != source_controller:
                raise ValueError("event does not prove authoritative source presence")
            self_etb = (
                event.kind is RulesEventKind.CREATURE_ENTERED
                and bool(re.match(r"^When .+ enters,", fragment))
                and occurrence.object_id in event.subject_ids
                and self._event_number(event.event_id) == occurrence.registration_event_cursor
            )
            alliance = (
                event.kind is RulesEventKind.CREATURE_ENTERED
                and fragment.startswith("Alliance — Whenever another creature you control enters,")
                and occurrence.object_id not in event.subject_ids
                and event.player_index == source_controller
                and self._event_number(event.event_id) > occurrence.registration_event_cursor
            )
            attacks = (
                event.kind is RulesEventKind.ATTACKERS_DECLARED
                and bool(re.match(r"^Whenever .+ attacks,", fragment))
                and occurrence.object_id in event.subject_ids
                and event.player_index == source_controller
                and event.step == TurnStep.DECLARE_ATTACKERS.value
                and self._event_number(event.event_id) > occurrence.registration_event_cursor
            )
            end_step_draw = (
                event.kind is RulesEventKind.BEGINNING_OF_END_STEP
                and self.interpreter.april_end_step_draw_semantic_coverage(source.card, fragment)
                is not None
                and occurrence.object_id in event.subject_ids
                and event.player_index == source_controller
                and event.active_player == source_controller
                and event.turn == occurrence.turn
                and event.step == TurnStep.END_STEP.value
                and self._event_number(event.event_id) > occurrence.registration_event_cursor
            )
            artifact_cast_token = (
                event.kind is RulesEventKind.SPELL_CAST
                and self.interpreter.ARTIFACT_CAST_TOKEN_TRIGGER.fullmatch(fragment) is not None
                and self.interpreter.token_semantic_coverage(source.card, fragment) is not None
                and self.interpreter.token_semantic_coverage(
                    source.card, fragment
                ).coverage.fully_supported
                and event.player_index == source_controller
                and event.source_id is not None
                and event.subject_ids == (event.source_id,)
                and event.card_type_line is not None
                and "Artifact" in self._card_types_from_type_line(event.card_type_line)
                and (occurrence.object_id, source_controller) in event.battlefield_authority
            )
            if not (self_etb or alliance or attacks or end_step_draw or artifact_cast_token):
                raise ValueError("event does not establish semantic applicability")
            if source_zone != "battlefield":
                raise ValueError("event opportunity source was not on the battlefield")
        elif cause_kind == "legal_action_context":
            match = re.match(
                r"^During your turn, you may cast creature spells with power or toughness "
                r"(?P<limit>\d+) or less from your graveyard\.",
                fragment,
            )
            step = self.step.value if live else historical.step
            turn = self.turn if live else historical.turn
            expected_id = f"legal-main:{turn}:{step}:{source_controller}:" + ",".join(
                cause_subject_ids
            )
            if (
                match is None
                or source_zone != "battlefield"
                or step not in {TurnStep.PRECOMBAT_MAIN.value, TurnStep.POSTCOMBAT_MAIN.value}
                or cause_id != expected_id
                or any(zone != "graveyard" for zone in subject_zones)
            ):
                raise ValueError("legal-action context does not establish applicability")
            if live:
                limit = int(match.group("limit"))
                if source_controller != self.active_player or any(
                    not isinstance(self._objects.get(subject_id), CardObject)
                    or not self._objects[subject_id].card.is_creature
                    or self._objects[subject_id].card.power is None
                    or self._objects[subject_id].card.toughness is None
                    or (
                        self._objects[subject_id].card.power > limit
                        and self._objects[subject_id].card.toughness > limit
                    )
                    for subject_id in cause_subject_ids
                ):
                    raise ValueError("graveyard subject does not satisfy the permission")
        elif cause_kind == "legal_block_context":
            step = self.step.value if live else historical.step
            expected_id = (
                f"block:{historical.turn if historical else self.turn}:{step}:"
                + ":".join(cause_subject_ids)
            )
            if (
                not fragment.startswith("Menace ")
                or len(cause_subject_ids) != 2
                or cause_subject_ids[0] != occurrence.object_id
                or source_zone != "battlefield"
                or any(zone != "battlefield" for zone in subject_zones)
                or step != TurnStep.DECLARE_BLOCKERS.value
                or cause_id != expected_id
            ):
                raise ValueError("block context does not establish applicability")
            if live and occurrence.object_id not in self._combat_attackers:
                raise ValueError("block context attacker is not in authoritative combat")
        elif cause_kind == "authoritative_context":
            context = next(
                (item for item in self.opportunity_contexts if item.context_id == cause_id), None
            )
            if context is None or context.source_id != occurrence.object_id:
                raise ValueError("opportunity context does not authenticate its source")
            if context.subject_ids != cause_subject_ids:
                raise ValueError("opportunity context subjects are mismatched")
            if historical is not None and (
                historical.turn != context.turn
                or historical.step != context.step
                or historical.controller != context.controller
            ):
                raise ValueError("opportunity context provenance is inconsistent")
            source_zone = occurrence.zone
            source_controller = context.controller
            subject_zones = context.subject_zones
            allowed = {
                "activation_available": ":" in fragment,
                "permanent_departed": bool(
                    re.search(r"leaves the battlefield|\bdies\b|put into a graveyard", fragment)
                ),
                "artifact_dependency": self._artifact_entry_dependency_shape(
                    fragment, source.card.name
                ),
                "stack_response": bool(
                    re.match(r"^Counter target (?:noncreature )?spell", fragment)
                ),
                "target_choice_available": self._unconstrained_creature_target_shape(fragment),
                "replacement_evaluation": bool(
                    re.search(r"\bwould\b|\binstead\b", fragment, re.IGNORECASE)
                ),
                "instruction_reached": occurrence.object_id in context.subject_ids,
            }
            if not allowed.get(context.context_kind, False):
                raise ValueError("opportunity context does not establish fragment applicability")
            if context.event_id is not None and context.event_id not in self._rules_events:
                raise ValueError("opportunity context event provenance is missing")
            if context.stack_object_id is not None and context.stack_object_id not in self._objects:
                raise ValueError("opportunity context stack provenance is missing")
            context_facts = dict(context.facts)
            if context.context_kind == "activation_available" and not (
                context.step in {TurnStep.PRECOMBAT_MAIN.value, TurnStep.POSTCOMBAT_MAIN.value}
                and context.source_id == context.subject_ids[0]
                and context.subject_zones
                and all(zone == "battlefield" for zone in context.subject_zones)
                and context_facts.get("timing") == context.step
                and (
                    context_facts.get("source_tap_required") == "false"
                    or context_facts.get("source_tapped") == "false"
                )
                and context_facts.get("mana_required") == str(len(context.subject_ids) - 1)
            ):
                raise ValueError("activation context facts do not prove availability")
            if context.context_kind == "permanent_departed" and not (
                context_facts.get("source_zone") == "battlefield"
                and context_facts.get("destination_zone")
                in {
                    "hand",
                    "library",
                    "graveyard",
                    "exile",
                }
                and context.subject_zones == ("former",)
            ):
                raise ValueError("departure context facts do not prove zone movement")
            if context.context_kind == "artifact_dependency":
                event = self._rules_events.get(context.event_id or "")
                mode = self._artifact_dependency_mode(fragment, source.card.name)
                event_artifacts = (
                    ()
                    if event is None
                    else tuple(
                        sorted(
                            object_id
                            for object_id, controller in event.battlefield_authority
                            if controller == context.controller
                            and "Artifact" in self._objects[object_id].card.type_line
                            and not (
                                mode == "self_other_artifact_count"
                                and object_id == context.source_id
                            )
                        )
                    )
                )
                if not (
                    mode in {"artifact_entry_trigger", "self_other_artifact_count"}
                    and context_facts.get("predicate") == mode
                    and (mode != "self_other_artifact_count" or "Artifact" in source.card.type_line)
                    and event is not None
                    and event.kind is RulesEventKind.CREATURE_ENTERED
                    and set(context.subject_ids).issubset(event.subject_ids)
                    and all(
                        "Artifact" in self._objects[subject_id].card.type_line
                        for subject_id in context.subject_ids
                    )
                    and context_facts.get("affected_object_id") == context.source_id
                    and context_facts.get("artifact_count") == str(len(event_artifacts))
                    and context_facts.get("counted_artifact_ids") == ",".join(event_artifacts)
                    and context_facts.get("excluded_source_id")
                    == (context.source_id if mode == "self_other_artifact_count" else "")
                ):
                    raise ValueError("artifact context facts do not prove its predicate")
            if context.context_kind == "stack_response" and not (
                source_zone == "hand"
                and context.stack_object_id in context.subject_ids
                and context.subject_zones == ("stack",)
                and context_facts.get("response_cost") == source.card.mana_cost
                and context_facts.get("target_is_creature") in {"true", "false"}
            ):
                raise ValueError("response context facts do not prove Stack availability")
            if context.context_kind == "target_choice_available" and not (
                context_facts.get("candidate_kind") == "battlefield_creature"
                and source_zone == "graveyard"
                and context.subject_ids
                and all(zone == "battlefield" for zone in context.subject_zones)
                and any(
                    prior.context_id == context_facts.get("instruction_context_id")
                    and prior.context_kind == "instruction_reached"
                    and prior.source_id == context.source_id
                    and prior.turn == context.turn
                    and prior.step == context.step
                    and dict(prior.facts).get("occurrence_id")
                    == context_facts.get("instruction_occurrence_id")
                    == occurrence.occurrence_id
                    for prior in self.opportunity_contexts
                )
            ):
                raise ValueError("target/choice context facts do not prove candidates")
            if context.context_kind == "replacement_evaluation" and not (
                context_facts.get("counter_type")
                and context_facts.get("quantity", "").isdecimal()
                and int(context_facts["quantity"]) > 0
                and context.subject_zones == ("battlefield",)
            ):
                raise ValueError("replacement context facts do not prove evaluation")
            if context.context_kind == "instruction_reached" and not (
                context_facts.get("instruction_source_zone") == "graveyard"
                and context.subject_ids == (context.source_id,)
                and context.subject_zones == ("graveyard",)
                and context_facts.get("occurrence_id") == occurrence.occurrence_id
                and context_facts.get("semantic_key") == occurrence.semantic_key
                and context_facts.get("fragment_hash") == occurrence.fragment_hash
                and context_facts.get("fragment_index") == str(occurrence.fragment_index)
            ):
                raise ValueError("instruction context facts do not prove resolution reach")
        else:
            raise ValueError("opportunity cause kind is unsupported")
        return source_zone, source_controller, subject_zones, event_kind

    def _witness_from_event(self, occurrence: SemanticOccurrence, event: RulesEvent) -> None:
        fragment = occurrence.oracle_fragment
        source_id = occurrence.object_id
        source = self._objects.get(source_id)
        source_is_live = isinstance(source, Permanent) and self.is_authoritative(
            source, "battlefield"
        )
        if event.kind is RulesEventKind.CREATURE_ENTERED:
            self_enters = (
                bool(re.match(r"^When .+ enters,", fragment)) and source_id in event.subject_ids
            )
            alliance = fragment.startswith(
                "Alliance — Whenever another creature you control enters,"
            )
            if self_enters or (
                alliance
                and source_is_live
                and event.player_index == source.controller
                and source_id not in event.subject_ids
            ):
                self._record_opportunity(
                    occurrence,
                    cause_kind="rules_event",
                    cause_id=event.event_id,
                    cause_subject_ids=event.subject_ids,
                )
        elif (
            (
                event.kind is RulesEventKind.ATTACKERS_DECLARED
                and bool(re.match(r"^Whenever .+ attacks,", fragment))
                and source_is_live
                and source_id in event.subject_ids
            )
            or (
                event.kind is RulesEventKind.BEGINNING_OF_END_STEP
                and self.interpreter.april_end_step_draw_semantic_coverage(source.card, fragment)
                is not None
                and source_is_live
                and event.player_index == occurrence.controller
                and event.active_player == occurrence.controller
                and event.turn == occurrence.turn
                and event.step == TurnStep.END_STEP.value
                and source_id in event.subject_ids
            )
            or (
                event.kind is RulesEventKind.SPELL_CAST
                and self.interpreter.ARTIFACT_CAST_TOKEN_TRIGGER.fullmatch(fragment) is not None
                and source_is_live
                and event.player_index == occurrence.controller
                and event.source_id is not None
                and event.subject_ids == (event.source_id,)
                and event.card_type_line is not None
                and "Artifact" in self._card_types_from_type_line(event.card_type_line)
                and (source_id, occurrence.controller) in event.battlefield_authority
            )
        ):
            if event.kind is RulesEventKind.SPELL_CAST:
                self._authenticate_original_rules_event(event)
            self._record_opportunity(
                occurrence,
                cause_kind="rules_event",
                cause_id=event.event_id,
                cause_subject_ids=event.subject_ids,
            )

    def _witness_from_existing_events(self, occurrence: SemanticOccurrence) -> None:
        """Join only the source's own just-completed ETB; never retroactively infer reach."""
        for event in self._rules_events.values():
            if (
                event.kind is RulesEventKind.CREATURE_ENTERED
                and occurrence.object_id in event.subject_ids
                and bool(re.match(r"^When .+ enters,", occurrence.oracle_fragment))
                and self._event_number(event.event_id) == occurrence.registration_event_cursor
            ):
                self._witness_from_event(occurrence, event)

    def _new_rules_event(
        self,
        kind: RulesEventKind,
        player_index: int,
        subject_ids: tuple[str, ...],
        *,
        source_id: str | None = None,
        target_player: int | None = None,
        amount: int | None = None,
        battlefield_authority: tuple[tuple[str, int], ...] | None = None,
        battlefield_characteristics: tuple[tuple[str, int, str], ...] | None = None,
        last_known_battlefield: tuple[tuple[str, int, str, bool], ...] = (),
        card_oracle_id: str | None = None,
        card_type_line: str | None = None,
    ) -> RulesEvent:
        event = RulesEvent(
            f"event-{self._next_event_number:06d}",
            kind,
            player_index,
            subject_ids,
            source_id,
            target_player,
            amount,
            self.turn,
            self.step.value,
            self.active_player,
            (
                tuple(
                    (permanent.object_id, permanent.controller)
                    for player in self.players
                    for permanent in player.battlefield
                )
                if battlefield_authority is None
                else battlefield_authority
            ),
            (
                self._battlefield_characteristics_snapshot()
                if battlefield_characteristics is None
                else battlefield_characteristics
            ),
            last_known_battlefield,
            card_oracle_id,
            card_type_line,
        )
        self._next_event_number += 1
        self._rules_events[event.event_id] = event
        self._rules_event_evidence.append(
            RulesEventEvidence(
                event.event_id,
                self._event_number(event.event_id),
                event.kind,
                event.player_index,
                event.subject_ids,
                event.source_id,
                event.target_player,
                event.amount,
                event.turn,
                event.step,
                event.active_player,
                event.battlefield_authority,
                event.battlefield_characteristics,
                event.last_known_battlefield,
                event.card_oracle_id,
                event.card_type_line,
            )
        )
        self.log(
            "rules_event",
            event_id=event.event_id,
            rules_event=event.kind.value,
            player=self.players[player_index].name,
            subject_ids=list(subject_ids),
            source_id=source_id,
            target_player=target_player,
            amount=amount,
            card_oracle_id=card_oracle_id,
            card_type_line=card_type_line,
            event_turn=event.turn,
            event_step=event.step,
            event_active_player=event.active_player,
            battlefield_authority=[
                {"object_id": object_id, "controller": controller}
                for object_id, controller in event.battlefield_authority
            ],
            battlefield_characteristics=[
                {
                    "object_id": object_id,
                    "controller": controller,
                    "type_line": type_line,
                }
                for object_id, controller, type_line in event.battlefield_characteristics
            ],
            last_known_battlefield=[
                {
                    "object_id": object_id,
                    "controller": controller,
                    "type_line": type_line,
                    "is_creature": is_creature,
                }
                for object_id, controller, type_line, is_creature in event.last_known_battlefield
            ],
        )
        for occurrence in tuple(self.semantic_occurrences):
            self._witness_from_event(occurrence, event)
        if kind is RulesEventKind.CREATURE_ENTERED:
            event_characteristics = {
                object_id: (controller, type_line)
                for object_id, controller, type_line in event.battlefield_characteristics
            }
            artifact_ids = tuple(
                subject_id
                for subject_id in subject_ids
                if subject_id in event_characteristics
                and "Artifact" in event_characteristics[subject_id][1]
            )
            if artifact_ids:
                for occurrence in tuple(self.semantic_occurrences):
                    source = self._objects.get(occurrence.object_id)
                    mode = (
                        None
                        if source is None
                        else self._artifact_dependency_mode(
                            occurrence.oracle_fragment, source.card.name
                        )
                    )
                    if (
                        mode is not None
                        and isinstance(source, Permanent)
                        and self.is_authoritative(source, "battlefield")
                        and source.controller == player_index
                        and (
                            mode != "self_other_artifact_count"
                            or "Artifact" in event_characteristics[source.object_id][1]
                        )
                    ):
                        counted_ids = tuple(
                            sorted(
                                object_id
                                for object_id, controller in event.battlefield_authority
                                if controller == player_index
                                and object_id in event_characteristics
                                and "Artifact" in event_characteristics[object_id][1]
                                and not (
                                    mode == "self_other_artifact_count"
                                    and object_id == source.object_id
                                )
                            )
                        )
                        self._new_opportunity_context(
                            "artifact_dependency",
                            controller=source.controller,
                            source_id=source.object_id,
                            subject_ids=artifact_ids,
                            facts=(
                                ("affected_object_id", source.object_id),
                                ("artifact_count", str(len(counted_ids))),
                                ("counted_artifact_ids", ",".join(counted_ids)),
                                (
                                    "excluded_source_id",
                                    source.object_id if mode == "self_other_artifact_count" else "",
                                ),
                                ("predicate", mode),
                            ),
                            event_id=event.event_id,
                        )
        return event

    def _authenticate_original_rules_event(self, event: RulesEvent) -> RulesEventEvidence:
        """Join one derived typed event back to its independent creation-time evidence."""
        records = [item for item in self._rules_event_evidence if item.event_id == event.event_id]
        ledger = [
            item
            for item in self.events
            if item.get("event") == "rules_event" and item.get("event_id") == event.event_id
        ]
        if len(records) != 1 or len(ledger) != 1:
            raise ValueError("rules event lacks unique original evidence")
        evidence = records[0]
        expected = (
            evidence.event_id,
            evidence.kind,
            evidence.player_index,
            evidence.subject_ids,
            evidence.source_id,
            evidence.target_player,
            evidence.amount,
            evidence.turn,
            evidence.step,
            evidence.active_player,
            evidence.battlefield_authority,
            evidence.battlefield_characteristics,
            evidence.last_known_battlefield,
            evidence.card_oracle_id,
            evidence.card_type_line,
        )
        actual = (
            event.event_id,
            event.kind,
            event.player_index,
            event.subject_ids,
            event.source_id,
            event.target_player,
            event.amount,
            event.turn,
            event.step,
            event.active_player,
            event.battlefield_authority,
            event.battlefield_characteristics,
            event.last_known_battlefield,
            event.card_oracle_id,
            event.card_type_line,
        )
        log = ledger[0]
        serialized_authority = tuple(
            (item.get("object_id"), item.get("controller"))
            for item in log.get("battlefield_authority", [])
        )
        serialized_characteristics = tuple(
            (
                item.get("object_id"),
                item.get("controller"),
                item.get("type_line"),
            )
            for item in log.get("battlefield_characteristics", [])
        )
        serialized_last_known = tuple(
            (
                item.get("object_id"),
                item.get("controller"),
                item.get("type_line"),
                item.get("is_creature"),
            )
            for item in log.get("last_known_battlefield", [])
        )
        if (
            expected != actual
            or evidence.event_cursor != self._event_number(event.event_id)
            or log.get("rules_event") != evidence.kind.value
            or log.get("subject_ids") != list(evidence.subject_ids)
            or log.get("source_id") != evidence.source_id
            or log.get("target_player") != evidence.target_player
            or log.get("amount") != evidence.amount
            or log.get("card_oracle_id") != evidence.card_oracle_id
            or log.get("card_type_line") != evidence.card_type_line
            or log.get("event_turn") != evidence.turn
            or log.get("event_step") != evidence.step
            or log.get("event_active_player") != evidence.active_player
            or serialized_authority != evidence.battlefield_authority
            or serialized_characteristics != evidence.battlefield_characteristics
            or serialized_last_known != evidence.last_known_battlefield
        ):
            raise ValueError("rules event disagrees with immutable original evidence")
        if event.kind is RulesEventKind.SPELL_CAST:
            cast_spell = (
                self._objects.get(event.subject_ids[0]) if len(event.subject_ids) == 1 else None
            )
            if (
                not isinstance(cast_spell, StackObject)
                or event.source_id != cast_spell.object_id
                or event.subject_ids != (cast_spell.object_id,)
                or event.player_index != cast_spell.controller
                or event.card_oracle_id != cast_spell.card.oracle_id
                or event.card_type_line != cast_spell.card.type_line
            ):
                raise ValueError("spell-cast event lacks its original card and caster identity")
        elif event.card_oracle_id is not None or event.card_type_line is not None:
            raise ValueError("non-cast rules event contains spell card identity")
        return evidence

    def deal_damage(
        self, transaction: DamageTransaction, *, defer_post_damage: bool = False
    ) -> RulesEvent:
        """Validate and atomically apply one bounded noncombat damage transaction."""
        if not isinstance(transaction, DamageTransaction):
            raise ValueError("damage requires a typed transaction")
        if transaction.controller not in range(2):
            raise ValueError("damage controller is invalid")
        if not isinstance(transaction.amount, int) or isinstance(transaction.amount, bool):
            raise ValueError("damage amount must be an integer")
        if transaction.amount <= 0:
            raise ValueError("damage amount must be positive")
        source = transaction.source
        source_authoritative = self.is_authoritative(
            source, "battlefield"
        ) or self.is_authoritative(source, "stack")
        if not source_authoritative and transaction.trigger_id is not None:
            trigger = self._triggers.get(transaction.trigger_id)
            source_authoritative = (
                isinstance(source, Permanent)
                and self._objects.get(source.object_id) is source
                and source.zone == "former"
                and trigger is not None
                and trigger.source_id == source.object_id
                and trigger.source_card is source.card
                and trigger.oracle_fragment == transaction.oracle_fragment
                and self._rules_events.get(trigger.event.event_id) is trigger.event
            )
        if not source_authoritative:
            raise ValueError("damage source is not authoritative")
        if transaction.controller != source.controller:
            raise ValueError("damage controller does not control its source")

        target: Permanent | None = None
        target_player = transaction.target_player
        if transaction.target_kind is DamageTargetKind.PLAYER:
            if target_player not in range(2) or transaction.target is not None:
                raise ValueError("damage player target is invalid")
        elif transaction.target_kind is DamageTargetKind.CREATURE:
            candidate = transaction.target
            if (
                not isinstance(candidate, Permanent)
                or not self.is_authoritative(candidate, "battlefield")
                or not candidate.card.is_creature
                or target_player is not None
            ):
                raise ValueError("damage creature target is invalid")
            target = candidate
        else:
            raise ValueError("damage target kind is unsupported")

        if target is not None:
            target.damage += transaction.amount
            subject_ids = (target.object_id,)
        else:
            assert target_player is not None
            self.players[target_player].life -= transaction.amount
            subject_ids = ()
        event = self._new_rules_event(
            RulesEventKind.DAMAGE_DEALT,
            transaction.controller,
            subject_ids,
            source_id=source.object_id,
            target_player=target_player,
            amount=transaction.amount,
        )
        self.log(
            "damage_dealt",
            event_id=event.event_id,
            source_id=source.object_id,
            source_card=source.card.name,
            target_id=None if target is None else target.object_id,
            target_player=(None if target_player is None else self.players[target_player].name),
            amount=transaction.amount,
            oracle_fragment=transaction.oracle_fragment,
            combat=False,
        )
        lifelink_applied = self.evaluated_lifelink(source)
        if lifelink_applied:
            self._apply_lifelink_result(
                source,
                transaction.amount,
                combat=False,
                damage_step=None,
                target_ids=subject_ids,
                target_players=(() if target_player is None else (target_player,)),
            )
        if not defer_post_damage:
            self.check_state_based_actions()
            self.check_life()
            if lifelink_applied:
                self._put_pending_triggers_on_stack()
                self._drain_triggered_abilities()
        return event

    def choose_hand_bottom_draw(
        self, player_index: int, program: HandBottomDrawProgram
    ) -> HandBottomDrawPlan:
        """Validate a private optional choice without mutating authoritative state."""
        if player_index not in range(2) or not isinstance(program, HandBottomDrawProgram):
            raise ValueError("hand-bottom Draw program is invalid")
        if not program.executable:
            raise ValueError("hand-bottom Draw program is not executable")
        player = self.players[player_index]
        hand_objects_before = tuple(player.hand)
        library_objects_before = tuple(player.library)
        hand_before = tuple(card.object_id for card in player.hand)
        library_before = tuple(card.object_id for card in player.library)
        view = HandBottomDrawViewV2(
            player_index,
            tuple((card.object_id, card.card.name) for card in player.hand),
            decision_context(self, player_index),
        )
        options = (HandBottomDrawOption(None),) + tuple(
            HandBottomDrawOption(card.object_id) for card in player.hand
        )
        try:
            choice = self.hand_bottom_draw_chooser(view, options)
            if not isinstance(choice, HandBottomDrawOption) or choice not in options:
                raise ValueError("hand-bottom Draw chooser must return one listed option")
            if (
                tuple(card.object_id for card in player.hand) != hand_before
                or tuple(card.object_id for card in player.library) != library_before
            ):
                raise ValueError("hand-bottom Draw choice mutated authoritative zones")
        except Exception:
            player.hand[:] = hand_objects_before
            player.library[:] = library_objects_before
            raise
        selected = None
        if choice.card_id is not None:
            selected = next(
                (card for card in player.hand if card.object_id == choice.card_id), None
            )
            if selected is None or not self.is_authoritative(selected, "hand"):
                raise ValueError("hand-bottom Draw selection is stale")
        return HandBottomDrawPlan(
            choice,
            selected,
            tuple(option.card_id for option in options),
            hand_before,
            library_before,
        )

    def commit_hand_bottom_draw(
        self,
        player_index: int,
        program: HandBottomDrawProgram,
        plan: HandBottomDrawPlan,
        *,
        source_id: str,
        oracle_fragment: str,
    ) -> HandBottomDrawEvidence:
        """Commit the selected move, then its conditional draw, in Oracle order."""
        if not isinstance(plan, HandBottomDrawPlan):
            raise ValueError("hand-bottom Draw plan is invalid")
        choice = plan.choice
        selected = plan.selected
        player = self.players[player_index]
        if (
            tuple(card.object_id for card in player.hand) != plan.pre_hand_ids
            or tuple(card.object_id for card in player.library) != plan.pre_library_ids
        ):
            raise ValueError("hand-bottom Draw plan became stale")
        if choice.card_id is None:
            event = self._new_rules_event(RulesEventKind.HAND_BOTTOM_DRAW, player_index, ())
            evidence = HandBottomDrawEvidence(
                event.event_id,
                player_index,
                source_id,
                oracle_fragment,
                plan.offered_choice_ids,
                plan.pre_hand_ids,
                plan.pre_library_ids,
                None,
                None,
                False,
                False,
                None,
                None,
                plan.pre_hand_ids,
                plan.pre_library_ids,
                True,
            )
        else:
            if selected is None or not self.is_authoritative(selected, "hand"):
                raise ValueError("hand-bottom Draw selected card became stale")
            bottom = self.move_object(
                selected,
                "library",
                reason="optional_hand_bottom_filter",
                library_position="bottom",
            )
            assert isinstance(bottom, CardObject)
            draw_source_id = player.library[-1].object_id
            assert program.draw_quantity is not None
            if not self.draw(player, program.draw_quantity):
                raise AssertionError("selected card guarantees a nonempty library")
            drawn = player.hand[-1]
            event = self._new_rules_event(
                RulesEventKind.HAND_BOTTOM_DRAW,
                player_index,
                (bottom.object_id, drawn.object_id),
                source_id=source_id,
            )
            evidence = HandBottomDrawEvidence(
                event.event_id,
                player_index,
                source_id,
                oracle_fragment,
                plan.offered_choice_ids,
                plan.pre_hand_ids,
                plan.pre_library_ids,
                choice.card_id,
                bottom.object_id,
                True,
                True,
                draw_source_id,
                drawn.object_id,
                tuple(card.object_id for card in player.hand),
                tuple(card.object_id for card in player.library),
                False,
            )
        self.hand_bottom_draw_evidence.append(evidence)
        self.log(
            "hand_bottom_draw_committed",
            event_id=evidence.event_id,
            player=player.name,
            source_id=source_id,
            oracle_fragment=oracle_fragment,
            offered_choice_ids=list(evidence.offered_choice_ids),
            pre_hand_ids=list(evidence.pre_hand_ids),
            pre_library_ids=list(evidence.pre_library_ids),
            selected_hand_id=evidence.selected_hand_id,
            library_bottom_id=evidence.library_bottom_id,
            movement_succeeded=evidence.movement_succeeded,
            conditional_draw_performed=evidence.conditional_draw_performed,
            drawn_library_id=evidence.drawn_library_id,
            drawn_hand_id=evidence.drawn_hand_id,
            post_hand_ids=list(evidence.post_hand_ids),
            post_library_ids=list(evidence.post_library_ids),
            declined=evidence.declined,
        )
        return evidence

    def choose_discard_draw(
        self, player_index: int, program: DiscardDrawProgram
    ) -> DiscardDrawPlan:
        """Obtain and validate the optional discard at resolution time."""
        if player_index not in range(2) or not isinstance(program, DiscardDrawProgram):
            raise ValueError("discard/Draw program is invalid")
        if not program.executable:
            raise ValueError("discard/Draw program is not executable")
        player = self.players[player_index]
        hand_objects = tuple(player.hand)
        library_objects = tuple(player.library)
        graveyard_objects = tuple(player.graveyard)
        hand_ids = tuple(card.object_id for card in hand_objects)
        library_ids = tuple(card.object_id for card in library_objects)
        graveyard_ids = tuple(card.object_id for card in graveyard_objects)
        view = DiscardDrawViewV2(
            player_index,
            tuple((card.object_id, card.card.name) for card in player.hand),
            decision_context(self, player_index),
        )
        options = tuple(DiscardDrawOption(card.object_id) for card in player.hand)
        if program.optional or not options:
            options = (DiscardDrawOption(None),) + options
        chooser = self.draw_discard_chooser if program.draw_first else self.discard_draw_chooser
        anchors = [
            (obj, dict(vars(obj))) for obj in (*hand_objects, *library_objects, *graveyard_objects)
        ]
        registry = dict(self._objects)

        self._mandatory_discard_choice_active = program.draw_first
        try:
            choice = chooser(view, options)
            if not isinstance(choice, DiscardDrawOption) or choice not in options:
                raise ValueError("discard/Draw chooser must return one listed option")
            if (
                tuple(player.hand) != hand_objects
                or tuple(player.library) != library_objects
                or tuple(player.graveyard) != graveyard_objects
            ):
                raise ValueError("discard/Draw choice mutated authoritative zones")
            if program.draw_first and (
                self._objects != registry
                or any(
                    vars(obj) != state or obj.card is not state["card"] for obj, state in anchors
                )
                or any(not self.is_authoritative(obj, "hand") for obj in hand_objects)
            ):
                raise ValueError("discard/Draw choice changed authoritative identity")
        except Exception:
            player.hand[:] = hand_objects
            player.library[:] = library_objects
            player.graveyard[:] = graveyard_objects
            if program.draw_first:
                self._objects.clear()
                self._objects.update(registry)
                for obj, state in anchors:
                    vars(obj).clear()
                    vars(obj).update(state)
            raise
        finally:
            self._mandatory_discard_choice_active = False
        selected = (
            None
            if choice.card_id is None
            else next((card for card in player.hand if card.object_id == choice.card_id), None)
        )
        if choice.card_id is not None and (
            selected is None or not self.is_authoritative(selected, "hand")
        ):
            raise ValueError("discard/Draw selection is stale")
        return DiscardDrawPlan(
            choice,
            selected,
            tuple(option.card_id for option in options),
            hand_ids,
            library_ids,
            graveyard_ids,
        )

    def commit_discard_draw(
        self,
        player_index: int,
        program: DiscardDrawProgram,
        plan: DiscardDrawPlan,
        *,
        trigger: TriggeredAbilityObject,
    ) -> DiscardDrawEvidence:
        """Commit Discard then its dependent Draw in authoritative instruction order."""
        if not isinstance(plan, DiscardDrawPlan) or not program.executable or program.draw_first:
            raise ValueError("discard/Draw plan is invalid")
        provenance = self._discard_draw_attack_provenance(trigger)
        if trigger.controller != player_index:
            raise ValueError("discard/Draw trigger controller is mismatched")
        player = self.players[player_index]
        if (
            tuple(card.object_id for card in player.hand) != plan.pre_hand_ids
            or tuple(card.object_id for card in player.library) != plan.pre_library_ids
            or tuple(card.object_id for card in player.graveyard) != plan.pre_graveyard_ids
        ):
            raise ValueError("discard/Draw plan became stale")
        selected = plan.selected
        discarded_id = None
        pre_draw_top = None
        drawn_id = None
        movement_succeeded = False
        draw_performed = False
        if plan.choice.card_id is not None:
            if selected is None or not self.is_authoritative(selected, "hand"):
                raise ValueError("discard/Draw selected card became stale")
            discarded = self.move_object(selected, "graveyard", reason="optional_discard")
            assert isinstance(discarded, CardObject)
            discarded_id = discarded.object_id
            movement_succeeded = True
            pre_draw_top = player.library[-1].object_id if player.library else None
            assert program.draw_quantity is not None
            draw_performed = self.draw(player, program.draw_quantity)
            if draw_performed:
                drawn_id = player.hand[-1].object_id
        event = self._new_rules_event(
            RulesEventKind.DISCARD_DRAW,
            player_index,
            tuple(object_id for object_id in (discarded_id, drawn_id) if object_id is not None),
            source_id=trigger.source_id,
        )
        evidence = DiscardDrawEvidence(
            event.event_id,
            player_index,
            provenance,
            trigger.object_id,
            trigger.source_id,
            trigger.oracle_fragment,
            plan.offered_choice_ids,
            plan.pre_hand_ids,
            plan.pre_library_ids,
            plan.pre_graveyard_ids,
            plan.choice.card_id,
            discarded_id,
            movement_succeeded,
            draw_performed,
            pre_draw_top,
            drawn_id,
            tuple(card.object_id for card in player.hand),
            tuple(card.object_id for card in player.library),
            tuple(card.object_id for card in player.graveyard),
            plan.choice.card_id is None,
        )
        self.discard_draw_evidence.append(evidence)
        self.log(
            "discard_draw_committed",
            event_id=evidence.event_id,
            attack_event_id=provenance.event_id,
            attack_event_kind=provenance.event_kind.value,
            attack_subject_ids=list(provenance.subject_ids),
            attack_turn=provenance.turn,
            attack_step=provenance.step,
            stack_object_id=trigger.object_id,
            source_id=trigger.source_id,
            player=player.name,
            oracle_fragment=trigger.oracle_fragment,
            selected_hand_id=evidence.selected_hand_id,
            discarded_graveyard_id=evidence.discarded_graveyard_id,
            movement_succeeded=evidence.movement_succeeded,
            conditional_draw_performed=evidence.conditional_draw_performed,
            pre_draw_top_id=evidence.pre_draw_top_id,
            drawn_hand_id=evidence.drawn_hand_id,
            declined=evidence.declined,
        )
        return evidence

    def _validate_etb_draw_discard_trigger(self, ability: TriggeredAbilityObject) -> None:
        if not self._priority_resolution_in_progress and (
            self.priority_state is None or not self.priority_state.resolution_pending
        ):
            raise ValueError("ETB Draw/discard requires Priority resolution")
        anchor = self._draw_discard_anchors.get(ability.object_id)
        if anchor is None:
            raise ValueError("ETB Draw/discard lacks Stack provenance")
        original, trigger, source, card = anchor
        self._authenticate_original_rules_event(ability.event)
        if (
            ability is not original
            or self._objects.get(ability.object_id) is not ability
            or self._triggers.get(ability.trigger_id) is not trigger
            or self._objects.get(trigger.source_id) is not source
            or source.card is not card
            or source.object_id != trigger.source_id
            or source.zone not in {"battlefield", "former"}
            or ability.source_card is not card
            or ability.source_id != trigger.source_id
            or ability.controller != trigger.controller
            or ability.oracle_fragment != trigger.oracle_fragment
            or ability.effect is not TriggerEffect.ETB_DRAW_DISCARD
            or ability.event is not trigger.event
            or self._rules_events.get(trigger.event.event_id) is not trigger.event
            or ability.trigger_id in self._draw_discard_consumed
            or self.interpreter.etb_draw_discard_semantic_coverage(card, ability.oracle_fragment)
            is None
        ):
            raise ValueError("ETB Draw/discard trigger provenance is invalid or consumed")

    def _resolve_etb_draw_discard(self, ability: TriggeredAbilityObject) -> None:
        self._validate_etb_draw_discard_trigger(ability)
        if ability.zone != "former":
            raise ValueError("ETB Draw/discard requires Priority resolution")
        self._draw_discard_consumed.add(ability.trigger_id)
        semantics = self.interpreter.etb_draw_discard_semantic_coverage(
            ability.source_card, ability.oracle_fragment
        )
        assert semantics is not None
        player = self.players[ability.controller]
        hand_before = tuple(obj.object_id for obj in player.hand)
        library_before = tuple(obj.object_id for obj in player.library)
        graveyard_before = tuple(obj.object_id for obj in player.graveyard)
        start_cursor = len(self.events)
        draw_succeeded = self.draw(player, 1)
        drawn_id = player.hand[-1].object_id if draw_succeeded else None
        plan = self.choose_discard_draw(ability.controller, semantics.program)
        discarded_id = None
        if plan.selected is not None:
            discarded = self.move_object(plan.selected, "graveyard", reason="mandatory_discard")
            discarded_id = discarded.object_id
        self.log(
            "etb_draw_discard_committed",
            event_id=ability.event.event_id,
            trigger_id=ability.trigger_id,
            stack_object_id=ability.object_id,
            source_id=ability.source_id,
            controller=ability.controller,
            oracle_fragment=ability.oracle_fragment,
            start_event_cursor=start_cursor,
            pre_hand_ids=list(hand_before),
            pre_library_ids=list(library_before),
            pre_graveyard_ids=list(graveyard_before),
            draw_succeeded=draw_succeeded,
            drawn_library_id=library_before[-1] if library_before else None,
            drawn_hand_id=drawn_id,
            post_draw_hand_ids=list(plan.pre_hand_ids),
            offered_choice_ids=list(plan.offered_choice_ids),
            selected_hand_id=plan.choice.card_id,
            discarded_graveyard_id=discarded_id,
            post_hand_ids=[obj.object_id for obj in player.hand],
            post_library_ids=[obj.object_id for obj in player.library],
            post_graveyard_ids=[obj.object_id for obj in player.graveyard],
            failed_draw_pending=player.failed_draw_pending,
        )

    def _validate_combat_draw_discard_trigger(self, ability: TriggeredAbilityObject) -> None:
        if not self._priority_resolution_in_progress and (
            self.priority_state is None or not self.priority_state.resolution_pending
        ):
            raise ValueError("combat Draw/discard requires Priority resolution")
        anchor = self._combat_draw_discard_anchors.get(ability.object_id)
        if anchor is None:
            raise ValueError("combat Draw/discard lacks Stack provenance")
        original, trigger, source, card = anchor
        event = ability.event
        self._authenticate_original_rules_event(event)
        if (
            ability is not original
            or self._objects.get(ability.object_id) is not ability
            or self._triggers.get(ability.trigger_id) is not trigger
            or self._objects.get(trigger.source_id) is not source
            or source.card is not card
            or source.zone not in {"battlefield", "former"}
            or ability.source_card is not card
            or ability.source_id != source.object_id
            or ability.controller != trigger.controller
            or ability.oracle_fragment != trigger.oracle_fragment
            or ability.effect is not TriggerEffect.COMBAT_DAMAGE_DRAW_DISCARD
            or event is not trigger.event
            or self._rules_events.get(event.event_id) is not event
            or event.kind is not RulesEventKind.COMBAT_DAMAGE_TO_PLAYER
            or event.source_id != source.object_id
            or event.subject_ids != (source.object_id,)
            or event.player_index != ability.controller
            or event.target_player != 1 - ability.controller
            or event.amount is None
            or event.amount <= 0
            or ability.trigger_id in self._combat_draw_discard_consumed
            or self.interpreter.combat_damage_draw_discard_semantic_coverage(
                card, ability.oracle_fragment
            )
            is None
        ):
            raise ValueError("combat Draw/discard trigger provenance is invalid or consumed")

    def _resolve_combat_draw_discard(self, ability: TriggeredAbilityObject) -> None:
        self._validate_combat_draw_discard_trigger(ability)
        if ability.zone != "former":
            raise ValueError("combat Draw/discard requires Priority resolution")
        self._combat_draw_discard_consumed.add(ability.trigger_id)
        amount = ability.event.amount
        assert amount is not None and amount > 0
        player = self.players[ability.controller]
        hand_before = tuple(card.object_id for card in player.hand)
        library_before = tuple(card.object_id for card in player.library)
        graveyard_before = tuple(card.object_id for card in player.graveyard)
        cursor = len(self.events)
        draw_succeeded = self.draw(player, amount)
        plan = self.choose_discard_draw(
            ability.controller, DiscardDrawProgram(1, amount, False, False, draw_first=True)
        )
        discarded_id = None
        if plan.selected is not None:
            discarded_id = self.move_object(
                plan.selected, "graveyard", reason="mandatory_discard"
            ).object_id
        self.log(
            "combat_draw_discard_committed",
            event_id=ability.event.event_id,
            trigger_id=ability.trigger_id,
            stack_object_id=ability.object_id,
            source_id=ability.source_id,
            controller=ability.controller,
            target_player=ability.event.target_player,
            damage=amount,
            oracle_fragment=ability.oracle_fragment,
            start_event_cursor=cursor,
            pre_hand_ids=list(hand_before),
            pre_library_ids=list(library_before),
            pre_graveyard_ids=list(graveyard_before),
            draw_succeeded=draw_succeeded,
            drawn_count=len(library_before) - len(player.library),
            post_draw_hand_ids=list(plan.pre_hand_ids),
            offered_choice_ids=list(plan.offered_choice_ids),
            selected_hand_id=plan.choice.card_id,
            discarded_graveyard_id=discarded_id,
            post_hand_ids=[card.object_id for card in player.hand],
            post_library_ids=[card.object_id for card in player.library],
            post_graveyard_ids=[card.object_id for card in player.graveyard],
            failed_draw_pending=player.failed_draw_pending,
        )

    def _resolve_etb_mill_draw_discard(self, ability: TriggeredAbilityObject) -> None:
        anchor = self._mill_draw_discard_anchors.get(ability.object_id)
        semantics = self.interpreter.etb_mill_draw_discard_semantic_coverage(
            ability.source_card, ability.oracle_fragment
        )
        if (
            anchor is None
            or ability.zone != "former"
            or ability.trigger_id in self._mill_draw_discard_consumed
            or semantics is None
            or not semantics.coverage.fully_supported
        ):
            raise ValueError("ETB mill/draw/discard trigger provenance is invalid or consumed")
        source, trigger = anchor
        if source.card is not ability.source_card or trigger.event is not ability.event:
            raise ValueError("ETB mill/draw/discard source was relinked")
        self._mill_draw_discard_consumed.add(ability.trigger_id)
        player = self.players[ability.controller]
        library_before = tuple(card.object_id for card in player.library)
        hand_before = tuple(card.object_id for card in player.hand)
        graveyard_before = tuple(card.object_id for card in player.graveyard)
        milled = []
        for _ in range(min(semantics.program.mill_quantity, len(player.library))):
            moved = self.move_object(player.library[-1], "graveyard", reason="etb_mill")
            milled.append(moved.object_id)
        draw_count = semantics.program.draw_quantity or 0
        draw_succeeded = self.draw(player, draw_count)
        discard_count = min(semantics.program.discard_quantity or 0, len(player.hand))
        discarded = []
        for card in tuple(player.hand[:discard_count]):
            moved = self.move_object(card, "graveyard", reason="etb_mandatory_discard")
            discarded.append(moved.object_id)
        self.log(
            "etb_mill_draw_discard_committed",
            event_id=ability.event.event_id,
            trigger_id=ability.trigger_id,
            stack_object_id=ability.object_id,
            source_id=ability.source_id,
            controller=ability.controller,
            oracle_fragment=ability.oracle_fragment,
            library_before=list(library_before),
            hand_before=list(hand_before),
            graveyard_before=list(graveyard_before),
            milled_ids=milled,
            draw_count=draw_count,
            draw_succeeded=draw_succeeded,
            discarded_ids=discarded,
            library_after=[card.object_id for card in player.library],
            hand_after=[card.object_id for card in player.hand],
            graveyard_after=[card.object_id for card in player.graveyard],
        )

    @staticmethod
    def validate_draw_discard_snapshot_evidence(snapshot: dict[str, object]) -> None:
        """Reconstruct the bounded ETB transaction from independent event records."""
        events = snapshot.get("events", [])
        committed = [
            (i, e) for i, e in enumerate(events) if e.get("event") == "etb_draw_discard_committed"
        ]
        resolutions = [
            e
            for e in events
            if e.get("event") == "trigger_resolved" and e.get("effect") == "etb_draw_discard"
        ]
        if len(committed) != len(resolutions):
            raise ValueError("ETB Draw/discard evidence lacks a unique resolution")
        seen = set()
        for cursor, item in committed:
            try:
                stack_id = item["stack_object_id"]
                assert stack_id not in seen
                seen.add(stack_id)
                source_id, event_id = item["source_id"], item["event_id"]
                controller = item["controller"]
                assert controller in (0, 1)
                entry = [
                    (i, e)
                    for i, e in enumerate(events[:cursor])
                    if e.get("event") == "rules_event" and e.get("event_id") == event_id
                ]
                assert len(entry) == 1
                entry_cursor, entry_event = entry[0]
                assert entry_event["rules_event"] == "creature_entered"
                assert entry_event["subject_ids"] == [source_id]
                assert {"object_id": source_id, "controller": controller} in entry_event[
                    "battlefield_authority"
                ]
                pending = [
                    (i, e)
                    for i, e in enumerate(events[:cursor])
                    if e.get("event") == "trigger_pending"
                    and e.get("trigger_id") == item["trigger_id"]
                ]
                stacked = [
                    (i, e)
                    for i, e in enumerate(events[:cursor])
                    if e.get("event") == "trigger_stacked" and e.get("stack_object_id") == stack_id
                ]
                permitted = [
                    (i, e)
                    for i, e in enumerate(events[:cursor])
                    if e.get("event") == "stack_resolution_permitted"
                    and e.get("stack_object_id") == stack_id
                ]
                resolved = [
                    (i, e)
                    for i, e in enumerate(events)
                    if e.get("event") == "trigger_resolved" and e.get("stack_object_id") == stack_id
                ]
                assert len(pending) == len(stacked) == len(permitted) == len(resolved) == 1
                pending_cursor, pending_event = pending[0]
                stacked_cursor, stacked_event = stacked[0]
                permitted_cursor, permission = permitted[0]
                resolved_cursor, resolution = resolved[0]
                assert pending_event["event_id"] == stacked_event["event_id"] == event_id
                assert stacked_event["trigger_id"] == item["trigger_id"]
                assert pending_event["oracle_fragment"] == item["oracle_fragment"]
                assert (
                    pending_event["controller"]
                    == stacked_event["controller"]
                    == entry_event["player"]
                )
                assert resolution["event_id"] == event_id and resolution["source_id"] == source_id
                assert resolution["trigger_id"] == item["trigger_id"]
                assert resolution["oracle_fragment"] == item["oracle_fragment"]
                assert resolution["effect"] == "etb_draw_discard"
                start = item["start_event_cursor"]
                assert (
                    entry_cursor
                    < pending_cursor
                    < stacked_cursor
                    < permitted_cursor
                    < start
                    <= cursor
                    < resolved_cursor
                )
                passes = [
                    e
                    for e in events[stacked_cursor:permitted_cursor]
                    if e.get("event") == "priority_passed"
                    and e.get("priority_epoch") == permission["priority_epoch"]
                ]
                assert len(passes) >= 2 and passes[-1]["resolution_pending"] is True
                assert {passes[-1]["player_index"], passes[-2]["player_index"]} == {0, 1}
                steps = events[start:cursor]
                before_hand = item["pre_hand_ids"]
                before_library = item["pre_library_ids"]
                before_graveyard = item["pre_graveyard_ids"]
                assert len(set(before_hand + before_library + before_graveyard)) == len(
                    before_hand + before_library + before_graveyard
                )
                if before_library:
                    assert item["draw_succeeded"] is True
                    assert item["drawn_library_id"] == before_library[-1]
                    drawn = item["drawn_hand_id"]
                    assert drawn and drawn not in before_hand + before_library + before_graveyard
                    assert steps[0]["event"] == "zone_changed" and steps[0]["reason"] == "draw"
                    assert steps[0]["source_object_id"] == before_library[-1]
                    assert steps[0]["destination_object_id"] == drawn
                    assert (
                        steps[0]["source_zone"] == "library"
                        and steps[0]["destination_zone"] == "hand"
                    )
                    assert steps[1]["event"] == "card_drawn"
                    assert steps[1]["player"] == entry_event["player"]
                    post_draw = before_hand + [drawn]
                    assert item["post_library_ids"] == before_library[:-1]
                    draw_end = 2
                else:
                    assert item["draw_succeeded"] is False
                    assert item["drawn_library_id"] is None and item["drawn_hand_id"] is None
                    assert steps[0]["event"] == "draw_failed"
                    assert steps[0]["player"] == entry_event["player"]
                    assert steps[0]["state_based_action_pending"] is True
                    assert item["failed_draw_pending"] is True
                    assert item["post_library_ids"] == []
                    post_draw = before_hand
                    draw_end = 1
                assert item["post_draw_hand_ids"] == post_draw
                selected, discarded = item["selected_hand_id"], item["discarded_graveyard_id"]
                if post_draw:
                    assert item["offered_choice_ids"] == post_draw and selected in post_draw
                    assert (
                        discarded
                        and discarded
                        not in before_hand + before_library + before_graveyard + post_draw
                    )
                    movement = steps[draw_end]
                    assert (
                        movement["event"] == "zone_changed"
                        and movement["reason"] == "mandatory_discard"
                    )
                    assert (
                        movement["source_zone"] == "hand"
                        and movement["destination_zone"] == "graveyard"
                    )
                    assert (
                        movement["source_object_id"] == selected
                        and movement["destination_object_id"] == discarded
                    )
                    assert item["post_hand_ids"] == [x for x in post_draw if x != selected]
                    assert item["post_graveyard_ids"] == before_graveyard + [discarded]
                    assert len(steps) == draw_end + 1
                else:
                    assert selected is None and discarded is None
                    assert item["offered_choice_ids"] == [None]
                    assert item["post_hand_ids"] == []
                    assert item["post_graveyard_ids"] == before_graveyard
                    assert len(steps) == draw_end
            except (AssertionError, KeyError, IndexError, TypeError) as error:
                raise ValueError("ETB Draw/discard evidence does not reconstruct") from error

    def _discard_draw_attack_provenance(
        self, trigger: TriggeredAbilityObject
    ) -> AttackTriggerProvenance:
        """Validate and freeze the attack event carried by one authoritative trigger."""
        if (
            not isinstance(trigger, TriggeredAbilityObject)
            or self._objects.get(trigger.object_id) is not trigger
            or trigger.zone != "former"
            or trigger.effect is not TriggerEffect.DISCARD_DRAW
            or any(
                evidence.stack_object_id == trigger.object_id
                for evidence in self.discard_draw_evidence
            )
        ):
            raise ValueError("discard/Draw provenance requires its resolving trigger object")
        event = trigger.event
        if (
            event.kind is not RulesEventKind.ATTACKERS_DECLARED
            or event.step != TurnStep.DECLARE_ATTACKERS.value
            or event.player_index != trigger.controller
            or event.active_player != trigger.controller
            or event.subject_ids.count(trigger.source_id) != 1
        ):
            raise ValueError("discard/Draw trigger has mismatched attack provenance")
        return AttackTriggerProvenance(
            event.event_id,
            event.kind,
            event.player_index,
            event.subject_ids,
            trigger.source_id,
            trigger.controller,
            event.turn,
            event.step,
            event.active_player,
        )

    @staticmethod
    def legal_scry_options(inspected: tuple[CardObject, ...]) -> tuple[ScryOption, ...]:
        """Enumerate every partition and ordering without exposing authoritative objects."""
        object_ids = tuple(card.object_id for card in inspected)
        options = {
            ScryOption(order[:top_count], order[top_count:])
            for order in permutations(object_ids)
            for top_count in range(len(object_ids) + 1)
        }
        if not object_ids:
            options.add(ScryOption((), ()))
        return tuple(sorted(options, key=lambda option: (option.top_ids, option.bottom_ids)))

    def scry(
        self,
        player_index: int,
        program: ScryProgram,
        *,
        source_card: str,
        oracle_fragment: str,
        source_id: str | None = None,
    ) -> ScryOption:
        """Transactionally perform one fixed-number Scry using authoritative library objects."""
        if player_index not in range(2):
            raise ValueError("Scry player is invalid")
        if not isinstance(program, ScryProgram) or not program.executable:
            raise ValueError("Scry program is not executable")
        assert program.amount is not None
        library = self.players[player_index].library
        inspected = tuple(reversed(library[-min(program.amount, len(library)) :]))
        before = tuple(library)
        view = ScryViewV2(
            player_index,
            program.amount,
            tuple((card.object_id, card.card.name) for card in inspected),
            decision_context(self, player_index),
            tuple(describe_card(card.object_id, card.card) for card in inspected),
        )
        options = self.legal_scry_options(inspected)
        try:
            choice = self.scry_chooser(view, options)

            if not isinstance(choice, ScryOption) or choice not in options:
                raise ValueError("Scry chooser must return one listed option")
            if tuple(library) != before or any(
                self._objects.get(card.object_id) is not card
                or not self.is_authoritative(card, "library")
                for card in inspected
            ):
                raise ValueError("Scry library or inspected identity became stale")
            selected_ids = choice.top_ids + choice.bottom_ids
            if len(set(selected_ids)) != len(inspected) or set(selected_ids) != {
                card.object_id for card in inspected
            }:
                raise ValueError("Scry choice must contain each inspected card exactly once")
        except Exception:
            library[:] = before
            raise

        by_id = {card.object_id: card for card in inspected}
        inspected_identities = {id(card) for card in inspected}
        uninspected = [card for card in library if id(card) not in inspected_identities]
        replacement = (
            [by_id[object_id] for object_id in choice.bottom_ids]
            + uninspected
            + [by_id[object_id] for object_id in reversed(choice.top_ids)]
        )
        if len(replacement) != len(before) or {id(card) for card in replacement} != {
            id(card) for card in before
        }:
            raise AssertionError("Scry transaction changed library membership")
        library[:] = replacement

        event = self._new_rules_event(
            RulesEventKind.SCRIED,
            player_index,
            tuple(card.object_id for card in inspected),
        )
        evidence = ScryEvidence(
            event.event_id,
            player_index,
            program.amount,
            tuple(card.object_id for card in inspected),
            choice.top_ids,
            choice.bottom_ids,
            source_card,
            oracle_fragment,
            source_id,
        )
        self.scry_evidence.append(evidence)
        self.log(
            "scry_committed",
            event_id=evidence.event_id,
            player=self.players[player_index].name,
            requested=evidence.requested,
            inspected=len(evidence.inspected_ids),
            inspected_ids=list(evidence.inspected_ids),
            top_ids=list(evidence.top_ids),
            bottom_ids=list(evidence.bottom_ids),
            source_card=evidence.source_card,
            source_id=evidence.source_id,
            oracle_fragment=evidence.oracle_fragment,
        )
        return choice

    def _validate_permanent_left_counter_provenance(
        self,
        *,
        controller: int,
        source_id: str,
        source_card: CardFact,
        oracle_fragment: str,
        event: RulesEvent,
        trigger_id: str | None = None,
    ) -> Permanent | None:
        """Authenticate the exact source and departed permanent from frozen leave evidence."""
        source = self._objects.get(source_id)
        coverage = self.interpreter.permanent_left_self_counter_semantic_coverage(
            source_card, oracle_fragment
        )
        last_known = {item[0]: item for item in event.last_known_battlefield}
        departed_id = event.subject_ids[0] if len(event.subject_ids) == 1 else None
        departure_records = [
            item
            for item in self.events
            if item.get("event") == "zone_changed"
            and item.get("source_object_id") == departed_id
            and item.get("source_zone") == "battlefield"
            and item.get("destination_zone") != "battlefield"
        ]
        source_lki = last_known.get(source_id)
        departed_lki = last_known.get(departed_id or "")
        trigger = None if trigger_id is None else self._triggers.get(trigger_id)
        if (
            coverage is None
            or not coverage.fully_supported
            or event.kind is not RulesEventKind.PERMANENT_LEFT
            or self._rules_events.get(event.event_id) is not event
            or event.source_id != departed_id
            or departed_id is None
            or departed_id == source_id
            or len(departure_records) != 1
            or source_lki is None
            or departed_lki is None
            or source_lki[1] != controller
            or not source_lki[2]
            or not departed_lki[2]
            or (source_id, controller) not in event.battlefield_authority
            or (departed_id, departed_lki[1]) not in event.battlefield_authority
            or not isinstance(source, Permanent)
            or source.card is not source_card
            or source.zone not in {"battlefield", "former"}
            or (
                trigger_id is not None
                and (
                    trigger is None
                    or trigger.controller != controller
                    or trigger.source_id != source_id
                    or trigger.source_card is not source_card
                    or trigger.oracle_fragment != oracle_fragment
                    or trigger.effect is not TriggerEffect.PERMANENT_LEFT_SELF_COUNTER
                    or trigger.event is not event
                )
            )
        ):
            raise ValueError("permanent-left counter trigger has mismatched provenance")
        return source if self.is_authoritative(source, "battlefield") else None

    def _paramecia_fragment(self, card: CardFact) -> str | None:
        target = (
            "When this creature dies, you may exile it. When you do, put target creature card "
            "from your graveyard on top of your library."
        )
        return next(
            (fragment for fragment in self.interpreter.fragments(card) if fragment == target), None
        )

    def _enqueue_trigger(
        self,
        event: RulesEvent,
        source: Permanent,
        fragment: str,
        effect: TriggerEffect,
    ) -> None:
        if effect is TriggerEffect.CREATE_TOKEN and event.kind is RulesEventKind.SPELL_CAST:
            self._authenticate_original_rules_event(event)
            coverage = self.interpreter.token_semantic_coverage(source.card, fragment)
            if (
                coverage is None
                or not coverage.fully_supported
                or self._rules_events.get(event.event_id) is not event
                or not self.is_authoritative(source, "battlefield")
                or event.player_index != source.controller
                or event.card_type_line is None
                or "Artifact" not in self._card_types_from_type_line(event.card_type_line)
                or event.source_id is None
                or event.subject_ids != (event.source_id,)
                or (source.object_id, source.controller) not in event.battlefield_authority
                or fragment not in self.interpreter.fragments(source.rules_card)
                or self.interpreter.ARTIFACT_CAST_TOKEN_TRIGGER.fullmatch(fragment) is None
            ):
                raise ValueError("artifact-cast token trigger has invalid event provenance")
            if any(
                trigger.event is event
                and trigger.source_id == source.object_id
                and trigger.source_card is source.card
                and trigger.oracle_fragment == fragment
                and trigger.effect is effect
                for trigger in self._triggers.values()
            ):
                return
            occurrence = self._register_semantic_occurrence(source, source.controller, fragment, ())
            self._witness_from_event(occurrence, event)
        if effect is TriggerEffect.APRIL_END_STEP_DRAW:
            self._authenticate_original_rules_event(event)
            coverage = self.interpreter.april_end_step_draw_semantic_coverage(source.card, fragment)
            if (
                coverage is None
                or not coverage.fully_supported
                or not self.is_authoritative(source, "battlefield")
                or self._rules_events.get(event.event_id) is not event
                or event.kind is not RulesEventKind.BEGINNING_OF_END_STEP
                or event.player_index != source.controller
                or event.active_player != source.controller
                or event.turn != self.turn
                or event.step != TurnStep.END_STEP.value
                or source.object_id not in event.subject_ids
                or (source.object_id, source.controller) not in event.battlefield_authority
            ):
                raise ValueError("April end-step trigger has invalid source or event provenance")
            if any(
                trigger.event is event
                and trigger.source_id == source.object_id
                and trigger.source_card is source.card
                and trigger.oracle_fragment == fragment
                and trigger.effect is effect
                for trigger in self._triggers.values()
            ):
                return
            self._register_semantic_occurrence(source, source.controller, fragment, ())
        if effect is TriggerEffect.ETB_KRANG_REFILL:
            self._enqueue_krang_refill(event, source, fragment)
            return
        if effect is TriggerEffect.ETB_MILL_THREE:
            self._enqueue_mill_three(event, source, fragment)
            return
        if effect is TriggerEffect.ETB_JURY_RIG:
            self._enqueue_jury_rig(event, source, fragment)
            return
        if effect is TriggerEffect.ETB_VIGILANTE:
            self._enqueue_vigilante(event, source, fragment)
            return
        if effect is TriggerEffect.VIGILANTE_DISCARD:
            raise ValueError("Vigilante delayed delivery requires a scheduling record")
        if effect is TriggerEffect.ETB_TAP_STUN and not self.is_authoritative(
            source, "battlefield"
        ):
            raise ValueError("stun source must be an authoritative battlefield incarnation")
        if effect is TriggerEffect.PERMANENT_LEFT_SELF_COUNTER:
            self._validate_permanent_left_counter_provenance(
                controller=source.controller,
                source_id=source.object_id,
                source_card=source.card,
                oracle_fragment=fragment,
                event=event,
            )
        if effect is TriggerEffect.ETB_ARTIFACT_DRAW:
            self._validate_etb_artifact_draw_provenance(
                controller=source.controller,
                source_id=source.object_id,
                source_card=source.card,
                oracle_fragment=fragment,
                event=event,
                require_current_condition=False,
            )
        if effect is TriggerEffect.ETB_FOOD_SEARCH:
            self._authenticate_original_rules_event(event)
            if (
                not self.is_authoritative(source, "battlefield")
                or self._rules_events.get(event.event_id) is not event
                or event.kind is not RulesEventKind.CREATURE_ENTERED
                or event.subject_ids != (source.object_id,)
                or event.player_index != source.controller
                or (source.object_id, source.controller) not in event.battlefield_authority
                or fragment not in self.interpreter.fragments(source.rules_card)
                or self.interpreter.etb_food_search_semantic_coverage(source.card, fragment) is None
            ):
                raise ValueError("ETB Food search entry provenance is invalid")
            key = (source.object_id, fragment)
            if key in self._food_search_sources:
                original_source, original_card = self._food_search_sources[key]
                if original_source is not source or original_card is not source.card:
                    raise ValueError("ETB Food search source was relinked")
                return
            occurrence = self._register_semantic_occurrence(source, source.controller, fragment, ())
            self._witness_from_existing_events(occurrence)
            self._food_search_sources[key] = (source, source.card)
        if effect is TriggerEffect.ETB_DRAW_DISCARD:
            self._authenticate_original_rules_event(event)
            if (
                not self.is_authoritative(source, "battlefield")
                or self._rules_events.get(event.event_id) is not event
                or event.kind is not RulesEventKind.CREATURE_ENTERED
                or event.subject_ids != (source.object_id,)
                or event.player_index != source.controller
                or (source.object_id, source.controller) not in event.battlefield_authority
                or fragment not in self.interpreter.fragments(source.rules_card)
                or self.interpreter.etb_draw_discard_semantic_coverage(source.card, fragment)
                is None
            ):
                raise ValueError("ETB Draw/discard entry provenance is invalid")
            key = (source.object_id, fragment)
            if key in self._draw_discard_sources:
                original_source, original_card = self._draw_discard_sources[key]
                if original_source is not source or original_card is not source.card:
                    raise ValueError("ETB Draw/discard source was relinked")
                return
            occurrence = self._register_semantic_occurrence(source, source.controller, fragment, ())
            self._witness_from_existing_events(occurrence)
            self._draw_discard_sources[key] = (source, source.card)
        if effect is TriggerEffect.COMBAT_DAMAGE_DRAW_DISCARD:
            self._authenticate_original_rules_event(event)
            if (
                not self.is_authoritative(source, "battlefield")
                or self._rules_events.get(event.event_id) is not event
                or event.kind is not RulesEventKind.COMBAT_DAMAGE_TO_PLAYER
                or event.source_id != source.object_id
                or event.subject_ids != (source.object_id,)
                or event.player_index != source.controller
                or event.target_player != 1 - source.controller
                or event.amount is None
                or event.amount <= 0
                or (source.object_id, source.controller) not in event.battlefield_authority
                or fragment not in self.interpreter.fragments(source.rules_card)
                or self.interpreter.combat_damage_draw_discard_semantic_coverage(
                    source.card, fragment
                )
                is None
            ):
                raise ValueError("combat Draw/discard damage provenance is invalid")
        if effect is TriggerEffect.ETB_MILL_DRAW_DISCARD:
            self._authenticate_original_rules_event(event)
            if (
                not self.is_authoritative(source, "battlefield")
                or self._rules_events.get(event.event_id) is not event
                or event.kind
                not in {RulesEventKind.CREATURE_ENTERED, RulesEventKind.PERMANENT_ENTERED}
                or event.subject_ids != (source.object_id,)
                or event.player_index != source.controller
                or fragment not in self.interpreter.fragments(source.rules_card)
                or self.interpreter.etb_mill_draw_discard_semantic_coverage(source.card, fragment)
                is None
            ):
                raise ValueError("ETB mill/draw/discard entry provenance is invalid")
            key = (source.object_id, fragment)
            if key in self._mill_draw_discard_sources:
                return
            self._mill_draw_discard_sources[key] = (source, None)
        if effect is TriggerEffect.CLASS_LEVEL_TWO_RECOVERY:
            self._authenticate_original_rules_event(event)
            if (
                not self.is_authoritative(source, "battlefield")
                or source.class_level != 2
                or self._rules_events.get(event.event_id) is not event
                or event.kind is not RulesEventKind.CLASS_LEVEL_ADVANCED
                or event.subject_ids != (source.object_id,)
                or event.player_index != source.controller
                or fragment not in self.interpreter.fragments(source.rules_card)
                or self.interpreter.class_level_recovery_semantic_coverage(source.card, fragment)
                is None
            ):
                raise ValueError("Class level recovery entry provenance is invalid")
        if effect is TriggerEffect.DOES_MACHINES_LEVEL_THREE:
            self._authenticate_original_rules_event(event)
            if (
                not self.is_authoritative(source, "battlefield")
                or source.class_level is None
                or source.class_level < 3
                or source.card.name != "Does Machines"
                or self._rules_events.get(event.event_id) is not event
                or event.kind is not RulesEventKind.BEGINNING_OF_COMBAT
                or event.player_index != source.controller
                or event.active_player != source.controller
                or event.turn != self.turn
                or event.step != TurnStep.BEGINNING_OF_COMBAT.value
                or (source.object_id, source.controller) not in event.battlefield_authority
                or fragment != CardInterpreter.DOES_MACHINES_LEVEL_THREE
                or fragment not in self.interpreter.fragments(source.rules_card)
            ):
                raise ValueError("Does Machines level 3 trigger provenance is invalid")
        if effect is TriggerEffect.LTB_MUTAGEN:
            self._validate_ltb_mutagen_departure(source, fragment, event, source.controller)
            key = (source.object_id, event.event_id, fragment)
            if key in self._ltb_mutagen_enqueued:
                return
            self._ltb_mutagen_enqueued.add(key)
        if effect is TriggerEffect.PARAMECIA_EXILE_CHOICE and (
            event.kind is not RulesEventKind.CREATURE_DIED
            or event.subject_ids != (source.object_id,)
            or source.zone != "former"
            or fragment != self._paramecia_fragment(source.card)
        ):
            raise ValueError("Paramecia death provenance is invalid")
        trigger = TriggerInstance(
            f"trigger-{self._next_trigger_number:06d}",
            source.controller,
            source.object_id,
            source.card,
            fragment,
            effect,
            event,
        )
        self._next_trigger_number += 1
        self._triggers[trigger.trigger_id] = trigger
        self.pending_triggers.append(trigger)
        self.log(
            "trigger_pending",
            trigger_id=trigger.trigger_id,
            event_id=event.event_id,
            source=source.card.name,
            controller=self.players[source.controller].name,
            oracle_fragment=fragment,
        )

    def _put_pending_triggers_on_stack(self, effects: set[TriggerEffect] | None = None) -> bool:
        """Put one detected batch on the stack in deterministic APNAP/source order."""
        if self.terminal:
            return False
        batch = [
            trigger
            for trigger in self.pending_triggers
            if effects is None or trigger.effect in effects
        ]
        if not batch:
            return False
        self.pending_triggers[:] = [
            trigger for trigger in self.pending_triggers if trigger not in batch
        ]
        for controller in (self.active_player, 1 - self.active_player):
            controlled = [trigger for trigger in batch if trigger.controller == controller]
            for trigger in reversed(controlled):
                ability = TriggeredAbilityObject(
                    self._allocate_object_id(),
                    trigger.controller,
                    trigger.source_id,
                    trigger.source_card,
                    trigger.oracle_fragment,
                    trigger.effect,
                    trigger.event,
                    trigger.trigger_id,
                )
                if ability.effect is TriggerEffect.ETB_TAP_STUN:
                    self._select_stun_target(ability, trigger)
                if ability.effect is TriggerEffect.ROCK_SOLDIERS_ETB_DESTROY:
                    self._select_rock_soldiers_target(ability, trigger)
                if (
                    ability.effect is TriggerEffect.SHREDDER_DEATHTOUCH
                    and not self._select_shredder_target(ability, trigger)
                ):
                    continue
                if ability.effect is TriggerEffect.ETB_FOOD_SEARCH:
                    source, card = self._food_search_sources[
                        (trigger.source_id, trigger.oracle_fragment)
                    ]
                    self._food_search_anchors[ability.object_id] = (ability, trigger, source, card)
                if ability.effect is TriggerEffect.ETB_DRAW_DISCARD:
                    source, card = self._draw_discard_sources[
                        (trigger.source_id, trigger.oracle_fragment)
                    ]
                    self._draw_discard_anchors[ability.object_id] = (ability, trigger, source, card)
                if ability.effect is TriggerEffect.COMBAT_DAMAGE_DRAW_DISCARD:
                    source = self._objects[trigger.source_id]
                    assert isinstance(source, Permanent)
                    self._combat_draw_discard_anchors[ability.object_id] = (
                        ability,
                        trigger,
                        source,
                        source.card,
                    )
                if ability.effect is TriggerEffect.ETB_MILL_DRAW_DISCARD:
                    source, _card = self._mill_draw_discard_sources[
                        (trigger.source_id, trigger.oracle_fragment)
                    ]
                    self._mill_draw_discard_anchors[ability.object_id] = (source, trigger)
                if ability.effect is TriggerEffect.CLASS_LEVEL_TWO_RECOVERY:
                    self._select_class_recovery_targets(ability, trigger)
                if ability.effect is TriggerEffect.DOES_MACHINES_LEVEL_THREE:
                    self._select_does_machines_target(ability, trigger)
                if ability.effect is TriggerEffect.DEAL_DAMAGE:
                    semantics = self.interpreter.damage_semantic_coverage(
                        trigger.source_card, trigger.oracle_fragment
                    )
                    if (
                        semantics is not None
                        and semantics.program.target_scope == "any_target"
                        and semantics.program.followup_amount is not None
                    ):
                        self._select_damage_target(ability, trigger)
                if ability.effect is TriggerEffect.LTB_MUTAGEN:
                    self._ltb_mutagen_anchors[ability.object_id] = (ability, trigger)
                self._anchor_mill_three(ability, trigger)
                self._anchor_krang_refill(ability, trigger)
                self._anchor_jury_rig(ability, trigger)
                self._anchor_vigilante(ability, trigger)
                self._register(ability)
                self.stack.append(ability)
                self.log(
                    "trigger_stacked",
                    trigger_id=trigger.trigger_id,
                    stack_object_id=ability.object_id,
                    event_id=trigger.event.event_id,
                    source=trigger.source_card.name,
                    controller=self.players[trigger.controller].name,
                )
        return True

    def _select_damage_target(
        self, ability: TriggeredAbilityObject, trigger: TriggerInstance
    ) -> None:
        source = self._objects.get(trigger.source_id)
        semantics = self.interpreter.damage_semantic_coverage(
            trigger.source_card, trigger.oracle_fragment
        )
        if (
            not isinstance(source, Permanent)
            or not self.is_authoritative(source, "battlefield")
            or source.card is not trigger.source_card
            or trigger.controller != source.controller
            or trigger.event.kind
            not in {RulesEventKind.PERMANENT_ENTERED, RulesEventKind.CREATURE_ENTERED}
            or self._rules_events.get(trigger.event.event_id) is not trigger.event
            or trigger.event.subject_ids != (source.object_id,)
            or trigger.event.player_index != trigger.controller
            or (source.object_id, trigger.controller) not in trigger.event.battlefield_authority
            or semantics is None
            or not semantics.coverage.fully_supported
            or semantics.program.target_scope != "any_target"
            or semantics.program.followup_amount is None
        ):
            raise ValueError("damage trigger has invalid source, event, or target provenance")
        offered = tuple(
            [f"player:{index}" for index in range(2)]
            + [
                permanent.object_id
                for player in self.players
                for permanent in player.battlefield
                if permanent.card.is_creature and self.is_authoritative(permanent, "battlefield")
            ]
        )
        selected = self.damage_target_chooser(trigger.controller, trigger.source_id, offered)
        if selected not in offered:
            raise ValueError("damage target chooser must select one listed legal target")
        ability.target_id = selected
        if selected.startswith("player:"):
            ability.target_player = int(selected.partition(":")[2])

    def _select_class_recovery_targets(
        self, ability: TriggeredAbilityObject, trigger: TriggerInstance
    ) -> None:
        source = self._objects.get(trigger.source_id)
        if (
            not isinstance(source, Permanent)
            or not self.is_authoritative(source, "battlefield")
            or source.card is not trigger.source_card
            or source.class_level != 2
            or trigger.event.kind is not RulesEventKind.CLASS_LEVEL_ADVANCED
            or self.interpreter.class_level_recovery_semantic_coverage(
                source.card, trigger.oracle_fragment
            )
            is None
        ):
            raise ValueError("Class level recovery trigger has invalid provenance")
        candidates = tuple(
            card
            for card in self.players[trigger.controller].graveyard
            if self.is_authoritative(card, "graveyard")
            and card.card.type_line.startswith("Artifact")
        )
        offered = tuple(sorted(card.object_id for card in candidates))
        selected = self.class_recovery_chooser(trigger.controller, trigger.source_id, offered)
        if not isinstance(selected, (tuple, list)) or len(selected) > 2:
            raise ValueError("Class recovery chooser must select up to two listed artifacts")
        selected = tuple(selected)
        if len(set(selected)) != len(selected) or any(item not in offered for item in selected):
            raise ValueError("Class recovery chooser selected an illegal artifact")
        self._class_recovery_targets[ability.object_id] = (selected, offered)
        ability.target_ids = selected
        self.log(
            "class_level_recovery_targets_selected",
            stack_object_id=ability.object_id,
            trigger_id=trigger.trigger_id,
            source_id=trigger.source_id,
            controller=trigger.controller,
            offered_ids=list(offered),
            selected_ids=list(selected),
            oracle_fragment=trigger.oracle_fragment,
        )

    def _select_does_machines_target(
        self, ability: TriggeredAbilityObject, trigger: TriggerInstance
    ) -> None:
        source = self._objects.get(trigger.source_id)
        self._authenticate_original_rules_event(trigger.event)
        if (
            not isinstance(source, Permanent)
            or not self.is_authoritative(source, "battlefield")
            or source.card is not trigger.source_card
            or source.class_level is None
            or source.class_level < 3
            or trigger.event.kind is not RulesEventKind.BEGINNING_OF_COMBAT
            or trigger.event.player_index != trigger.controller
            or trigger.event.active_player != trigger.controller
            or (source.object_id, source.controller) not in trigger.event.battlefield_authority
            or trigger.oracle_fragment != CardInterpreter.DOES_MACHINES_LEVEL_THREE
        ):
            raise ValueError("Does Machines level 3 trigger has invalid provenance")
        offered = tuple(
            sorted(
                permanent.object_id
                for permanent in self.players[trigger.controller].battlefield
                if self.is_authoritative(permanent, "battlefield")
                and "Artifact" in permanent.type_line
            )
        )
        if not offered:
            raise ValueError("Does Machines trigger cannot be stacked without a legal target")
        selected = self.does_machines_target_chooser(trigger.controller, trigger.source_id, offered)
        if selected not in offered:
            raise ValueError("Does Machines target chooser must select an offered artifact")
        ability.target_ids = (selected,)
        self._does_machines_targets[ability.object_id] = (selected, offered)
        self.log(
            "does_machines_level_three_target_selected",
            event_id=trigger.event.event_id,
            stack_object_id=ability.object_id,
            trigger_id=trigger.trigger_id,
            source_id=trigger.source_id,
            controller=trigger.controller,
            offered_ids=list(offered),
            target_id=selected,
            oracle_fragment=trigger.oracle_fragment,
        )

    def _select_rock_soldiers_target(
        self, ability: TriggeredAbilityObject, trigger: TriggerInstance
    ) -> None:
        self._authenticate_original_rules_event(trigger.event)
        source = self._objects.get(trigger.source_id)
        if (
            not isinstance(source, Permanent)
            or source.card is not trigger.source_card
            or trigger.event.kind is not RulesEventKind.CREATURE_ENTERED
            or trigger.event.subject_ids != (trigger.source_id,)
            or trigger.event.player_index != trigger.controller
            or (trigger.source_id, trigger.controller) not in trigger.event.battlefield_authority
            or trigger.oracle_fragment not in self.interpreter.fragments(trigger.source_card)
            or not self.interpreter.rock_soldiers_etb_semantic_coverage(
                trigger.source_card, trigger.oracle_fragment
            ).fully_supported
        ):
            raise ValueError("Rock Soldiers trigger has invalid entry provenance")
        candidates = tuple(
            permanent
            for player in self.players
            for permanent in player.battlefield
            if self.is_authoritative(permanent, "battlefield")
            and "Artifact" in permanent.type_line
            and "Creature" not in permanent.type_line
        )
        offered = tuple(sorted(target.object_id for target in candidates))
        choice = self.stun_target_chooser(trigger.controller, trigger.source_id, (*offered, None))
        if choice is not None and (not isinstance(choice, str) or choice not in offered):
            raise ValueError("Rock Soldiers target chooser must return a listed artifact or None")
        self._rock_soldiers_targets[ability.object_id] = choice
        self.log(
            "rock_soldiers_target_selected",
            stack_object_id=ability.object_id,
            trigger_id=trigger.trigger_id,
            event_id=trigger.event.event_id,
            source_id=trigger.source_id,
            target_id=choice,
            offered_ids=offered,
            controller=trigger.controller,
            oracle_fragment=trigger.oracle_fragment,
        )

    def _select_shredder_target(
        self, ability: TriggeredAbilityObject, trigger: TriggerInstance
    ) -> bool:
        self._authenticate_original_rules_event(trigger.event)
        source = self._objects.get(trigger.source_id)
        coverage = self.interpreter.shredder_deathtouch_semantic_coverage(
            trigger.source_card, trigger.oracle_fragment
        )
        if (
            not isinstance(source, Permanent)
            or source.card is not trigger.source_card
            or not self.is_authoritative(source, "battlefield")
            or trigger.event.kind
            not in {
                RulesEventKind.CREATURE_ENTERED,
                RulesEventKind.ATTACKERS_DECLARED,
            }
            or trigger.oracle_fragment not in self.interpreter.fragments(trigger.source_card)
            or coverage is None
            or not coverage.fully_supported
        ):
            raise ValueError("Shredder trigger has invalid source provenance")
        candidates = tuple(
            permanent
            for permanent in self.players[trigger.controller].battlefield
            if self.is_authoritative(permanent, "battlefield")
            and permanent is not source
            and permanent.card.is_creature
        )
        offered = tuple(sorted(permanent.object_id for permanent in candidates))
        if not offered:
            return False
        choice = self.counter_target_chooser(trigger.controller, trigger.source_id, offered)
        if not isinstance(choice, str) or choice not in offered:
            raise ValueError("Shredder target chooser must return a listed creature")
        target = next(permanent for permanent in candidates if permanent.object_id == choice)
        ability.target_id = choice
        self._shredder_targets[ability.object_id] = (target, target.card, offered)
        self.log(
            "shredder_target_selected",
            stack_object_id=ability.object_id,
            trigger_id=trigger.trigger_id,
            event_id=trigger.event.event_id,
            source_id=trigger.source_id,
            target_id=choice,
            offered_ids=offered,
            controller=trigger.controller,
            oracle_fragment=trigger.oracle_fragment,
        )
        return True

    def _validate_shredder_trigger(self, ability: TriggeredAbilityObject) -> None:
        trigger = self._triggers.get(ability.trigger_id)
        source = self._objects.get(ability.source_id)
        target, target_card, offered = self._shredder_targets.get(
            ability.object_id, (None, None, ())
        )
        self._authenticate_original_rules_event(ability.event)
        if (
            trigger is None
            or trigger.event is not ability.event
            or trigger.effect is not TriggerEffect.SHREDDER_DEATHTOUCH
            or trigger.source_id != ability.source_id
            or trigger.source_card is not ability.source_card
            or trigger.oracle_fragment != ability.oracle_fragment
            or trigger.controller != ability.controller
            or (
                source is not None
                and (
                    not isinstance(source, Permanent)
                    or source.card is not ability.source_card
                    or source.zone not in {"battlefield", "former"}
                )
            )
            or (
                offered
                and (
                    ability.target_id not in offered
                    or target is None
                    or target.object_id != ability.target_id
                    or self._objects.get(target.object_id) is not target
                    or target.card is not target_card
                )
            )
        ):
            raise ValueError("Shredder trigger has invalid target provenance")

    def _validate_rock_soldiers_trigger(self, ability: TriggeredAbilityObject) -> None:
        trigger = self._triggers.get(ability.trigger_id)
        source = self._objects.get(ability.source_id)
        self._authenticate_original_rules_event(ability.event)
        if (
            trigger is None
            or trigger.event is not ability.event
            or trigger.source_id != ability.source_id
            or trigger.source_card is not ability.source_card
            or trigger.oracle_fragment != ability.oracle_fragment
            or trigger.controller != ability.controller
            or not isinstance(source, Permanent)
            or source.card is not ability.source_card
            or source.zone not in {"battlefield", "former"}
        ):
            raise ValueError("Rock Soldiers trigger has invalid source provenance")

    def _validate_artifact_cast_token_trigger(self, ability: TriggeredAbilityObject) -> None:
        event = ability.event
        trigger = self._triggers.get(ability.trigger_id)
        source = self._objects.get(ability.source_id)
        self._authenticate_original_rules_event(event)
        coverage = self.interpreter.token_semantic_coverage(
            ability.source_card, ability.oracle_fragment
        )
        if (
            trigger is None
            or trigger.event is not event
            or trigger.source_id != ability.source_id
            or trigger.source_card is not ability.source_card
            or trigger.oracle_fragment != ability.oracle_fragment
            or trigger.effect is not TriggerEffect.CREATE_TOKEN
            or trigger.controller != ability.controller
            or not isinstance(source, Permanent)
            or source.card is not ability.source_card
            or source.zone not in {"battlefield", "former"}
            or event.kind is not RulesEventKind.SPELL_CAST
            or event.player_index != ability.controller
            or event.source_id is None
            or event.subject_ids != (event.source_id,)
            or event.card_type_line is None
            or "Artifact" not in self._card_types_from_type_line(event.card_type_line)
            or (ability.source_id, ability.controller) not in event.battlefield_authority
            or self.interpreter.ARTIFACT_CAST_TOKEN_TRIGGER.fullmatch(ability.oracle_fragment)
            is None
            or coverage is None
            or not coverage.fully_supported
            or ability.oracle_fragment not in self.interpreter.fragments(ability.source_card)
            or any(
                record.get("event") == "trigger_resolved"
                and record.get("stack_object_id") == ability.object_id
                for record in self.events
            )
        ):
            raise ValueError("artifact-cast token trigger has invalid Stack provenance")

    def _resolve_triggered_ability(self, ability: TriggeredAbilityObject) -> None:
        if (
            not self.stack
            or self.stack[-1] is not ability
            or not self.is_authoritative(ability, "stack")
        ):
            raise ValueError("triggered ability must be the authoritative top stack object")
        if (
            ability.effect is TriggerEffect.CREATE_TOKEN
            and ability.event.kind is RulesEventKind.SPELL_CAST
        ):
            self._validate_artifact_cast_token_trigger(ability)
        if (
            ability.effect is TriggerEffect.ETB_TAP_STUN
            or ability.object_id in self._stun_selections
        ):
            self._validate_stun_trigger(ability)
            if any(
                dict(record).get("event") == "stun_etb_resolved"
                and dict(record).get("stack_object_id") == ability.object_id
                for _cursor, record in self._stun_history
            ):
                raise ValueError("stun trigger has already resolved")
            selected = self._stun_selections[ability.object_id].target
            if selected is not None and self.is_authoritative(selected, "battlefield"):
                self._validate_stun_targeting_dependencies(selected)
        if ability.effect is TriggerEffect.ROCK_SOLDIERS_ETB_DESTROY:
            self._validate_rock_soldiers_trigger(ability)
        if ability.effect is TriggerEffect.SHREDDER_DEATHTOUCH:
            self._validate_shredder_trigger(ability)
        if ability.effect is TriggerEffect.PARAMECIA_EXILE_CHOICE and (
            ability.event.kind is not RulesEventKind.CREATURE_DIED
            or ability.source_id not in self._paramecia_departures
        ):
            raise ValueError("Paramecia trigger has invalid provenance")
        if ability.effect is TriggerEffect.ETB_DRAIN_GAIN_SCRY:
            self._validate_etb_drain_gain_scry_trigger(ability)
        if ability.effect is TriggerEffect.ETB_SELF_LIFE_GAIN:
            self._validate_etb_self_life_gain_trigger(ability)
        if ability.effect is TriggerEffect.PERMANENT_LEFT_SELF_COUNTER:
            self._validate_permanent_left_counter_provenance(
                controller=ability.controller,
                source_id=ability.source_id,
                source_card=ability.source_card,
                oracle_fragment=ability.oracle_fragment,
                event=ability.event,
                trigger_id=ability.trigger_id,
            )
        if ability.effect is TriggerEffect.ETB_ARTIFACT_DRAW:
            self._validate_etb_artifact_draw_provenance(
                controller=ability.controller,
                source_id=ability.source_id,
                source_card=ability.source_card,
                oracle_fragment=ability.oracle_fragment,
                event=ability.event,
                trigger_id=ability.trigger_id,
                require_current_condition=False,
            )
        if ability.effect is TriggerEffect.APRIL_END_STEP_DRAW:
            self._validate_april_end_step_trigger(ability)
        if ability.effect is TriggerEffect.ALLIANCE_TEMPORARY_KEYWORD_CHOICE:
            self._validate_alliance_temporary_keyword_choice_trigger(ability)
        if (
            ability.effect is TriggerEffect.ETB_FOOD_SEARCH
            or ability.object_id in self._food_search_anchors
        ):
            self._validate_etb_food_search_trigger(ability)
        if (
            ability.effect is TriggerEffect.ETB_DRAW_DISCARD
            or ability.object_id in self._draw_discard_anchors
        ):
            self._validate_etb_draw_discard_trigger(ability)
        if (
            ability.effect is TriggerEffect.COMBAT_DAMAGE_DRAW_DISCARD
            or ability.object_id in self._combat_draw_discard_anchors
        ):
            self._validate_combat_draw_discard_trigger(ability)
        if (
            ability.effect is TriggerEffect.LTB_MUTAGEN
            or ability.object_id in self._ltb_mutagen_anchors
        ):
            self._validate_ltb_mutagen_trigger(ability)
        if (
            ability.effect in {TriggerEffect.ETB_VIGILANTE, TriggerEffect.VIGILANTE_DISCARD}
            or ability.object_id in self._vigilante_stack
        ):
            self._validate_vigilante_trigger(ability)
        if (
            ability.effect is TriggerEffect.ETB_JURY_RIG
            or ability.object_id in self._jury_rig_anchors
        ):
            self._validate_jury_rig_trigger(ability)
        if (
            ability.effect is TriggerEffect.ETB_KRANG_REFILL
            or ability.object_id in self._krang_refill_anchors
        ):
            self._preflight_krang_refill(ability)
        if (
            ability.effect is TriggerEffect.ETB_MILL_THREE
            or ability.object_id in self._mill_three_anchors
        ):
            self._preflight_mill_three(ability)
        self.stack.pop()
        ability.zone = "former"
        ability_resolved = True
        for index, evidence in enumerate(self.activation_evidence):
            if evidence.stack_object_id == ability.object_id:
                self.activation_evidence[index] = replace(evidence, resolved=True)
                break
        source = self._objects.get(ability.source_id)
        source_permanent = (
            source
            if isinstance(source, Permanent) and self.is_authoritative(source, "battlefield")
            else None
        )
        subjects = [self._objects.get(object_id) for object_id in ability.event.subject_ids]

        if ability.effect is TriggerEffect.SHREDDER_DEATHTOUCH:
            target, target_card, _offered = self._shredder_targets.get(
                ability.object_id, (None, None, ())
            )
            legal = (
                target is not None
                and self._objects.get(target.object_id) is target
                and self.is_authoritative(target, "battlefield")
                and target.controller == ability.controller
                and target.card is target_card
                and target.card.is_creature
                and target.object_id != ability.source_id
            )
            if legal:
                target.temporary_keyword_effects.append(
                    TemporaryKeywordEffect(
                        TemporaryKeyword.DEATHTOUCH,
                        "until_end_of_turn",
                        ability.source_id,
                        ability.oracle_fragment,
                        timestamp=self._effect_timestamp(),
                    )
                )
                self.log(
                    "shredder_deathtouch_granted",
                    stack_object_id=ability.object_id,
                    trigger_id=ability.trigger_id,
                    event_id=ability.event.event_id,
                    source_id=ability.source_id,
                    target_id=target.object_id,
                    duration="until_end_of_turn",
                )
            else:
                self.log(
                    "shredder_deathtouch_failed_closed",
                    stack_object_id=ability.object_id,
                    trigger_id=ability.trigger_id,
                    source_id=ability.source_id,
                    target_id=target.object_id if target is not None else None,
                )
        elif ability.effect is TriggerEffect.ROCK_SOLDIERS_ETB_DESTROY:
            target_id = self._rock_soldiers_targets.get(ability.object_id)
            target = self._objects.get(target_id) if target_id else None
            legal = (
                isinstance(target, Permanent)
                and self.is_authoritative(target, "battlefield")
                and "Artifact" in target.type_line
                and "Creature" not in target.type_line
            )
            if legal:
                self.destroy(target)
                self.log(
                    "rock_soldiers_destroyed",
                    stack_object_id=ability.object_id,
                    source_id=ability.source_id,
                    target_id=target.object_id,
                )
            else:
                self.log(
                    "rock_soldiers_no_target",
                    stack_object_id=ability.object_id,
                    source_id=ability.source_id,
                )
        if ability.effect is TriggerEffect.ETB_TAP_STUN:
            selection = self._stun_selections[ability.object_id]
            target = selection.target
            legal = target is not None and self.is_authoritative(target, "battlefield")
            legal = legal and "Creature" in target.type_line
            before = target.counters.get("stun", 0) if legal else None
            tapped_before = target.tapped if legal else None
            placement_cursor = None
            if legal:
                target.tapped = True
                self._record_stun_event(
                    "stun_target_tapped",
                    target_id=target.object_id,
                    source_id=ability.source_id,
                    stack_object_id=ability.object_id,
                    tapped_before=tapped_before,
                    tapped_after=True,
                )
                placement_cursor = len(self.events)
                self.place_counters(
                    target,
                    "stun",
                    1,
                    source_card=ability.source_card.name,
                    oracle_fragment=ability.oracle_fragment,
                    source_id=ability.source_id,
                    stack_object_id=ability.object_id,
                )
                # Counter replacement opportunity records may precede placement.
                placement_cursor = next(
                    index
                    for index in range(placement_cursor, len(self.events))
                    if self.events[index]["event"] == "counters_placed"
                )
            self._record_stun_event(
                "stun_etb_resolved",
                stack_object_id=ability.object_id,
                trigger_id=ability.trigger_id,
                event_id=ability.event.event_id,
                source_id=ability.source_id,
                target_id=selection.target_id,
                controller=ability.controller,
                oracle_fragment=ability.oracle_fragment,
                applied=bool(legal),
                tapped_before=tapped_before,
                tapped_after=True if legal else None,
                counters_before=before,
                counters_after=before + 1 if legal else None,
                placement_cursor=placement_cursor,
            )
        elif ability.effect is TriggerEffect.PARAMECIA_EXILE_CHOICE:
            departure = self._paramecia_departures.get(ability.source_id)
            if departure is None:
                raise ValueError("Paramecia departure is missing")
            _original, grave, _event, fragment = departure
            chosen = bool(self.paramecia_exile_chooser(ability.controller, ability.source_id))
            if (
                chosen
                and not self.terminal
                and self._objects.get(grave.object_id) is grave
                and self.is_authoritative(grave, "graveyard")
            ):
                exiled = self.move_object(grave, "exile", reason="paramecia_optional_exile")
                options = tuple(
                    card.object_id
                    for card in self.players[ability.controller].graveyard
                    if card.card.is_creature
                )
                target_id = self.paramecia_target_chooser(
                    ability.controller, ability.source_id, options
                )
                reflexive = TriggeredAbilityObject(
                    self._allocate_object_id(),
                    ability.controller,
                    ability.source_id,
                    ability.source_card,
                    fragment,
                    TriggerEffect.PARAMECIA_REFLEXIVE_RETURN,
                    ability.event,
                    ability.trigger_id,
                    target_id=target_id,
                )
                self._register(reflexive)
                self.stack.append(reflexive)
                self.log(
                    "paramecia_reflexive_trigger_created",
                    stack_object_id=reflexive.object_id,
                    source_id=ability.source_id,
                    event_id=ability.event.event_id,
                    exiled_object_id=exiled.object_id,
                    target_id=target_id,
                )
            else:
                self.log(
                    "paramecia_exile_declined" if not chosen else "paramecia_terminal_or_invalid",
                    source_id=ability.source_id,
                    event_id=ability.event.event_id,
                )
        elif ability.effect is TriggerEffect.PARAMECIA_REFLEXIVE_RETURN:
            target = self._objects.get(ability.target_id or "")
            legal = (
                isinstance(target, CardObject)
                and target.zone == "graveyard"
                and target.owner == ability.controller
                and target.card.is_creature
                and self.is_authoritative(target, "graveyard")
            )
            if legal:
                moved = self.move_object(
                    target, "library", library_position="top", reason="paramecia_reflexive_return"
                )
                self.log(
                    "paramecia_reflexive_return",
                    source_id=ability.source_id,
                    target_id=target.object_id,
                    destination_object_id=moved.object_id,
                    event_id=ability.event.event_id,
                )
            else:
                self.log(
                    "paramecia_target_invalidated",
                    source_id=ability.source_id,
                    target_id=ability.target_id,
                    event_id=ability.event.event_id,
                )
        elif ability.effect is TriggerEffect.LTB_MUTAGEN:
            self._resolve_ltb_mutagen(ability)
        elif ability.effect is TriggerEffect.CREATE_TOKEN:
            coverage = self.interpreter.token_semantic_coverage(
                ability.source_card, ability.oracle_fragment
            )
            if (
                coverage is None
                or not coverage.payload_executable
                or not coverage.parent_executable
            ):
                raise AssertionError("stacked token trigger no longer has executable semantics")
            self.create_tokens(
                ability.controller,
                coverage.program,
                source_card=ability.source_card.name,
                oracle_fragment=ability.oracle_fragment,
                source_id=ability.source_id,
            )
        elif ability.effect is TriggerEffect.DEAL_DAMAGE:
            semantics = self.interpreter.damage_semantic_coverage(
                ability.source_card, ability.oracle_fragment
            )
            if semantics is None or not semantics.coverage.fully_supported:
                raise AssertionError("stacked damage trigger no longer has executable semantics")
            program = semantics.program
            if program.target_kind is DamageTargetKind.PLAYER and program.followup_amount is None:
                if source_permanent is None:
                    raise AssertionError(
                        "represented Alliance damage source must remain authoritative"
                    )
                targets = (
                    (ability.controller,)
                    if program.target_scope == "you"
                    else tuple(index for index in range(2) if index != ability.controller)
                )
                for target_player in targets:
                    assert program.amount is not None
                    self.deal_damage(
                        DamageTransaction(
                            ability.controller,
                            source_permanent,
                            DamageTargetKind.PLAYER,
                            program.amount,
                            ability.oracle_fragment,
                            target_player=target_player,
                        )
                    )
                self.log(
                    "trigger_resolved",
                    stack_object_id=ability.object_id,
                    event_id=ability.event.event_id,
                    source=ability.source_card.name,
                    source_id=ability.source_id,
                    oracle_fragment=ability.oracle_fragment,
                    effect=ability.effect.value,
                    trigger_id=ability.trigger_id,
                )
                return
            assert (
                program.amount is not None
                and program.target_kind is DamageTargetKind.ANY
                and program.followup_amount is not None
            )
            source = self._objects.get(ability.source_id)
            target = self._objects.get(ability.target_id or "")
            target_player = ability.target_player
            target_is_legal = (
                target_player in range(2) and ability.target_id == f"player:{target_player}"
            ) or (
                target_player is None
                and isinstance(target, Permanent)
                and self.is_authoritative(target, "battlefield")
                and target.card.is_creature
                and target.object_id == ability.target_id
            )
            if not isinstance(source, Permanent) or not target_is_legal:
                ability_resolved = False
            else:
                trigger = self._triggers.get(ability.trigger_id or "")
                if (
                    trigger is None
                    or trigger.source_id != ability.source_id
                    or trigger.event is not ability.event
                    or trigger.oracle_fragment != ability.oracle_fragment
                ):
                    raise ValueError("damage trigger lost its authenticated source event")
                target_kind = (
                    DamageTargetKind.PLAYER
                    if target_player is not None
                    else DamageTargetKind.CREATURE
                )
                self.deal_damage(
                    DamageTransaction(
                        ability.controller,
                        source,
                        target_kind,
                        program.amount,
                        ability.oracle_fragment,
                        target=target if isinstance(target, Permanent) else None,
                        target_player=target_player,
                        trigger_id=ability.trigger_id,
                    ),
                    defer_post_damage=True,
                )
                self.deal_damage(
                    DamageTransaction(
                        ability.controller,
                        source,
                        DamageTargetKind.PLAYER,
                        program.followup_amount,
                        ability.oracle_fragment,
                        target_player=ability.controller,
                        trigger_id=ability.trigger_id,
                    ),
                    defer_post_damage=True,
                )
                self.check_state_based_actions()
                self.check_life()
        elif ability.effect is TriggerEffect.SCRY:
            semantics = self.interpreter.scry_semantic_coverage(
                ability.source_card, ability.oracle_fragment
            )
            if (
                semantics is None
                or not semantics.coverage.payload_executable
                or not semantics.coverage.parent_executable
            ):
                raise AssertionError("stacked Scry trigger no longer has executable semantics")
            self.scry(
                ability.controller,
                semantics.program,
                source_card=ability.source_card.name,
                oracle_fragment=ability.oracle_fragment,
                source_id=ability.source_id,
            )
        elif ability.effect is TriggerEffect.ETB_DRAIN_GAIN_SCRY:
            coverage = self.interpreter.etb_drain_gain_scry_semantic_coverage(
                ability.source_card, ability.oracle_fragment
            )
            if coverage is None or not coverage.fully_supported:
                raise AssertionError("stacked ETB drain/gain/Scry trigger is no longer executable")
            self._validate_etb_drain_gain_scry_trigger(ability)
            opponent = 1 - ability.controller
            opponent_life_before = self.players[opponent].life
            controller_life_before = self.players[ability.controller].life
            self.players[opponent].life -= 1
            self.log(
                "life_lost",
                player=self.players[opponent].name,
                amount=1,
                source=ability.source_card.name,
                source_id=ability.source_id,
                stack_object_id=ability.object_id,
                oracle_fragment=ability.oracle_fragment,
            )
            self.check_life()
            if self.terminal:
                evidence = EtbDrainGainScryEvidence(
                    ability.event.event_id,
                    ability.object_id,
                    ability.source_id,
                    ability.source_card.name,
                    ability.controller,
                    opponent,
                    ability.oracle_fragment,
                    ability.event.turn,
                    ability.event.step,
                    opponent_life_before,
                    self.players[opponent].life,
                    controller_life_before,
                    self.players[ability.controller].life,
                    None,
                    True,
                )
                self.etb_drain_gain_scry_evidence.append(evidence)
                self.log(
                    "etb_drain_gain_scry_terminal",
                    event_id=evidence.event_id,
                    stack_object_id=evidence.stack_object_id,
                    source_id=evidence.source_id,
                    oracle_fragment=evidence.oracle_fragment,
                )
                return
            self.gain_life(
                ability.controller,
                1,
                source_card=ability.source_card.name,
                oracle_fragment=ability.oracle_fragment,
                defer_trigger_delivery=True,
            )
            scry_count_before = len(self.scry_evidence)
            self.scry(
                ability.controller,
                ScryProgram(1),
                source_card=ability.source_card.name,
                oracle_fragment=ability.oracle_fragment,
                source_id=ability.source_id,
            )
            if len(self.scry_evidence) != scry_count_before + 1:
                raise AssertionError(
                    "ETB drain/gain/Scry transaction lacks committed Scry evidence"
                )
            scry_event_id = self.scry_evidence[-1].event_id
            self.etb_drain_gain_scry_evidence.append(
                EtbDrainGainScryEvidence(
                    ability.event.event_id,
                    ability.object_id,
                    ability.source_id,
                    ability.source_card.name,
                    ability.controller,
                    opponent,
                    ability.oracle_fragment,
                    ability.event.turn,
                    ability.event.step,
                    opponent_life_before,
                    self.players[opponent].life,
                    controller_life_before,
                    self.players[ability.controller].life,
                    scry_event_id,
                    False,
                )
            )
        elif ability.effect is TriggerEffect.ETB_SELF_LIFE_GAIN:
            amount = self._validate_etb_self_life_gain_trigger(ability)
            life_before = self.players[ability.controller].life
            event = self.gain_life(
                ability.controller,
                amount,
                source_card=ability.source_card.name,
                oracle_fragment=ability.oracle_fragment,
                defer_trigger_delivery=True,
            )
            self.log(
                "etb_life_gain_resolved",
                event_id=ability.event.event_id,
                life_gain_event_id=event.event_id,
                stack_object_id=ability.object_id,
                source_id=ability.source_id,
                source_card=ability.source_card.name,
                controller=self.players[ability.controller].name,
                amount=amount,
                life_before=life_before,
                life_after=self.players[ability.controller].life,
                oracle_fragment=ability.oracle_fragment,
            )
        elif ability.effect is TriggerEffect.PERMANENT_LEFT_SELF_COUNTER:
            source_before = self._validate_permanent_left_counter_provenance(
                controller=ability.controller,
                source_id=ability.source_id,
                source_card=ability.source_card,
                oracle_fragment=ability.oracle_fragment,
                event=ability.event,
                trigger_id=ability.trigger_id,
            )
            counters_before = (
                None if source_before is None else source_before.counters.get("+1/+1", 0)
            )
            if source_before is not None:
                self.place_counters(
                    source_before,
                    "+1/+1",
                    1,
                    source_card=ability.source_card.name,
                    oracle_fragment=ability.oracle_fragment,
                )
            self.log(
                "permanent_left_self_counter_resolved",
                event_id=ability.event.event_id,
                stack_object_id=ability.object_id,
                source=ability.source_card.name,
                source_id=ability.source_id,
                departed_object_id=ability.event.subject_ids[0],
                controller=ability.controller,
                counter_applied=source_before is not None,
                counters_before=counters_before,
                counters_after=(
                    None if source_before is None else source_before.counters.get("+1/+1", 0)
                ),
                oracle_fragment=ability.oracle_fragment,
            )
        elif ability.effect is TriggerEffect.APRIL_END_STEP_DRAW:
            self._resolve_april_end_step_draw(ability)
        elif ability.effect is TriggerEffect.ETB_ARTIFACT_DRAW:
            condition_met = self._validate_etb_artifact_draw_provenance(
                controller=ability.controller,
                source_id=ability.source_id,
                source_card=ability.source_card,
                oracle_fragment=ability.oracle_fragment,
                event=ability.event,
                trigger_id=ability.trigger_id,
                require_current_condition=True,
                allow_condition_failure=True,
            )
            hand_before = tuple(card.object_id for card in self.players[ability.controller].hand)
            library_before = tuple(
                card.object_id for card in self.players[ability.controller].library
            )
            draw_succeeded = False
            if condition_met:
                draw_succeeded = self.draw(self.players[ability.controller], 1)
            hand_after = tuple(card.object_id for card in self.players[ability.controller].hand)
            library_after = tuple(
                card.object_id for card in self.players[ability.controller].library
            )
            self.log(
                "etb_artifact_draw_resolved",
                event_id=ability.event.event_id,
                stack_object_id=ability.object_id,
                trigger_id=ability.trigger_id,
                source=ability.source_card.name,
                source_id=ability.source_id,
                controller=ability.controller,
                oracle_fragment=ability.oracle_fragment,
                condition_met=condition_met,
                draw_succeeded=draw_succeeded,
                hand_before=list(hand_before),
                hand_after=list(hand_after),
                library_before=list(library_before),
                library_after=list(library_after),
            )
        elif ability.effect is TriggerEffect.ETB_KRANG_REFILL:
            self._resolve_krang_refill(ability)
        elif ability.effect is TriggerEffect.ETB_MILL_THREE:
            self._resolve_mill_three(ability)
        elif ability.effect is TriggerEffect.ETB_JURY_RIG:
            self._resolve_jury_rig(ability)
        elif ability.effect in {TriggerEffect.ETB_VIGILANTE, TriggerEffect.VIGILANTE_DISCARD}:
            self._resolve_vigilante(ability)
        elif ability.effect is TriggerEffect.ETB_FOOD_SEARCH:
            self._resolve_etb_food_search(ability)
        elif ability.effect is TriggerEffect.ETB_DRAW_DISCARD:
            self._resolve_etb_draw_discard(ability)
        elif ability.effect is TriggerEffect.COMBAT_DAMAGE_DRAW_DISCARD:
            self._resolve_combat_draw_discard(ability)
        elif ability.effect is TriggerEffect.ETB_MILL_DRAW_DISCARD:
            self._resolve_etb_mill_draw_discard(ability)
        elif ability.effect is TriggerEffect.DOES_MACHINES_LEVEL_THREE:
            trigger = self._triggers.get(ability.trigger_id)
            selected, offered = self._does_machines_targets.get(ability.object_id, (None, ()))
            target = self._objects.get(selected) if selected is not None else None
            self._authenticate_original_rules_event(ability.event)
            if (
                trigger is None
                or trigger.event is not ability.event
                or trigger.source_id != ability.source_id
                or trigger.source_card is not ability.source_card
                or trigger.oracle_fragment != ability.oracle_fragment
                or ability.event.kind is not RulesEventKind.BEGINNING_OF_COMBAT
                or ability.event.player_index != ability.controller
                or ability.event.active_player != ability.controller
                or ability.oracle_fragment != CardInterpreter.DOES_MACHINES_LEVEL_THREE
                or ability.target_ids != (selected,)
                or selected not in offered
            ):
                raise ValueError("Does Machines level 3 resolution provenance is invalid")
            applied = bool(
                isinstance(target, Permanent)
                and self.is_authoritative(target, "battlefield")
                and target.controller == ability.controller
                and "Artifact" in target.type_line
            )
            before = None
            if applied:
                before = {
                    "type_line": target.type_line,
                    "counters": target.counters.get("+1/+1", 0),
                    "power": target.power if target.is_creature else None,
                    "toughness": target.toughness if target.is_creature else None,
                }
                self.place_counters(
                    target,
                    "+1/+1",
                    3,
                    source_card=ability.source_card.name,
                    oracle_fragment=ability.oracle_fragment,
                    source_id=ability.source_id,
                    stack_object_id=ability.object_id,
                )
                if not target.is_creature:
                    separator = next(
                        (value for value in (" — ", " � ", " â€” ") if value in target.type_line),
                        " — ",
                    )
                    types, _, subtypes = target.type_line.partition(separator)
                    new_types = types if "Creature" in types.split() else types + " Creature"
                    new_subtypes = [item for item in subtypes.split() if item != "Robot"]
                    new_subtypes.append("Robot")
                    target.type_line_override = new_types + separator + " ".join(new_subtypes)
                    self.add_characteristic_effect(
                        target,
                        CharacteristicEffect(
                            effect_id=f"{ability.object_id}:does-machines-level-three-base-pt",
                            layer=CharacteristicLayer.POWER_TOUGHNESS,
                            sublayer=PowerToughnessSubLayer.SET_BASE,
                            operation=CharacteristicOperation.SET,
                            power=0,
                            toughness=0,
                            timestamp=(self.turn, self._next_effect_number),
                            source_card=ability.source_card.name,
                        ),
                    )
                    self._next_effect_number += 1
                    if "Equipment" in target.type_line and target.attached_to is not None:
                        target.attached_to = None
                self.check_state_based_actions()
            resulting = None
            if isinstance(target, Permanent) and self.is_authoritative(target, "battlefield"):
                resulting = {
                    "type_line": target.type_line,
                    "counters": target.counters.get("+1/+1", 0),
                    "power": target.power if target.is_creature else None,
                    "toughness": target.toughness if target.is_creature else None,
                    "controller": target.controller,
                }
            if applied:
                self.log(
                    "does_machines_level_three_resolved",
                    event_id=ability.event.event_id,
                    stack_object_id=ability.object_id,
                    trigger_id=ability.trigger_id,
                    source_id=ability.source_id,
                    target_id=selected,
                    applied=True,
                    before=before,
                    result=resulting,
                    oracle_fragment=ability.oracle_fragment,
                )
            else:
                ability_resolved = False
                self.log(
                    "does_machines_level_three_resolution_skipped",
                    event_id=ability.event.event_id,
                    stack_object_id=ability.object_id,
                    trigger_id=ability.trigger_id,
                    source_id=ability.source_id,
                    target_id=selected,
                    applied=False,
                    before=before,
                    result=resulting,
                    reason="all_targets_illegal",
                    oracle_fragment=ability.oracle_fragment,
                )
        elif ability.effect is TriggerEffect.CLASS_LEVEL_TWO_RECOVERY:
            selected = self._class_recovery_targets.get(ability.object_id, ((), ()))[0]
            recovered = []
            for object_id in selected:
                card = self._objects.get(object_id)
                if (
                    isinstance(card, CardObject)
                    and self.is_authoritative(card, "graveyard")
                    and card.owner == ability.controller
                    and card.card.type_line.startswith("Artifact")
                ):
                    moved = self.move_object(card, "hand", reason="class_level_artifact_recovery")
                    recovered.append(moved.object_id)
            self.log(
                "class_level_artifact_recovery_resolved",
                stack_object_id=ability.object_id,
                trigger_id=ability.trigger_id,
                source_id=ability.source_id,
                controller=ability.controller,
                selected_ids=list(selected),
                recovered_ids=recovered,
                oracle_fragment=ability.oracle_fragment,
            )
        elif ability.effect is TriggerEffect.DISCARD_DRAW:
            semantics = self.interpreter.discard_draw_semantic_coverage(
                ability.source_card, ability.oracle_fragment
            )
            if semantics is None or not semantics.coverage.fully_supported:
                raise AssertionError("stacked discard/Draw trigger is no longer executable")
            plan = self.choose_discard_draw(ability.controller, semantics.program)
            self.commit_discard_draw(
                ability.controller,
                semantics.program,
                plan,
                trigger=ability,
            )
        elif ability.effect is TriggerEffect.DIES_DRAW:
            coverage = self.interpreter.dies_draw_semantic_coverage(
                ability.source_card, ability.oracle_fragment
            )
            if coverage is None or not coverage.fully_supported:
                raise AssertionError("stacked dies/Draw trigger is no longer executable")
            self._validate_dies_draw_trigger(ability)
            self.draw(self.players[ability.controller], 1)
        elif ability.effect is TriggerEffect.SNEAK_ETB_CONDITION:
            match = self.interpreter.SNEAK_ETB_TEAM_UNTIL_EOT.fullmatch(ability.oracle_fragment)
            assert match is not None
            if ability.event.source_id is None:
                self.log(
                    "pt_effect_condition_not_met",
                    source=ability.source_card.name,
                    condition="sneak_cost_paid",
                    oracle_fragment=ability.oracle_fragment,
                )
            else:
                for permanent in tuple(self.players[ability.controller].battlefield):
                    if permanent.card.is_creature:
                        self.apply_pt_modifier(
                            permanent,
                            int(match.group(1)),
                            int(match.group(2)),
                            duration="until_end_of_turn",
                            source_card=ability.source_card.name,
                            oracle_fragment=ability.oracle_fragment,
                        )
        elif ability.effect is TriggerEffect.ALLIANCE_PT and source_permanent is not None:
            match = self.interpreter.ALLIANCE_THIS_UNTIL_EOT.fullmatch(ability.oracle_fragment)
            assert match is not None
            self.apply_pt_modifier(
                source_permanent,
                int(match.group(1)),
                int(match.group(2)),
                duration="until_end_of_turn",
                source_card=ability.source_card.name,
                oracle_fragment=ability.oracle_fragment,
            )
        elif ability.effect is TriggerEffect.ALLIANCE_TEMPORARY_KEYWORD_CHOICE:
            semantics = self.interpreter.temporary_keyword_choice_semantic_coverage(
                ability.source_card, ability.oracle_fragment
            )
            if semantics is None or not semantics.coverage.fully_supported:
                raise AssertionError("stacked temporary-keyword choice is no longer executable")
            self._validate_alliance_temporary_keyword_choice_trigger(ability)
            choices = semantics.program.choices
            selected = self.temporary_keyword_chooser(
                ability.controller, ability.source_id, choices
            )
            if selected not in choices:
                raise ValueError("temporary keyword chooser must return an available keyword")
            applied = source_permanent is not None
            if source_permanent is not None:
                source_permanent.temporary_keyword_effects.append(
                    TemporaryKeywordEffect(
                        TemporaryKeyword(selected),
                        "until_end_of_turn",
                        ability.source_id,
                        ability.oracle_fragment,
                        timestamp=self._effect_timestamp(),
                    )
                )
            self.log(
                "temporary_keyword_choice_resolved",
                stack_object_id=ability.object_id,
                trigger_id=ability.trigger_id,
                event_id=ability.event.event_id,
                source_id=ability.source_id,
                target_id=ability.source_id,
                controller=ability.controller,
                choices=list(choices),
                selected_keyword=selected,
                duration="until_end_of_turn",
                oracle_fragment=ability.oracle_fragment,
                applied=applied,
            )
        elif (
            ability.effect is TriggerEffect.ARTIFACT_ENTRY_SELF_COUNTER
            and source_permanent is not None
        ):
            entering = (
                self._objects.get(ability.event.subject_ids[0])
                if ability.event.subject_ids
                else None
            )
            valid = (
                isinstance(entering, Permanent)
                and self.is_authoritative(entering, "battlefield")
                and entering.controller == ability.controller
                and "Artifact" in entering.type_line
                and self.is_authoritative(source_permanent, "battlefield")
            )
            if valid:
                self.place_counters(
                    source_permanent,
                    "+1/+1",
                    1,
                    source_card=ability.source_card.name,
                    oracle_fragment=ability.oracle_fragment,
                )
                self.log(
                    "artifact_entry_counter_resolved",
                    stack_object_id=ability.object_id,
                    trigger_id=ability.trigger_id,
                    event_id=ability.event.event_id,
                    source_id=ability.source_id,
                    entered_id=entering.object_id,
                    quantity=1,
                    counter_type="+1/+1",
                )
            else:
                self.log(
                    "artifact_entry_counter_failed_closed",
                    stack_object_id=ability.object_id,
                    trigger_id=ability.trigger_id,
                )
        elif ability.effect is TriggerEffect.RAPHAEL_ALLIANCE_EXILE:
            source = self._objects.get(ability.source_id)
            if (
                not isinstance(source, Permanent)
                or not self.is_authoritative(source, "battlefield")
                or not self.raphael_exile_chooser(ability.controller, ability.source_id)
            ):
                self.log("raphael_alliance_exile_declined", source_id=ability.source_id)
            elif self.players[ability.controller].library:
                top = self.players[ability.controller].library[-1]
                moved = self.move_object(top, "exile", reason="raphael_alliance_exile")
                self._raphael_linked_exile.setdefault(ability.source_id, []).append(
                    (moved.object_id, moved.card, source.object_id)
                )
                self.log(
                    "raphael_linked_exile",
                    source_id=ability.source_id,
                    exiled_object_id=moved.object_id,
                    card=moved.card.name,
                    event_id=ability.event.event_id,
                )
            else:
                self.log("raphael_alliance_exile_empty", source_id=ability.source_id)
        elif ability.effect is TriggerEffect.RAPHAEL_ATTACK_PLAY:
            source = self._objects.get(ability.source_id)
            links = tuple(self._raphael_linked_exile.get(ability.source_id, ()))
            if isinstance(source, Permanent) and self.is_authoritative(source, "battlefield"):
                options = tuple(
                    item[0]
                    for item in links
                    if self._objects.get(item[0]) is not None
                    and self.is_authoritative(self._objects[item[0]], "exile")
                )
                chosen = self.raphael_play_chooser(ability.controller, ability.source_id, options)
                self._raphael_permissions[ability.source_id] = (
                    self.turn,
                    chosen if chosen in options else None,
                )
                self.log(
                    "raphael_play_permission_created",
                    source_id=ability.source_id,
                    exiled_object_ids=list(options),
                    chosen_object_id=chosen if chosen in options else None,
                    expires_turn=self.turn,
                )
            else:
                self.log("raphael_attack_source_departed", source_id=ability.source_id)
        elif ability.effect is TriggerEffect.ALLIANCE_COUNTER and source_permanent is not None:
            match = self.interpreter.ALLIANCE_TARGET_PLUS_COUNTER.fullmatch(ability.oracle_fragment)
            assert match is not None
            candidates = tuple(
                permanent
                for permanent in self.players[ability.controller].battlefield
                if permanent.card.is_creature
            )
            target_id = self.counter_target_chooser(
                ability.controller,
                ability.source_id,
                tuple(candidate.object_id for candidate in candidates),
            )
            target = next(
                (candidate for candidate in candidates if candidate.object_id == target_id), None
            )
            if target is None:
                raise ValueError("counter target chooser must return a listed creature")
            self.place_counters(
                target,
                "+1/+1",
                int(match.group(1) or 1),
                source_card=ability.source_card.name,
                oracle_fragment=ability.oracle_fragment,
            )
        elif ability.effect is TriggerEffect.ALLIANCE_MODAL and source_permanent is not None:
            fragments = self.interpreter.fragments(ability.source_card)
            modes = tuple(fragment for fragment in fragments if fragment.startswith("• "))
            chosen = self.alliance_modes_chosen.setdefault(ability.source_id, set())
            available = tuple(mode for mode in modes if mode not in chosen)
            if not available:
                self.log("alliance_no_available_mode", source=ability.source_card.name)
            else:
                mode = self.alliance_mode_chooser(ability.controller, ability.source_id, available)
                if mode not in available:
                    raise ValueError("Alliance mode chooser must return an available mode")
                chosen.add(mode)
                token_coverage = self.interpreter.token_semantic_coverage(ability.source_card, mode)
                if self.interpreter.SELF_PLUS_COUNTER_MODE.fullmatch(mode):
                    self.place_counters(
                        source_permanent,
                        "+1/+1",
                        1,
                        source_card=ability.source_card.name,
                        oracle_fragment=mode,
                    )
                elif (
                    token_coverage is not None
                    and token_coverage.payload_executable
                    and token_coverage.parent_executable
                ):
                    self.create_tokens(
                        ability.controller,
                        token_coverage.program,
                        source_card=ability.source_card.name,
                        oracle_fragment=mode,
                        source_id=ability.source_id,
                    )
                elif (
                    (
                        scry_coverage := self.interpreter.scry_semantic_coverage(
                            ability.source_card, mode
                        )
                    )
                    is not None
                    and scry_coverage.coverage.payload_executable
                    and scry_coverage.coverage.parent_executable
                ):
                    self.scry(
                        ability.controller,
                        scry_coverage.program,
                        source_card=ability.source_card.name,
                        oracle_fragment=mode,
                        source_id=ability.source_id,
                    )
                else:
                    self.log(
                        "alliance_mode_not_executed",
                        source=ability.source_card.name,
                        oracle_fragment=mode,
                        reason="chosen_mode_semantics_not_implemented",
                    )
        elif ability.effect is TriggerEffect.LIFE_GAIN_COUNTER and source_permanent is not None:
            self.place_counters(
                source_permanent,
                "+1/+1",
                1,
                source_card=ability.source_card.name,
                oracle_fragment=ability.oracle_fragment,
            )
        elif ability.effect is TriggerEffect.ATTACK_PT and source_permanent is not None:
            match = self.interpreter.ATTACK_OTHER_ATTACKERS_UNTIL_EOT.fullmatch(
                ability.oracle_fragment
            )
            assert match is not None
            for subject in subjects:
                if (
                    isinstance(subject, Permanent)
                    and subject is not source_permanent
                    and self.is_authoritative(subject, "battlefield")
                ):
                    self.apply_pt_modifier(
                        subject,
                        int(match.group(1)),
                        int(match.group(2)),
                        duration="until_end_of_turn",
                        source_card=ability.source_card.name,
                        oracle_fragment=ability.oracle_fragment,
                    )
        record_resolution = (
            self._record_stun_event if ability.effect is TriggerEffect.ETB_TAP_STUN else self.log
        )
        if ability_resolved:
            record_resolution(
                "trigger_resolved",
                stack_object_id=ability.object_id,
                event_id=ability.event.event_id,
                source=ability.source_card.name,
                source_id=ability.source_id,
                oracle_fragment=ability.oracle_fragment,
                effect=ability.effect.value,
                trigger_id=ability.trigger_id,
            )
        else:
            self.log(
                "trigger_resolution_skipped",
                stack_object_id=ability.object_id,
                event_id=ability.event.event_id,
                source_id=ability.source_id,
                oracle_fragment=ability.oracle_fragment,
                effect=ability.effect.value,
                trigger_id=ability.trigger_id,
                reason="all_targets_illegal",
            )

    def _drain_triggered_abilities(self) -> None:
        """Immediate compatibility drain until Priority owns all-pass resolution."""
        while (
            not self.terminal and self.stack and isinstance(self.stack[-1], TriggeredAbilityObject)
        ):
            if (
                self.stack[-1].effect is TriggerEffect.CREATE_TOKEN
                and self.stack[-1].event.kind is RulesEventKind.SPELL_CAST
            ):
                self._begin_priority_window()
                return
            if self.stack[-1].effect in {
                TriggerEffect.LTB_MUTAGEN,
                TriggerEffect.PARAMECIA_EXILE_CHOICE,
                TriggerEffect.PARAMECIA_REFLEXIVE_RETURN,
                TriggerEffect.RAPHAEL_ALLIANCE_EXILE,
                TriggerEffect.RAPHAEL_ATTACK_PLAY,
                TriggerEffect.ETB_VIGILANTE,
                TriggerEffect.VIGILANTE_DISCARD,
                TriggerEffect.ETB_KRANG_REFILL,
                TriggerEffect.ETB_MILL_THREE,
                TriggerEffect.ETB_JURY_RIG,
                TriggerEffect.ETB_FOOD_SEARCH,
                TriggerEffect.ETB_DRAW_DISCARD,
                TriggerEffect.COMBAT_DAMAGE_DRAW_DISCARD,
                TriggerEffect.ETB_MILL_DRAW_DISCARD,
                TriggerEffect.CLASS_LEVEL_TWO_RECOVERY,
                TriggerEffect.DISCARD_DRAW,
                TriggerEffect.DIES_DRAW,
                TriggerEffect.ETB_DRAIN_GAIN_SCRY,
                TriggerEffect.ETB_SELF_LIFE_GAIN,
                TriggerEffect.PERMANENT_LEFT_SELF_COUNTER,
                TriggerEffect.ETB_ARTIFACT_DRAW,
                TriggerEffect.ETB_TAP_STUN,
                TriggerEffect.DEAL_DAMAGE,
                TriggerEffect.APRIL_END_STEP_DRAW,
                TriggerEffect.ROCK_SOLDIERS_ETB_DESTROY,
                TriggerEffect.SHREDDER_DEATHTOUCH,
                TriggerEffect.ALLIANCE_TEMPORARY_KEYWORD_CHOICE,
            }:
                self._begin_priority_window()
                return
            self._resolve_triggered_ability(self.stack[-1])

    def _validate_ltb_mutagen_departure(
        self, source: Permanent, fragment: str, event: RulesEvent, controller: int
    ) -> None:
        key = (source.object_id, event.event_id, fragment)
        anchor = self._ltb_mutagen_departures.get(key)
        self._authenticate_original_rules_event(event)
        if anchor is None:
            raise ValueError("LTB Mutagen lacks original departure provenance")
        original, card, original_event, replacement, departure = anchor
        records = [
            item
            for item in self.events
            if item.get("event") == "zone_changed"
            and item.get("source_object_id") == source.object_id
        ]
        if (
            source is not original
            or self._objects.get(source.object_id) is not source
            or source.card is not card
            or source.zone != "former"
            or source.controller != controller
            or self._objects.get(replacement.object_id) is not replacement
            or replacement.card is not card
            or event is not original_event
            or self._rules_events.get(event.event_id) is not event
            or event.kind is not RulesEventKind.PERMANENT_LEFT
            or event.source_id != source.object_id
            or event.subject_ids != (source.object_id,)
            or event.player_index != controller
            or (source.object_id, controller) not in event.battlefield_authority
            or (source.object_id, controller, source.type_line, True)
            not in event.last_known_battlefield
            or len(records) != 1
            or tuple(records[0].items()) != departure
            or records[0]["source_zone"] != "battlefield"
            or records[0]["destination_zone"] == "battlefield"
            or records[0]["destination_object_id"] != replacement.object_id
            or fragment not in self.interpreter.fragments(card)
            or self.interpreter.ltb_mutagen_semantic_coverage(card, fragment) is None
        ):
            raise ValueError("LTB Mutagen departure provenance is stale or relinked")

    def _validate_ltb_mutagen_trigger(self, ability: TriggeredAbilityObject) -> None:
        if not self._priority_resolution_in_progress and (
            self.priority_state is None or not self.priority_state.resolution_pending
        ):
            raise ValueError("LTB Mutagen requires Priority resolution")
        anchor = self._ltb_mutagen_anchors.get(ability.object_id)
        if anchor is None:
            raise ValueError("LTB Mutagen lacks original Stack provenance")
        original, trigger = anchor
        source = self._objects.get(trigger.source_id)
        if (
            ability is not original
            or self._objects.get(ability.object_id) is not ability
            or self._triggers.get(ability.trigger_id) is not trigger
            or ability.event is not trigger.event
            or ability.controller != trigger.controller
            or ability.source_id != trigger.source_id
            or ability.source_card is not trigger.source_card
            or ability.oracle_fragment != trigger.oracle_fragment
            or ability.effect is not TriggerEffect.LTB_MUTAGEN
            or ability.trigger_id in self._ltb_mutagen_consumed
            or not isinstance(source, Permanent)
        ):
            raise ValueError("LTB Mutagen trigger provenance is stale, relinked or consumed")
        self._validate_ltb_mutagen_departure(
            source, ability.oracle_fragment, ability.event, ability.controller
        )

    def _resolve_ltb_mutagen(self, ability: TriggeredAbilityObject) -> None:
        self._validate_ltb_mutagen_trigger(ability)
        if ability.zone != "former":
            raise ValueError("LTB Mutagen requires its resolving Stack object")
        self._ltb_mutagen_consumed.add(ability.trigger_id)
        coverage = self.interpreter.ltb_mutagen_semantic_coverage(
            ability.source_card, ability.oracle_fragment
        )
        assert coverage is not None
        tokens = self.create_tokens(
            ability.controller,
            coverage.program,
            source_card=ability.source_card.name,
            source_id=ability.source_id,
            oracle_fragment=ability.oracle_fragment,
        )
        if len(tokens) != 1 or any(
            not self.is_authoritative(token, "battlefield")
            or not token.is_token
            or token.card is not coverage.program.definition
            or token.owner != ability.controller
            or token.controller != ability.controller
            for token in tokens
        ):
            raise ValueError("LTB Mutagen token creation is not authoritative")
        creation = [
            e
            for e in self.events
            if e.get("event") == "tokens_created" and e.get("object_ids") == [tokens[0].object_id]
        ]
        if len(creation) != 1:
            raise ValueError("LTB Mutagen lacks unique token creation evidence")
        self.log(
            "ltb_mutagen_resolved",
            event_id=ability.event.event_id,
            trigger_id=ability.trigger_id,
            stack_object_id=ability.object_id,
            source_id=ability.source_id,
            controller=ability.controller,
            oracle_fragment=ability.oracle_fragment,
            creation_event_id=creation[0]["event_id"],
            token_id=tokens[0].object_id,
            token_owner=tokens[0].owner,
            token_controller=tokens[0].controller,
            token_type_line=tokens[0].type_line,
            token_oracle_text=tokens[0].card.oracle_text,
            activation_supported=False,
        )

    @staticmethod
    def validate_ltb_mutagen_snapshot_evidence(snapshot: dict[str, object]) -> None:
        """Reconstruct only the bounded leave/Mutagen creation chain, not activation."""
        events = snapshot.get("events", [])
        deliveries = [
            (i, e) for i, e in enumerate(events) if e.get("event") == "ltb_mutagen_resolved"
        ]
        resolutions = [
            e
            for e in events
            if e.get("event") == "trigger_resolved" and e.get("effect") == "ltb_mutagen"
        ]
        if len(deliveries) != len(resolutions):
            raise ValueError("LTB Mutagen evidence lacks unique resolution")
        seen_leaves, seen_tokens = set(), set()
        definition = CardInterpreter.PREDEFINED_TOKENS["mutagen"]
        for delivery_cursor, item in deliveries:
            try:
                source, leave_id, token = item["source_id"], item["event_id"], item["token_id"]
                controller = item["controller"]
                assert controller in (0, 1)
                assert (source, leave_id) not in seen_leaves and token not in seen_tokens
                seen_leaves.add((source, leave_id))
                seen_tokens.add(token)
                assert item["oracle_fragment"] == CardInterpreter.LTB_MUTAGEN_FRAGMENT
                assert item["token_owner"] == item["token_controller"] == controller
                assert item["token_type_line"] == definition.type_line
                assert item["token_oracle_text"] == definition.oracle_text
                assert item["activation_supported"] is False

                def unique(kind, key, value):
                    matches = [
                        (i, e)
                        for i, e in enumerate(events)
                        if e.get("event") == kind and e.get(key) == value
                    ]
                    assert len(matches) == 1
                    return matches[0]

                departure_cursor, departure = unique("zone_changed", "source_object_id", source)
                leave_cursor, leave = unique("rules_event", "event_id", leave_id)
                pending_cursor, pending = unique(
                    "trigger_pending", "trigger_id", item["trigger_id"]
                )
                stack_cursor, stacked = unique(
                    "trigger_stacked", "stack_object_id", item["stack_object_id"]
                )
                permit_cursor, permit = unique(
                    "stack_resolution_permitted", "stack_object_id", item["stack_object_id"]
                )
                creation_cursor, creation = unique(
                    "rules_event", "event_id", item["creation_event_id"]
                )
                payload_cursor, payload = unique(
                    "tokens_created", "event_id", item["creation_event_id"]
                )
                resolved_cursor, resolved = unique(
                    "trigger_resolved", "stack_object_id", item["stack_object_id"]
                )
                assert (
                    departure_cursor
                    < leave_cursor
                    < pending_cursor
                    < stack_cursor
                    < permit_cursor
                    < creation_cursor
                    < payload_cursor
                    < delivery_cursor
                    < resolved_cursor
                )
                assert (
                    departure["source_zone"] == "battlefield"
                    and departure["destination_zone"] != "battlefield"
                )
                assert departure["destination_object_id"] != source
                assert leave["rules_event"] == "permanent_left"
                assert leave["source_id"] == source and leave["subject_ids"] == [source]
                assert {"object_id": source, "controller": controller} in leave[
                    "battlefield_authority"
                ]
                assert any(
                    x["object_id"] == source
                    and x["controller"] == controller
                    and x["is_creature"] is True
                    for x in leave["last_known_battlefield"]
                )
                assert (
                    pending["event_id"] == stacked["event_id"] == resolved["event_id"] == leave_id
                )
                assert stacked["trigger_id"] == resolved["trigger_id"] == item["trigger_id"]
                assert (
                    pending["oracle_fragment"]
                    == resolved["oracle_fragment"]
                    == item["oracle_fragment"]
                )
                assert resolved["source_id"] == source and resolved["effect"] == "ltb_mutagen"
                passes = [
                    e
                    for e in events[stack_cursor:permit_cursor]
                    if e.get("event") == "priority_passed"
                    and e.get("priority_epoch") == permit["priority_epoch"]
                ]
                assert len(passes) >= 2 and passes[-1]["resolution_pending"] is True
                assert {passes[-1]["player_index"], passes[-2]["player_index"]} == {0, 1}
                assert creation["rules_event"] == "tokens_created" and creation["subject_ids"] == [
                    token
                ]
                assert {"object_id": token, "controller": controller} in creation[
                    "battlefield_authority"
                ]
                assert {
                    "object_id": token,
                    "controller": controller,
                    "type_line": definition.type_line,
                } in creation["battlefield_characteristics"]
                assert (
                    payload["source_id"] == source
                    and payload["oracle_fragment"] == item["oracle_fragment"]
                )
                assert (
                    payload["quantity"] == 1
                    and payload["object_ids"] == [token]
                    and payload["token"] == definition.name
                )
                assert (
                    pending["controller"]
                    == stacked["controller"]
                    == leave["player"]
                    == creation["player"]
                    == payload["creator"]
                    == payload["controller"]
                )
                originals = snapshot.get("rules_event_evidence", [])
                for event_id, ledger in ((leave_id, leave), (item["creation_event_id"], creation)):
                    matches = [e for e in originals if e["event_id"] == event_id]
                    assert len(matches) == 1
                    original = matches[0]
                    assert original["kind"] == ledger["rules_event"]
                    assert original["player_index"] == controller
                    for key in (
                        "source_id",
                        "subject_ids",
                        "battlefield_authority",
                        "battlefield_characteristics",
                        "last_known_battlefield",
                    ):
                        assert original[key] == ledger[key]
            except (AssertionError, KeyError, IndexError, TypeError) as error:
                raise ValueError("LTB Mutagen evidence does not reconstruct") from error

    def _validate_dies_draw_trigger(self, ability: TriggeredAbilityObject) -> None:
        """Authenticate one self-death trigger from frozen event and zone-change provenance."""
        event = ability.event
        source = self._objects.get(ability.source_id)
        last_known = event.last_known_battlefield
        departures = [
            item
            for item in self.events
            if item.get("event") == "zone_changed"
            and item.get("source_object_id") == ability.source_id
            and item.get("source_zone") == "battlefield"
            and item.get("destination_zone") == "graveyard"
        ]
        if (
            event.kind is not RulesEventKind.CREATURE_DIED
            or self._rules_events.get(event.event_id) is not event
            or event.source_id != ability.source_id
            or event.subject_ids != (ability.source_id,)
            or event.player_index != ability.controller
            or (ability.source_id, ability.controller) not in event.battlefield_authority
            or len(last_known) != 1
            or last_known[0][0] != ability.source_id
            or last_known[0][1] != ability.controller
            or not last_known[0][2]
            or last_known[0][3] is not True
            or ("Creature" in last_known[0][2]) is not last_known[0][3]
            or len(departures) != 1
            or not isinstance(source, Permanent)
            or source.zone != "former"
            or source.controller != ability.controller
            or source.card is not ability.source_card
        ):
            raise ValueError("dies/Draw trigger has mismatched death provenance")

    def _controlled_artifact_ids(self, controller: int) -> tuple[str, ...]:
        """Return authoritative battlefield artifacts controlled by one player."""
        return tuple(
            sorted(
                permanent.object_id
                for permanent in self.players[controller].battlefield
                if self.is_authoritative(permanent, "battlefield")
                and "Artifact" in permanent.type_line
            )
        )

    def _record_stun_event(self, kind: str, **details: object) -> None:
        cursor = len(self.events)
        self.log(kind, **details)
        self._stun_history.append((cursor, tuple(self.events[cursor].items())))

    @staticmethod
    def _validate_stun_targeting_dependencies(target: Permanent) -> None:
        # These keyword/cost systems are absent. Do not silently target through them.
        text = " ".join((*target.rules_card.keywords, target.rules_card.oracle_text))
        if re.search(
            r"\b(?:hexproof|shroud|ward|protection)\b|can't be (?:the )?target", text, re.I
        ):
            raise ValueError("stun targeting dependency is not implemented")

    def _select_stun_target(
        self, ability: TriggeredAbilityObject, trigger: TriggerInstance
    ) -> None:
        self._authenticate_original_rules_event(trigger.event)
        source = self._objects.get(trigger.source_id)
        if (
            not isinstance(source, Permanent)
            or source.card is not trigger.source_card
            or trigger.event.kind is not RulesEventKind.CREATURE_ENTERED
            or trigger.event.subject_ids != (trigger.source_id,)
            or trigger.event.player_index != trigger.controller
            or (trigger.source_id, trigger.controller) not in trigger.event.battlefield_authority
            or trigger.oracle_fragment not in self.interpreter.fragments(trigger.source_card)
            or not self.interpreter.etb_tap_stun_semantic_coverage(
                trigger.source_card, trigger.oracle_fragment
            ).fully_supported
        ):
            raise ValueError("stun trigger has invalid entry provenance")
        targets = tuple(
            permanent
            for player in self.players
            for permanent in player.battlefield
            if self.is_authoritative(permanent, "battlefield") and "Creature" in permanent.type_line
        )
        offered = tuple(sorted(target.object_id for target in targets))
        choice = self.stun_target_chooser(trigger.controller, trigger.source_id, (*offered, None))
        if choice is not None and (not isinstance(choice, str) or choice not in offered):
            raise ValueError("stun target chooser must return a listed creature or None")
        target = next((target for target in targets if target.object_id == choice), None)
        if target is not None and (
            not self.is_authoritative(target, "battlefield") or "Creature" not in target.type_line
        ):
            raise ValueError("stun target became stale during selection")
        if target is not None:
            self._validate_stun_targeting_dependencies(target)
        ability.target_id = choice
        cursor = len(self.events)
        self._record_stun_event(
            "stun_target_selected",
            stack_object_id=ability.object_id,
            trigger_id=trigger.trigger_id,
            event_id=trigger.event.event_id,
            source_id=trigger.source_id,
            target_id=choice,
            offered_ids=offered,
            controller=trigger.controller,
            oracle_fragment=trigger.oracle_fragment,
        )
        self._stun_selections[ability.object_id] = StunTargetSelection(
            ability,
            trigger,
            source,
            target,
            choice,
            offered,
            None if target is None else target.card,
            cursor,
        )

    def _validate_stun_trigger(self, ability: TriggeredAbilityObject) -> None:
        selection = self._stun_selections.get(ability.object_id)
        if selection is None or selection.ability is not ability:
            raise ValueError("stun trigger lacks authoritative selection provenance")
        trigger = selection.trigger
        self._authenticate_original_rules_event(trigger.event)
        if (
            self._objects.get(ability.object_id) is not ability
            or self._triggers.get(trigger.trigger_id) is not trigger
            or ability.trigger_id != trigger.trigger_id
            or ability.effect is not TriggerEffect.ETB_TAP_STUN
            or ability.source_id != trigger.source_id
            or ability.controller != trigger.controller
            or ability.source_card is not trigger.source_card
            or ability.oracle_fragment != trigger.oracle_fragment
            or ability.event is not trigger.event
            or ability.target_id != selection.target_id
            or self._objects.get(trigger.source_id) is not selection.source
            or selection.source.object_id != trigger.source_id
            or selection.source.card is not trigger.source_card
            or selection.source.zone not in {"battlefield", "former"}
            or (
                selection.source.zone == "battlefield"
                and not self.is_authoritative(selection.source, "battlefield")
            )
            or (
                selection.target is not None
                and (
                    self._objects.get(selection.target_id) is not selection.target
                    or selection.target.object_id != selection.target_id
                    or selection.target.card is not selection.target_card
                )
            )
        ):
            raise ValueError("stun trigger has mismatched source/target incarnation provenance")

    @staticmethod
    def validate_stun_snapshot_evidence(snapshot: dict[str, object]) -> None:
        """Cross-check the bounded serialized ledger against tap/counter/trigger history."""
        events = snapshot.get("events", [])
        history = snapshot.get("stun_history") or []
        indexed = {}
        selections = {}
        resolutions = {}
        counts = {}
        for item in history:
            cursor, record = item["event_cursor"], item["record"]
            if (
                not isinstance(cursor, int)
                or isinstance(cursor, bool)
                or cursor < 0
                or cursor >= len(events)
                or cursor in indexed
                or events[cursor] != record
            ):
                raise ValueError("stun authoritative history was modified")
            indexed[cursor] = record
            kind = record.get("event")
            stack_id = record.get("stack_object_id")
            target_id = record.get("target_id")
            if kind == "stun_target_selected":
                if stack_id in selections or (
                    target_id is not None and target_id not in record["offered_ids"]
                ):
                    raise ValueError("stun target selection history is invalid")
                selections[stack_id] = record
            elif kind == "counters_placed":
                before = counts.get(target_id, 0)
                quantity = record.get("quantity")
                if (
                    record.get("counter_type") != "stun"
                    or not isinstance(quantity, int)
                    or isinstance(quantity, bool)
                    or quantity <= 0
                    or record.get("total") != before + quantity
                ):
                    raise ValueError("stun counter placement history is invalid")
                counts[target_id] = before + quantity
            elif kind == "stun_untap_replaced":
                before = counts.get(target_id, 0)
                if (
                    before < 1
                    or record.get("counters_before") != before
                    or record.get("counters_after") != before - 1
                    or record.get("quantity_removed") != 1
                    or record.get("tapped_before") is not True
                    or record.get("tapped_after") is not True
                ):
                    raise ValueError("stun untap replacement history is invalid")
                counts[target_id] = before - 1
            elif kind == "stun_etb_resolved":
                selection = selections.get(stack_id)
                if (
                    selection is None
                    or stack_id in resolutions
                    or any(
                        record.get(key) != selection.get(key)
                        for key in (
                            "source_id",
                            "target_id",
                            "trigger_id",
                            "event_id",
                            "controller",
                            "oracle_fragment",
                        )
                    )
                ):
                    raise ValueError("stun resolution has invalid target/source history")
                if record.get("applied") is True:
                    placement = indexed.get(record.get("placement_cursor"), {})
                    taps = [
                        event
                        for event in indexed.values()
                        if event.get("event") == "stun_target_tapped"
                        and event.get("stack_object_id") == stack_id
                    ]
                    if (
                        target_id is None
                        or len(taps) != 1
                        or taps[0].get("target_id") != target_id
                        or taps[0].get("source_id") != record.get("source_id")
                        or taps[0].get("tapped_before") != record.get("tapped_before")
                        or taps[0].get("tapped_after") is not True
                        or record.get("tapped_after") is not True
                        or placement.get("event") != "counters_placed"
                        or placement.get("quantity") != 1
                        or placement.get("total") != record.get("counters_after")
                        or record.get("counters_after") != record.get("counters_before") + 1
                        or any(
                            placement.get(key) != record.get(key)
                            for key in (
                                "target_id",
                                "source_id",
                                "stack_object_id",
                                "oracle_fragment",
                            )
                        )
                    ):
                        raise ValueError("stun resolution lacks authoritative tap/counter history")
                elif (
                    record.get("applied") is not False or record.get("placement_cursor") is not None
                ):
                    raise ValueError("stun no-effect history is invalid")
                resolutions[stack_id] = record
            elif kind == "trigger_resolved":
                resolved = resolutions.get(stack_id)
                if resolved is None or any(
                    resolved.get(key) != record.get(key)
                    for key in ("source_id", "trigger_id", "event_id", "oracle_fragment")
                ):
                    raise ValueError("stun execution lacks authoritative resolution history")
        for cursor, event in enumerate(events):
            if (
                event.get("event") == "trigger_resolved"
                and event.get("oracle_fragment") == CardInterpreter.ETB_TAP_STUN
                and cursor not in indexed
            ):
                raise ValueError("stun execution lacks authoritative resolution history")

    def _validate_stun_history(self) -> None:
        for selection in self._stun_selections.values():
            self._validate_stun_trigger(selection.ability)
        self.validate_stun_snapshot_evidence(
            {
                "events": self.events,
                "stun_history": [
                    {"event_cursor": cursor, "record": dict(record)}
                    for cursor, record in self._stun_history
                ],
            }
        )
        counts = {}
        for _cursor, record in self._stun_history:
            event = dict(record)
            if event["event"] == "counters_placed":
                counts[event["target_id"]] = event["total"]
            elif event["event"] == "stun_untap_replaced":
                counts[event["target_id"]] = event["counters_after"]
        for player in self.players:
            for permanent in player.battlefield:
                count = permanent.counters.get("stun", 0)
                if not isinstance(count, int) or isinstance(count, bool) or count < 0:
                    raise ValueError("counter quantities must be nonnegative integers")
                if count != counts.get(permanent.object_id, 0):
                    raise ValueError("stun counter state disagrees with authoritative history")

    def untap_permanent(self, permanent: Permanent) -> None:
        """Apply the single stun replacement to an authoritative untap attempt."""
        if not isinstance(permanent, Permanent) or not self.is_authoritative(
            permanent, "battlefield"
        ):
            raise ValueError("untap requires an authoritative battlefield permanent")
        if not permanent.tapped:
            return
        count = permanent.counters.get("stun", 0)
        if not isinstance(count, int) or isinstance(count, bool) or count < 0:
            raise ValueError("invalid stun counter state")
        if count:
            if count == 1:
                del permanent.counters["stun"]
            else:
                permanent.counters["stun"] = count - 1
            self._record_stun_event(
                "stun_untap_replaced",
                target_id=permanent.object_id,
                controller=permanent.controller,
                counters_before=count,
                counters_after=count - 1,
                quantity_removed=1,
                tapped_before=True,
                tapped_after=True,
            )
        else:
            permanent.tapped = False
            self.log("permanent_untapped", target_id=permanent.object_id)

    def _validate_etb_artifact_draw_provenance(
        self,
        *,
        controller: int,
        source_id: str,
        source_card: CardFact,
        oracle_fragment: str,
        event: RulesEvent,
        trigger_id: str | None = None,
        require_current_condition: bool,
        allow_condition_failure: bool = False,
    ) -> bool:
        """Authenticate the self-ETB event and both intervening-if artifact checks."""
        self._authenticate_original_rules_event(event)
        coverage = self.interpreter.etb_artifact_draw_semantic_coverage(
            source_card, oracle_fragment
        )
        source = self._objects.get(source_id)
        trigger = None if trigger_id is None else self._triggers.get(trigger_id)
        event_characteristics = {
            object_id: (event_controller, type_line)
            for object_id, event_controller, type_line in event.battlefield_characteristics
        }
        event_artifact_ids = tuple(
            sorted(
                object_id
                for object_id, (event_controller, type_line) in event_characteristics.items()
                if event_controller == controller and "Artifact" in type_line
            )
        )
        if (
            coverage is None
            or not coverage.fully_supported
            or event.kind is not RulesEventKind.CREATURE_ENTERED
            or self._rules_events.get(event.event_id) is not event
            or event.subject_ids != (source_id,)
            or event.player_index != controller
            or (source_id, controller) not in event.battlefield_authority
            or event_characteristics.get(source_id, (None, ""))[0] != controller
            or not event_artifact_ids
            or not isinstance(source, Permanent)
            or source.card is not source_card
            or source.zone not in {"battlefield", "former"}
            or (
                trigger_id is not None
                and (
                    trigger is None
                    or trigger.controller != controller
                    or trigger.source_id != source_id
                    or trigger.source_card is not source_card
                    or trigger.oracle_fragment != oracle_fragment
                    or trigger.effect is not TriggerEffect.ETB_ARTIFACT_DRAW
                    or trigger.event is not event
                )
            )
        ):
            raise ValueError("ETB artifact/Draw trigger has mismatched entry provenance")
        current_condition = bool(self._controlled_artifact_ids(controller))
        if require_current_condition and not current_condition and not allow_condition_failure:
            raise ValueError("ETB artifact/Draw resolution condition is false")
        return current_condition if require_current_condition else True

    def _validate_april_end_step_trigger(self, ability: TriggeredAbilityObject) -> None:
        event = ability.event
        source = self._objects.get(ability.source_id)
        trigger = self._triggers.get(ability.trigger_id)
        coverage = self.interpreter.april_end_step_draw_semantic_coverage(
            ability.source_card, ability.oracle_fragment
        )
        self._authenticate_original_rules_event(event)
        if (
            ability.effect is not TriggerEffect.APRIL_END_STEP_DRAW
            or coverage is None
            or not coverage.fully_supported
            or self._rules_events.get(event.event_id) is not event
            or event.kind is not RulesEventKind.BEGINNING_OF_END_STEP
            or event.player_index != ability.controller
            or event.active_player != ability.controller
            or event.turn != self.turn
            or event.step != TurnStep.END_STEP.value
            or ability.source_id not in event.subject_ids
            or (ability.source_id, ability.controller) not in event.battlefield_authority
            or not isinstance(source, Permanent)
            or source.card is not ability.source_card
            or source.zone not in {"battlefield", "former"}
            or trigger is None
            or trigger.event is not event
            or trigger.controller != ability.controller
            or trigger.source_id != ability.source_id
            or trigger.source_card is not ability.source_card
            or trigger.oracle_fragment != ability.oracle_fragment
            or trigger.effect is not ability.effect
        ):
            raise ValueError("April end-step trigger has mismatched source/event provenance")
        if any(
            item.get("event") == "trigger_resolved"
            and item.get("stack_object_id") == ability.object_id
            for item in self.events
        ):
            raise ValueError("April end-step trigger has already resolved")

    def _resolve_april_end_step_draw(self, ability: TriggeredAbilityObject) -> None:
        self._validate_april_end_step_trigger(ability)
        card_types, cast_events = self._april_cast_type_evidence(
            ability.controller, ability.event.turn
        )
        player = self.players[ability.controller]
        hand_before = tuple(card.object_id for card in player.hand)
        library_before = tuple(card.object_id for card in player.library)
        draw_succeeded = self.draw(player, len(card_types))
        hand_after = tuple(card.object_id for card in player.hand)
        library_after = tuple(card.object_id for card in player.library)
        before_ids = set(hand_before)
        drawn_ids = tuple(object_id for object_id in hand_after if object_id not in before_ids)
        self.log(
            "april_end_step_draw_committed",
            event_id=ability.event.event_id,
            stack_object_id=ability.object_id,
            trigger_id=ability.trigger_id,
            source_id=ability.source_id,
            source_oracle_id=ability.source_card.oracle_id,
            source_card=ability.source_card.name,
            controller=ability.controller,
            turn=ability.event.turn,
            oracle_fragment=ability.oracle_fragment,
            card_types=list(card_types),
            cast_event_ids_by_type={key: list(value) for key, value in cast_events.items()},
            requested_draw_count=len(card_types),
            drawn_object_ids=list(drawn_ids),
            draw_succeeded=draw_succeeded,
            hand_before=list(hand_before),
            hand_after=list(hand_after),
            library_before=list(library_before),
            library_after=list(library_after),
        )

    def _validate_etb_drain_gain_scry_trigger(self, ability: TriggeredAbilityObject) -> None:
        """Authenticate the bounded compound trigger against its exact self-ETB event."""
        event = ability.event
        source = self._objects.get(ability.source_id)
        coverage = self.interpreter.etb_drain_gain_scry_semantic_coverage(
            ability.source_card, ability.oracle_fragment
        )
        if (
            ability.effect is not TriggerEffect.ETB_DRAIN_GAIN_SCRY
            or coverage is None
            or not coverage.fully_supported
            or event.kind is not RulesEventKind.CREATURE_ENTERED
            or self._rules_events.get(event.event_id) is not event
            or event.subject_ids != (ability.source_id,)
            or event.player_index != ability.controller
            or (ability.source_id, ability.controller) not in event.battlefield_authority
            or not isinstance(source, Permanent)
            or source.card is not ability.source_card
            or source.zone not in {"battlefield", "former"}
        ):
            raise ValueError("ETB drain/gain/Scry trigger has mismatched entry provenance")

    def _validate_etb_self_life_gain_trigger(self, ability: TriggeredAbilityObject) -> int:
        """Authenticate the self-entry event even if its source has since left play."""
        event = ability.event
        source = self._objects.get(ability.source_id)
        semantics = self.interpreter.etb_self_life_gain_semantics(
            ability.source_card, ability.oracle_fragment
        )
        trigger = self._triggers.get(ability.trigger_id)
        if (
            ability.effect is not TriggerEffect.ETB_SELF_LIFE_GAIN
            or semantics is None
            or not semantics[1].fully_supported
            or event.kind is not RulesEventKind.CREATURE_ENTERED
            or self._rules_events.get(event.event_id) is not event
            or event.subject_ids != (ability.source_id,)
            or event.player_index != ability.controller
            or (ability.source_id, ability.controller) not in event.battlefield_authority
            or not isinstance(source, Permanent)
            or source.card is not ability.source_card
            or source.zone not in {"battlefield", "former"}
            or trigger is None
            or trigger.controller != ability.controller
            or trigger.source_id != ability.source_id
            or trigger.source_card is not ability.source_card
            or trigger.oracle_fragment != ability.oracle_fragment
            or trigger.effect is not ability.effect
            or trigger.event is not event
        ):
            raise ValueError("ETB life-gain trigger has mismatched entry provenance")
        return semantics[0]

    def _validate_alliance_temporary_keyword_choice_trigger(
        self, ability: TriggeredAbilityObject
    ) -> None:
        """Authenticate Action #18 against its exact Alliance entry event and trigger."""
        event = ability.event
        source = self._objects.get(ability.source_id)
        trigger = self._triggers.get(ability.trigger_id)
        semantics = self.interpreter.temporary_keyword_choice_semantic_coverage(
            ability.source_card, ability.oracle_fragment
        )
        if (
            ability.effect is not TriggerEffect.ALLIANCE_TEMPORARY_KEYWORD_CHOICE
            or semantics is None
            or not semantics.coverage.fully_supported
            or event.kind is not RulesEventKind.CREATURE_ENTERED
            or self._rules_events.get(event.event_id) is not event
            or len(event.subject_ids) != 1
            or event.subject_ids[0] == ability.source_id
            or event.player_index != ability.controller
            or (ability.source_id, ability.controller) not in event.battlefield_authority
            or not isinstance(source, Permanent)
            or source.card is not ability.source_card
            or source.zone not in {"battlefield", "former"}
            or trigger is None
            or trigger.controller != ability.controller
            or trigger.source_id != ability.source_id
            or trigger.source_card is not ability.source_card
            or trigger.oracle_fragment != ability.oracle_fragment
            or trigger.effect is not ability.effect
            or trigger.event is not event
        ):
            raise ValueError("temporary-keyword trigger has mismatched Alliance provenance")

    def _detect_creature_entered_triggers(
        self,
        entering: Permanent,
        event: RulesEvent,
        enabled: set[TriggerEffect],
    ) -> None:
        """Detect one creature's triggers without prematurely placing or draining the batch."""
        if TriggerEffect.SNEAK_ETB_CONDITION in enabled:
            for fragment in self.interpreter.fragments(entering.rules_card):
                if self.interpreter.SNEAK_ETB_TEAM_UNTIL_EOT.fullmatch(fragment):
                    self._enqueue_trigger(
                        event, entering, fragment, TriggerEffect.SNEAK_ETB_CONDITION
                    )
        if TriggerEffect.CREATE_TOKEN in enabled:
            for fragment in self.interpreter.fragments(entering.rules_card):
                coverage = self.interpreter.token_semantic_coverage(entering.card, fragment)
                if (
                    coverage is not None
                    and coverage.payload_executable
                    and coverage.parent_executable
                    and re.match(r"^(?:When|Whenever) .+ enters(?: or attacks)?,", fragment)
                ):
                    self._enqueue_trigger(event, entering, fragment, TriggerEffect.CREATE_TOKEN)
        if TriggerEffect.SCRY in enabled:
            for fragment in self.interpreter.fragments(entering.rules_card):
                coverage = self.interpreter.scry_semantic_coverage(entering.card, fragment)
                if (
                    coverage is not None
                    and coverage.coverage.payload_executable
                    and coverage.coverage.parent_executable
                    and re.match(r"^When .+ enters, scry\b", fragment, re.I)
                ):
                    self._enqueue_trigger(event, entering, fragment, TriggerEffect.SCRY)
        if TriggerEffect.ETB_DRAIN_GAIN_SCRY in enabled:
            for fragment in self.interpreter.fragments(entering.rules_card):
                coverage = self.interpreter.etb_drain_gain_scry_semantic_coverage(
                    entering.card, fragment
                )
                if coverage is not None and coverage.fully_supported:
                    self._enqueue_trigger(
                        event, entering, fragment, TriggerEffect.ETB_DRAIN_GAIN_SCRY
                    )
        if TriggerEffect.DEAL_DAMAGE in enabled:
            for fragment in self.interpreter.fragments(entering.rules_card):
                semantics = self.interpreter.damage_semantic_coverage(entering.card, fragment)
                if (
                    semantics is not None
                    and semantics.coverage.fully_supported
                    and semantics.program.target_scope == "any_target"
                    and semantics.program.followup_amount is not None
                    and re.match(r"^When this .+ enters,", fragment, re.I)
                ):
                    self._enqueue_trigger(event, entering, fragment, TriggerEffect.DEAL_DAMAGE)
        if TriggerEffect.ETB_SELF_LIFE_GAIN in enabled:
            for fragment in self.interpreter.fragments(entering.rules_card):
                semantics = self.interpreter.etb_self_life_gain_semantics(entering.card, fragment)
                if semantics is not None and semantics[1].fully_supported:
                    self._enqueue_trigger(
                        event, entering, fragment, TriggerEffect.ETB_SELF_LIFE_GAIN
                    )
        if TriggerEffect.ROCK_SOLDIERS_ETB_DESTROY in enabled:
            for fragment in self.interpreter.fragments(entering.rules_card):
                coverage = self.interpreter.rock_soldiers_etb_semantic_coverage(
                    entering.card, fragment
                )
                if coverage is not None and coverage.fully_supported:
                    self._enqueue_trigger(
                        event, entering, fragment, TriggerEffect.ROCK_SOLDIERS_ETB_DESTROY
                    )
        if TriggerEffect.ETB_TAP_STUN in enabled:
            for fragment in self.interpreter.fragments(entering.rules_card):
                coverage = self.interpreter.etb_tap_stun_semantic_coverage(entering.card, fragment)
                if coverage is not None and coverage.fully_supported:
                    self._enqueue_trigger(event, entering, fragment, TriggerEffect.ETB_TAP_STUN)
        if (
            TriggerEffect.ARTIFACT_ENTRY_SELF_COUNTER in enabled
            and "Artifact" in entering.type_line
        ):
            for source in list(self.players[entering.controller].battlefield):
                if source is entering:
                    continue
                for fragment in self.interpreter.fragments(source.rules_card):
                    coverage = self.interpreter.artifact_entry_self_counter_semantic_coverage(
                        source.card, fragment
                    )
                    if coverage is not None and coverage.fully_supported:
                        self._enqueue_trigger(
                            event, source, fragment, TriggerEffect.ARTIFACT_ENTRY_SELF_COUNTER
                        )
        if TriggerEffect.ETB_ARTIFACT_DRAW in enabled:
            for fragment in self.interpreter.fragments(entering.rules_card):
                coverage = self.interpreter.etb_artifact_draw_semantic_coverage(
                    entering.card, fragment
                )
                if (
                    coverage is not None
                    and coverage.fully_supported
                    and self._controlled_artifact_ids(entering.controller)
                ):
                    self._enqueue_trigger(
                        event, entering, fragment, TriggerEffect.ETB_ARTIFACT_DRAW
                    )
        if "Artifact" in entering.type_line and not entering.card.is_creature:
            return
        for source in list(self.players[entering.controller].battlefield):
            if source is entering:
                continue
            fragments = self.interpreter.fragments(source.rules_card)
            for fragment in fragments:
                if (
                    TriggerEffect.ALLIANCE_PT in enabled
                    and self.interpreter.ALLIANCE_THIS_UNTIL_EOT.fullmatch(fragment)
                ):
                    self._enqueue_trigger(event, source, fragment, TriggerEffect.ALLIANCE_PT)
                if (
                    TriggerEffect.ALLIANCE_COUNTER in enabled
                    and self.interpreter.ALLIANCE_TARGET_PLUS_COUNTER.fullmatch(fragment)
                ):
                    self._enqueue_trigger(event, source, fragment, TriggerEffect.ALLIANCE_COUNTER)
                if (
                    TriggerEffect.RAPHAEL_ALLIANCE_EXILE in enabled
                    and fragment.startswith("Alliance")
                    and "may exile the top card of your library" in fragment
                ):
                    self._enqueue_trigger(
                        event, source, fragment, TriggerEffect.RAPHAEL_ALLIANCE_EXILE
                    )
                if TriggerEffect.ALLIANCE_TEMPORARY_KEYWORD_CHOICE in enabled:
                    semantics = self.interpreter.temporary_keyword_choice_semantic_coverage(
                        source.card, fragment
                    )
                    if semantics is not None and semantics.coverage.fully_supported:
                        self._enqueue_trigger(
                            event,
                            source,
                            fragment,
                            TriggerEffect.ALLIANCE_TEMPORARY_KEYWORD_CHOICE,
                        )
                if TriggerEffect.DEAL_DAMAGE in enabled:
                    semantics = self.interpreter.damage_semantic_coverage(source.card, fragment)
                    if (
                        semantics is not None
                        and semantics.coverage.payload_executable
                        and semantics.coverage.parent_executable
                        and fragment.startswith("Alliance — ")
                    ):
                        self._enqueue_trigger(event, source, fragment, TriggerEffect.DEAL_DAMAGE)
            if TriggerEffect.ALLIANCE_MODAL in enabled and any(
                self.interpreter.ALLIANCE_MODAL_HEADER.fullmatch(fragment) for fragment in fragments
            ):
                header = next(
                    fragment
                    for fragment in fragments
                    if self.interpreter.ALLIANCE_MODAL_HEADER.fullmatch(fragment)
                )
                self._enqueue_trigger(event, source, header, TriggerEffect.ALLIANCE_MODAL)

    def _process_creatures_entered_triggers(
        self,
        entering: tuple[Permanent, ...],
        effects: set[TriggerEffect] | None = None,
        *,
        source_id: str | None = None,
        defer_triggers: bool = False,
        after_event: Callable[[Permanent, RulesEvent], None] | None = None,
    ) -> None:
        enabled = effects or {
            TriggerEffect.SNEAK_ETB_CONDITION,
            TriggerEffect.ALLIANCE_PT,
            TriggerEffect.ALLIANCE_COUNTER,
            TriggerEffect.RAPHAEL_ALLIANCE_EXILE,
            TriggerEffect.ALLIANCE_MODAL,
            TriggerEffect.ALLIANCE_TEMPORARY_KEYWORD_CHOICE,
            TriggerEffect.CREATE_TOKEN,
            TriggerEffect.DEAL_DAMAGE,
            TriggerEffect.SCRY,
            TriggerEffect.ETB_DRAIN_GAIN_SCRY,
            TriggerEffect.ETB_SELF_LIFE_GAIN,
            TriggerEffect.ETB_ARTIFACT_DRAW,
            TriggerEffect.ETB_TAP_STUN,
            TriggerEffect.ROCK_SOLDIERS_ETB_DESTROY,
            TriggerEffect.SHREDDER_DEATHTOUCH,
            TriggerEffect.ETB_KRANG_REFILL,
            TriggerEffect.ETB_MILL_THREE,
            TriggerEffect.ETB_JURY_RIG,
            TriggerEffect.ETB_VIGILANTE,
            TriggerEffect.ETB_FOOD_SEARCH,
            TriggerEffect.ETB_DRAW_DISCARD,
            TriggerEffect.ETB_MILL_DRAW_DISCARD,
            TriggerEffect.ARTIFACT_ENTRY_SELF_COUNTER,
        }
        for permanent in entering:
            event = self._new_rules_event(
                RulesEventKind.CREATURE_ENTERED
                if permanent.card.is_creature
                else RulesEventKind.PERMANENT_ENTERED,
                permanent.controller,
                (permanent.object_id,),
                source_id=source_id,
            )
            if TriggerEffect.ETB_MILL_DRAW_DISCARD in enabled:
                for fragment in self.interpreter.fragments(permanent.rules_card):
                    if (
                        self.interpreter.etb_mill_draw_discard_semantic_coverage(
                            permanent.card, fragment
                        )
                        is not None
                    ):
                        self._enqueue_trigger(
                            event, permanent, fragment, TriggerEffect.ETB_MILL_DRAW_DISCARD
                        )
            if TriggerEffect.ETB_KRANG_REFILL in enabled:
                for fragment in self.interpreter.fragments(permanent.rules_card):
                    if self.interpreter.krang_refill_semantic_coverage(permanent.card, fragment):
                        self._enqueue_trigger(
                            event, permanent, fragment, TriggerEffect.ETB_KRANG_REFILL
                        )
            if TriggerEffect.ETB_MILL_THREE in enabled:
                for fragment in self.interpreter.fragments(permanent.rules_card):
                    if (
                        self.interpreter.mill_three_semantic_coverage(permanent.card, fragment)
                        is not None
                    ):
                        self._enqueue_trigger(
                            event, permanent, fragment, TriggerEffect.ETB_MILL_THREE
                        )
            if TriggerEffect.ETB_JURY_RIG in enabled:
                for fragment in self.interpreter.fragments(permanent.rules_card):
                    if (
                        self.interpreter.jury_rig_semantic_coverage(permanent.card, fragment)
                        is not None
                    ):
                        self._enqueue_trigger(
                            event, permanent, fragment, TriggerEffect.ETB_JURY_RIG
                        )
            if TriggerEffect.ETB_VIGILANTE in enabled:
                for fragment in self.interpreter.fragments(permanent.rules_card):
                    if (
                        self.interpreter.vigilante_semantic_coverage(permanent.card, fragment)
                        is not None
                    ):
                        self._enqueue_trigger(
                            event, permanent, fragment, TriggerEffect.ETB_VIGILANTE
                        )
            if TriggerEffect.ETB_FOOD_SEARCH in enabled:
                for fragment in self.interpreter.fragments(permanent.rules_card):
                    if (
                        self.interpreter.etb_food_search_semantic_coverage(permanent.card, fragment)
                        is not None
                    ):
                        self._enqueue_trigger(
                            event, permanent, fragment, TriggerEffect.ETB_FOOD_SEARCH
                        )
            if TriggerEffect.ETB_DRAW_DISCARD in enabled:
                for fragment in self.interpreter.fragments(permanent.rules_card):
                    if (
                        self.interpreter.etb_draw_discard_semantic_coverage(
                            permanent.card, fragment
                        )
                        is not None
                    ):
                        self._enqueue_trigger(
                            event, permanent, fragment, TriggerEffect.ETB_DRAW_DISCARD
                        )
            if TriggerEffect.SHREDDER_DEATHTOUCH in enabled:
                for fragment in self.interpreter.fragments(permanent.rules_card):
                    coverage = self.interpreter.shredder_deathtouch_semantic_coverage(
                        permanent.card, fragment
                    )
                    if coverage is not None and coverage.fully_supported:
                        self._enqueue_trigger(
                            event, permanent, fragment, TriggerEffect.SHREDDER_DEATHTOUCH
                        )
            if after_event is not None:
                after_event(permanent, event)
            self._detect_creature_entered_triggers(permanent, event, enabled)
        self._put_pending_triggers_on_stack()
        if not defer_triggers:
            self._drain_triggered_abilities()

    def _process_creature_entered_triggers(
        self,
        entering: Permanent,
        effects: set[TriggerEffect] | None = None,
        *,
        source_id: str | None = None,
        defer_triggers: bool = False,
        after_event: Callable[[Permanent, RulesEvent], None] | None = None,
    ) -> None:
        self._process_creatures_entered_triggers(
            (entering,),
            effects,
            source_id=source_id,
            defer_triggers=defer_triggers,
            after_event=after_event,
        )

    def place_counters(
        self,
        target: Permanent,
        counter_type: str,
        quantity: int,
        *,
        source_card: str,
        oracle_fragment: str,
        source_id: str | None = None,
        stack_object_id: str | None = None,
    ) -> None:
        if not counter_type or not isinstance(quantity, int) or isinstance(quantity, bool):
            raise ValueError("counter placement requires a named counter and integer quantity")
        if quantity <= 0:
            raise ValueError("counter placement quantity must be positive")
        if not self.is_authoritative(target, "battlefield"):
            raise ValueError("counter target must be a battlefield permanent")
        for occurrence in tuple(self.semantic_occurrences):
            source = self._objects.get(occurrence.object_id)
            if (
                isinstance(source, Permanent)
                and self.is_authoritative(source, "battlefield")
                and source.controller == target.controller
                and re.search(
                    r"counters would be put|counters are put on it instead",
                    occurrence.oracle_fragment,
                )
            ):
                self._new_opportunity_context(
                    "replacement_evaluation",
                    controller=source.controller,
                    source_id=source.object_id,
                    subject_ids=(target.object_id,),
                    facts=(
                        ("counter_type", counter_type),
                        ("quantity", str(quantity)),
                    ),
                )
        if counter_type == "+1/+1":
            for occurrence in tuple(self.semantic_occurrences):
                source = self._objects.get(occurrence.object_id)
                if (
                    isinstance(source, Permanent)
                    and self.is_authoritative(source, "battlefield")
                    and source.controller == target.controller
                    and target.is_creature
                    and occurrence.oracle_fragment.startswith(
                        "If one or more +1/+1 counters would be put on a creature you control,"
                    )
                ):
                    before_quantity = quantity
                    quantity += 1
                    self.log(
                        "counter_replacement_applied",
                        source_id=source.object_id,
                        target_id=target.object_id,
                        counter_type=counter_type,
                        quantity_before=before_quantity,
                        quantity_after=quantity,
                        oracle_fragment=occurrence.oracle_fragment,
                    )
        target.counters[counter_type] = target.counters.get(counter_type, 0) + quantity
        record_placement = self._record_stun_event if counter_type == "stun" else self.log
        record_placement(
            "counters_placed",
            target=target.card.name,
            counter_type=counter_type,
            quantity=quantity,
            total=target.counters[counter_type],
            source=source_card,
            oracle_fragment=oracle_fragment,
            **(
                {
                    "target_id": target.object_id,
                    "source_id": source_id,
                    "stack_object_id": stack_object_id,
                }
                if counter_type == "stun"
                else {}
            ),
        )
        if not self._priority_resolution_in_progress:
            self.check_state_based_actions()

    def resolve_creature_entered_counter_effects(self, entering: Permanent) -> None:
        self._process_creature_entered_triggers(
            entering, {TriggerEffect.ALLIANCE_COUNTER, TriggerEffect.ALLIANCE_MODAL}
        )

    def gain_life(
        self,
        player_index: int,
        amount: int,
        *,
        source_card: str,
        oracle_fragment: str,
        defer_trigger_delivery: bool = False,
    ) -> RulesEvent:
        if not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0:
            raise ValueError("life gain amount must be a positive integer")
        player = self.players[player_index]
        player.life += amount
        self.log(
            "life_gained",
            player=player.name,
            amount=amount,
            source=source_card,
            oracle_fragment=oracle_fragment,
        )
        event = self._new_rules_event(RulesEventKind.LIFE_GAINED, player_index, ())
        for permanent in list(player.battlefield):
            for fragment in self.interpreter.fragments(permanent.rules_card):
                if self.interpreter.GAIN_LIFE_SELF_PLUS_COUNTER.fullmatch(fragment):
                    self._enqueue_trigger(
                        event, permanent, fragment, TriggerEffect.LIFE_GAIN_COUNTER
                    )
        if not defer_trigger_delivery:
            self._put_pending_triggers_on_stack()
            self._drain_triggered_abilities()
        return event

    def apply_pt_modifier(
        self,
        target: Permanent,
        power: int,
        toughness: int,
        *,
        duration: Literal["persistent", "until_end_of_turn"],
        source_card: str,
        oracle_fragment: str,
        derived_static: bool = False,
        source_object_id: str | None = None,
        log_event: bool = True,
    ) -> None:
        if not self.is_authoritative(target, "battlefield"):
            raise ValueError("P/T modifier target must be a battlefield permanent")
        target.pt_modifiers.append(
            PowerToughnessModifier(
                power=power,
                toughness=toughness,
                duration=duration,
                source_card=source_card,
                oracle_fragment=oracle_fragment,
                created_turn=self.turn,
                created_order=self._next_effect_number,
                derived_static=derived_static,
                source_object_id=source_object_id,
            )
        )
        self._next_effect_number += 1
        if log_event:
            self.log(
                "pt_modifier_applied",
                target=target.card.name,
                source=source_card,
                power=power,
                toughness=toughness,
                duration=duration,
                oracle_fragment=oracle_fragment,
            )

    def add_characteristic_effect(self, target: Permanent, effect: CharacteristicEffect) -> None:
        """Register a typed continuous effect for ordered characteristic evaluation."""
        if not self.is_authoritative(target, "battlefield"):
            raise ValueError("characteristic effect target must be on the battlefield")
        if any(
            existing.effect_id == effect.effect_id for existing in target.characteristic_effects
        ):
            raise ValueError("characteristic effect ID must be unique on its target")
        if effect.layer is not CharacteristicLayer.POWER_TOUGHNESS or effect.sublayer is None:
            raise ValueError("only typed power/toughness layer effects are represented")
        valid_operation = {
            PowerToughnessSubLayer.CHARACTERISTIC_DEFINING: CharacteristicOperation.SET,
            PowerToughnessSubLayer.SET_BASE: CharacteristicOperation.SET,
            PowerToughnessSubLayer.MODIFY: CharacteristicOperation.ADD,
            PowerToughnessSubLayer.SWITCH: CharacteristicOperation.SWITCH,
        }[effect.sublayer]
        if effect.operation is not valid_operation:
            raise ValueError("characteristic operation does not match its sublayer")
        existing_ids = {existing.effect_id for existing in target.characteristic_effects}
        if any(dependency not in existing_ids for dependency in effect.depends_on):
            raise ValueError("characteristic effect dependency must already exist")
        target.characteristic_effects.append(effect)
        # Evaluate immediately so cycles and malformed dependencies never enter authoritative state.
        try:
            target.evaluate_power_toughness()
        except Exception:
            target.characteristic_effects.remove(effect)
            raise
        self.log(
            "characteristic_effect_added",
            target=target.card.name,
            effect_id=effect.effect_id,
            layer=effect.layer.value,
            sublayer=effect.sublayer.value,
            operation=effect.operation.value,
            source=effect.source_card,
        )

    def refresh_static_pt_modifiers(self) -> None:
        if getattr(self, "_continuous_refresh_deferred", False):
            return
        self.refresh_aura_effects()
        previous: dict[str, tuple[int, int]] = {}
        previous_team = self._static_team_contributions
        for player in self.players:
            for permanent in player.battlefield:
                previous[permanent.object_id] = (
                    sum(
                        x.power
                        for x in permanent.pt_modifiers
                        if x.derived_static and x.source_object_id is None
                    ),
                    sum(
                        x.toughness
                        for x in permanent.pt_modifiers
                        if x.derived_static and x.source_object_id is None
                    ),
                )
                permanent.pt_modifiers = [
                    modifier for modifier in permanent.pt_modifiers if not modifier.derived_static
                ]
        for player in self.players:
            creatures = [
                permanent for permanent in player.battlefield if permanent.card.is_creature
            ]
            for source in creatures:
                for fragment in self.interpreter.fragments(source.rules_card):
                    match = self.interpreter.STATIC_OTHER_CREATURES.fullmatch(fragment)
                    if match:
                        count = len(creatures) - 1
                        self.apply_pt_modifier(
                            source,
                            int(match.group(1)) * count,
                            int(match.group(2)) * count,
                            duration="persistent",
                            source_card=source.card.name,
                            oracle_fragment=fragment,
                            derived_static=True,
                            log_event=False,
                        )
                        current = (
                            int(match.group(1)) * count,
                            int(match.group(2)) * count,
                        )
                        if previous.get(source.object_id, (0, 0)) != current:
                            self.log(
                                "pt_static_modifier_refreshed",
                                target=source.card.name,
                                source=source.card.name,
                                power=current[0],
                                toughness=current[1],
                                oracle_fragment=fragment,
                            )
        current_team: dict[tuple[str, str, str], tuple[int, int, str, str]] = {}
        for player in self.players:
            for source in player.battlefield:
                for fragment in self.interpreter.fragments(source.rules_card):
                    semantics = self.interpreter.static_team_modifier_semantic_coverage(
                        source.card, fragment
                    )
                    if semantics is None or not semantics.coverage.fully_supported:
                        continue
                    program = semantics.program
                    for target in player.battlefield:
                        if target is source or not target.is_creature:
                            continue
                        if program.quality == "artifact" and "Artifact" not in target.type_line:
                            continue
                        self.apply_pt_modifier(
                            target,
                            program.power,
                            program.toughness,
                            duration="persistent",
                            source_card=source.card.name,
                            oracle_fragment=fragment,
                            derived_static=True,
                            source_object_id=source.object_id,
                            log_event=False,
                        )
                        current_team[(source.object_id, target.object_id, fragment)] = (
                            program.power,
                            program.toughness,
                            source.card.name,
                            target.card.name,
                        )
        qualifying_counts: dict[str, int] = {}
        for source_id, _target_id, _fragment in current_team:
            qualifying_counts[source_id] = qualifying_counts.get(source_id, 0) + 1
        self._static_team_contributions = current_team
        for key in dict.fromkeys((*previous_team, *current_team)):
            before = previous_team.get(key)
            after = current_team.get(key)
            if before == after:
                continue
            source_id, target_id, fragment = key
            before_power, before_toughness = (0, 0) if before is None else before[:2]
            after_power, after_toughness = (0, 0) if after is None else after[:2]
            source_card, target_card = (after or before)[2:]
            self.log(
                "pt_static_team_modifier_changed",
                action="applied" if before is None else "removed" if after is None else "updated",
                source=source_card,
                source_object_id=source_id,
                target=target_card,
                target_object_id=target_id,
                power_delta=after_power - before_power,
                toughness_delta=after_toughness - before_toughness,
                power=after_power,
                toughness=after_toughness,
                qualifying_targets=qualifying_counts.get(source_id, 0),
                oracle_fragment=fragment,
            )

    def resolve_creature_entered_pt_effects(self, entering: Permanent) -> None:
        self._process_creature_entered_triggers(
            entering, {TriggerEffect.SNEAK_ETB_CONDITION, TriggerEffect.ALLIANCE_PT}
        )

    def resolve_attack_pt_effects(self, attackers: list[Permanent]) -> None:
        if any(
            not isinstance(attacker, Permanent)
            or not self.is_authoritative(attacker, "battlefield")
            or attacker.controller != self.active_player
            for attacker in attackers
        ):
            raise ValueError(
                "attack trigger delivery requires authoritative active-player attackers"
            )
        event = self._new_rules_event(
            RulesEventKind.ATTACKERS_DECLARED,
            self.active_player,
            tuple(attacker.object_id for attacker in attackers),
        )
        for source in attackers:
            for fragment in self.interpreter.fragments(source.rules_card):
                coverage = self.interpreter.shredder_deathtouch_semantic_coverage(
                    source.card, fragment
                )
                if coverage is not None and coverage.fully_supported:
                    self._enqueue_trigger(
                        event, source, fragment, TriggerEffect.SHREDDER_DEATHTOUCH
                    )
                if self.interpreter.ATTACK_OTHER_ATTACKERS_UNTIL_EOT.fullmatch(fragment):
                    self._enqueue_trigger(event, source, fragment, TriggerEffect.ATTACK_PT)
                if fragment.startswith("Whenever Raphael attacks") or (
                    fragment.startswith("Whenever ")
                    and "until end of turn, you may play a card exiled with Raphael." in fragment
                ):
                    self._enqueue_trigger(
                        event, source, fragment, TriggerEffect.RAPHAEL_ATTACK_PLAY
                    )
                token_coverage = self.interpreter.token_semantic_coverage(source.card, fragment)
                if (
                    token_coverage is not None
                    and token_coverage.payload_executable
                    and token_coverage.parent_executable
                    and re.match(
                        r"^Whenever .+ (?:attacks|enters or attacks),",
                        fragment,
                    )
                ):
                    self._enqueue_trigger(event, source, fragment, TriggerEffect.CREATE_TOKEN)
                discard_draw = self.interpreter.discard_draw_semantic_coverage(
                    source.card, fragment
                )
                if discard_draw is not None and discard_draw.coverage.fully_supported:
                    self._enqueue_trigger(event, source, fragment, TriggerEffect.DISCARD_DRAW)
        self._put_pending_triggers_on_stack()
        self._drain_triggered_abilities()

    def draw(self, player: PlayerState, count: int = 1, *, setup: bool = False) -> bool:
        for _ in range(count):
            if not player.library:
                player.failed_draw_pending = True
                self.log(
                    "draw_failed",
                    player=player.name,
                    reason="empty_library",
                    state_based_action_pending=True,
                )
                return False
            self.move_object(player.library[-1], "hand", reason="draw")
            self.log(
                "card_drawn",
                player=player.name,
                card=player.hand[-1].card.name,
                setup=setup,
            )
        return True

    def transition_to(self, step: TurnStep) -> None:
        """Perform the one legal deterministic CR 500-series step transition."""
        if self.terminal:
            raise ValueError("cannot advance a terminal game")
        if self.stack:
            raise ValueError("cannot advance the turn with an unresolved stack")
        if self.priority_state is not None:
            raise ValueError("cannot advance the turn with an open priority window")
        expected = NEXT_STEP[self._step]
        if step is not expected:
            raise ValueError(
                f"illegal turn transition: {self._step.value} -> {step.value}; "
                f"expected {expected.value}"
            )
        if self._step is TurnStep.COMBAT_DAMAGE and not self._combat_damage_resolved:
            raise ValueError("combat damage step must be resolved before it can end")
        for player_index in range(len(self.players)):
            pool = self.floating_mana.total_snapshot(player_index)
            boundary_id = f"turn-{self.turn}:step-end:{self.step.value}"
            expired = self.floating_mana.expire(player_index, boundary_id)
            if pool:
                self.log(
                    "mana_pool_emptied",
                    player_index=player_index,
                    previous_step=self._step.value,
                    mana=pool,
                    boundary_id=boundary_id,
                    expired_production_events=[item.production_event_id for item in expired],
                )
        if self._step is TurnStep.DECLARE_ATTACKERS and not self._attackers_declared:
            self._attackers_declared = True
            self._combat_attackers = ()
            self.log("attackers_declared", attackers=[])
        if self._step is TurnStep.DECLARE_BLOCKERS and not self._blockers_declared:
            self._blockers_declared = True
            self._combat_blocks = ()
            self.log("blockers_declared", blocks=[])
        previous = self._step
        if previous is TurnStep.CLEANUP:
            self._turn += 1
            self._active_player = (self._turn - 1) % len(self.players)
            self._artifact_entries_this_turn.clear()
        elif previous is TurnStep.SETUP:
            self._turn = 1
            self._active_player = 0
        self._step = step
        if previous is TurnStep.DECLARE_ATTACKERS:
            self._defer_attacker_step_transition = False
        self.log("step_started", step=step.value, previous_step=previous.value)
        self._on_enter_step(step)

    def advance_step(self) -> None:
        self.transition_to(NEXT_STEP[self._step])

    def advance_to(self, step: TurnStep) -> None:
        """Advance through, never around, each intermediate rules step."""
        visited = 0
        while self._step is not step:
            self.advance_step()
            visited += 1
            if visited > len(TurnStep):
                raise ValueError(f"cannot reach {step.value} from current turn state")

    def _begin_end_step(self) -> None:
        eligible: list[tuple[Permanent, str]] = []
        for source in tuple(self.players[self.active_player].battlefield):
            if not self.is_authoritative(source, "battlefield"):
                continue
            for fragment in self.interpreter.fragments(source.rules_card):
                coverage = self.interpreter.april_end_step_draw_semantic_coverage(
                    source.card, fragment
                )
                if coverage is None or not coverage.fully_supported:
                    continue
                self._register_semantic_occurrence(source, source.controller, fragment, ())
                eligible.append((source, fragment))
        event = self._new_rules_event(
            RulesEventKind.BEGINNING_OF_END_STEP,
            self.active_player,
            tuple(source.object_id for source, _fragment in eligible),
        )
        for source, fragment in eligible:
            self._enqueue_trigger(event, source, fragment, TriggerEffect.APRIL_END_STEP_DRAW)
        self._put_pending_triggers_on_stack()

    @staticmethod
    def _card_types_from_type_line(type_line: str) -> frozenset[str]:
        card_types = {
            "Artifact",
            "Battle",
            "Conspiracy",
            "Creature",
            "Dungeon",
            "Enchantment",
            "Instant",
            "Kindred",
            "Land",
            "Phenomenon",
            "Plane",
            "Planeswalker",
            "Scheme",
            "Sorcery",
            "Tribal",
            "Vanguard",
        }
        type_words = type_line.split(" — ", 1)[0].split()
        return frozenset(card_type for card_type in type_words if card_type in card_types)

    def _april_cast_type_evidence(
        self, controller: int, turn: int
    ) -> tuple[tuple[str, ...], dict[str, tuple[str, ...]]]:
        event_ids_by_type: dict[str, list[str]] = {}
        for event in self._rules_events.values():
            if (
                event.kind is not RulesEventKind.SPELL_CAST
                or event.player_index != controller
                or event.turn != turn
            ):
                continue
            self._authenticate_original_rules_event(event)
            assert event.card_type_line is not None
            for card_type in self._card_types_from_type_line(event.card_type_line):
                event_ids_by_type.setdefault(card_type, []).append(event.event_id)
        normalized = {
            card_type: tuple(sorted(event_ids))
            for card_type, event_ids in sorted(event_ids_by_type.items())
        }
        return tuple(normalized), normalized

    def _on_enter_step(self, step: TurnStep) -> None:
        player = self.players[self.active_player]
        if step is TurnStep.UNTAP:
            player.lands_played = 0
            for permanent in player.battlefield:
                self.untap_permanent(permanent)
                if permanent.entered_battlefield_turn < self.turn:
                    permanent.summoning_sick = False
            self.log("turn_started", player=player.name)
        elif step is TurnStep.UPKEEP:
            self._vigilante_upkeep()
        elif step is TurnStep.DRAW:
            if self.turn == 1 and self.active_player == 0:
                self.log("draw_skipped", player=player.name, reason="starting_player_first_turn")
            else:
                self.draw(player)
                self.check_state_based_actions()
        elif step is TurnStep.BEGINNING_OF_COMBAT:
            self._reset_current_combat_state()
            self.log("combat_state_reset")
            event = self._new_rules_event(
                RulesEventKind.BEGINNING_OF_COMBAT, self.active_player, ()
            )
            for source in tuple(self.players[self.active_player].battlefield):
                if source.class_level is not None and source.class_level >= 3:
                    if not any(
                        self.is_authoritative(permanent, "battlefield")
                        and "Artifact" in permanent.type_line
                        for permanent in self.players[self.active_player].battlefield
                    ):
                        continue
                    for fragment in self.interpreter.fragments(source.rules_card):
                        if fragment == CardInterpreter.DOES_MACHINES_LEVEL_THREE:
                            self._enqueue_trigger(
                                event,
                                source,
                                fragment,
                                TriggerEffect.DOES_MACHINES_LEVEL_THREE,
                            )
            self._put_pending_triggers_on_stack()
        elif step is TurnStep.END_STEP:
            self._begin_end_step()
        elif step is TurnStep.COMBAT_DAMAGE:
            self._begin_combat_damage_steps()
        elif step is TurnStep.POSTCOMBAT_MAIN:
            # CR 511.3: the combat phase has ended, so no object remains in combat.
            self._reset_current_combat_state()
        elif step is TurnStep.CLEANUP:
            self._perform_cleanup()

    def _reset_current_combat_state(self) -> None:
        """End the semantic lifetime of mutable state for the current combat."""
        self._combat_attackers = ()
        self._combat_blocks = ()
        self._attackers_declared = False
        self._blockers_declared = False
        self._combat_damage_resolved = False
        self._combat_damage_step_kind = CombatDamageStepKind.NONE
        self._combat_damage_step_number = 0
        self._combat_damage_total_steps = 0
        self._first_damage_qualified_ids = ()
        self._first_double_strike_ids = ()
        self._regular_damage_initial_ids = ()

    def _perform_cleanup(self) -> None:
        expired = 0
        for current in self.players:
            for permanent in current.battlefield:
                before = len(permanent.pt_modifiers)
                permanent.pt_modifiers = [
                    modifier
                    for modifier in permanent.pt_modifiers
                    if modifier.duration != "until_end_of_turn"
                ]
                permanent.temporary_keyword_effects = [
                    effect
                    for effect in permanent.temporary_keyword_effects
                    if effect.duration != "until_end_of_turn"
                ]
                expired += before - len(permanent.pt_modifiers)
                permanent.damage = 0
        self._reset_current_combat_state()
        self.refresh_static_pt_modifiers()
        self.alliance_modes_chosen.clear()
        self.log("cleanup_completed", expired_pt_modifiers=expired)
        self.check_state_based_actions()
        self.log("turn_ended", player=self.players[self.active_player].name)

    def begin_turn(self) -> None:
        """Compatibility helper: follow legal transitions to precombat main."""
        if self.step not in {TurnStep.SETUP, TurnStep.CLEANUP}:
            raise ValueError("begin_turn is legal only before a turn starts")
        self.advance_to(TurnStep.PRECOMBAT_MAIN)

    def pilot_view(self, observer_index: int) -> GameViewV2:
        """Copy the V2 recipient projection at the existing decision point."""
        return pilot_view(self, observer_index)

    def priority_view(self, observer_index: int) -> PriorityViewV2:
        """Copy the bounded public Stack for its exact Priority decision owner."""
        return priority_view(self, observer_index)

    def public_view(self) -> GameView:
        """Legacy V1 diagnostic view; forbidden for Pilot dispatch (contains both hands)."""
        return GameView(
            turn=self.turn,
            active_player=self.active_player,
            phase=self.phase,
            step=self.step.value,
            life=tuple(player.life for player in self.players),  # type: ignore[arg-type]
            hands=tuple(
                tuple(
                    (card.object_id, card.name, card.mana_value, card.is_creature)
                    for card in player.hand
                )
                for player in self.players
            ),  # type: ignore[arg-type]
            battlefields=tuple(
                tuple(
                    PublicObjectView(
                        permanent.object_id,
                        permanent.card.name,
                        permanent.controller,
                        permanent.power if permanent.card.is_creature else None,
                        permanent.toughness if permanent.card.is_creature else None,
                        permanent.tapped,
                        permanent.damage,
                        permanent.is_token,
                    )
                    for permanent in player.battlefield
                )
                for player in self.players
            ),  # type: ignore[arg-type]
        )

    def legal_main_actions(self, player_index: int) -> tuple[ActionOption, ...]:
        """Generate every currently represented legal main-phase option."""
        if (
            self.terminal
            or self.priority_state is not None
            or player_index != self.active_player
            or self.step
            not in {
                TurnStep.PRECOMBAT_MAIN,
                TurnStep.POSTCOMBAT_MAIN,
            }
        ):
            return ()
        player = self.players[player_index]
        opponent = self.players[1 - player_index]
        self._witness_graveyard_cast_permissions(player_index)
        self._witness_unsupported_activation_contexts(player_index)
        options: list[ActionOption] = []
        if player.lands_played < 1:
            options.extend(
                ActionOption(ActionKind.PLAY_LAND, player_index, object_id=card.object_id)
                for card in player.hand
                if card.is_land
            )
        for card in player.hand:
            if not self.can_afford(player_index, card):
                continue
            kind = self.interpreter.cast_program(card.card).kind
            if kind is CastKind.CREATURE:
                options.append(
                    ActionOption(ActionKind.CAST, player_index, object_id=card.object_id)
                )
            elif kind is CastKind.PERMANENT:
                fragment = next(
                    (
                        fragment
                        for fragment in self.interpreter.fragments(card.card)
                        if self.interpreter.etb_mill_draw_discard_semantic_coverage(
                            card.card, fragment
                        )
                        is not None
                    ),
                    None,
                )
                if card.name in {"Skateboard", "Spicy Oatmeal Pizza"}:
                    self.log(
                        "utility_artifact_legal_opportunity",
                        player=self.players[player_index].name,
                        card=card.name,
                        object_id=card.object_id,
                        mana_value=card.mana_value,
                    )
                options.append(
                    ActionOption(
                        ActionKind.CAST,
                        player_index,
                        object_id=card.object_id,
                        oracle_fragment=fragment,
                    )
                )
            elif kind in {CastKind.DAMAGE_3_OPPOSING_CREATURE, CastKind.DEAL_DAMAGE}:
                options.extend(
                    ActionOption(
                        ActionKind.CAST,
                        player_index,
                        object_id=card.object_id,
                        target_id=target.object_id,
                    )
                    for target in opponent.battlefield
                    if target.card.is_creature
                )
            elif kind is CastKind.DRAW_CARDS:
                draw_fragment = next(
                    fragment
                    for fragment in self.interpreter.fragments(card.card)
                    if self.interpreter.draw_cards_semantic_coverage(card.card, fragment)
                    is not None
                )
                options.append(
                    ActionOption(
                        ActionKind.CAST,
                        player_index,
                        object_id=card.object_id,
                        oracle_fragment=draw_fragment,
                    )
                )
            elif kind is CastKind.DESTROY_ARTIFACT_ENCHANTMENT_OR_POWER_4_CREATURE:
                options.extend(
                    ActionOption(
                        ActionKind.CAST,
                        player_index,
                        object_id=card.object_id,
                        target_id=target.object_id,
                    )
                    for target_player in self.players
                    for target in target_player.battlefield
                    if self._is_destroy_artifact_enchantment_or_power_4_creature_target(target)
                )
        for source in player.battlefield:
            permission = self._graveyard_cast_permission(source)
            if permission is None:
                continue
            for card in player.graveyard:
                if (
                    card.card.is_creature
                    and self._graveyard_card_qualifies(card.card, permission[0])
                    and self.payment_plan(player_index, card, allow_graveyard=True) is not None
                ):
                    options.append(
                        ActionOption(
                            ActionKind.CAST,
                            player_index,
                            object_id=card.object_id,
                            oracle_fragment=permission[1],
                        )
                    )
        options.extend(self._aura_cast_options(player_index))
        options.extend(self.legal_hand_activated_ability_actions(player_index))
        options.extend(self.legal_activated_ability_actions(player_index))
        options.extend(self.legal_graveyard_activated_ability_actions(player_index))
        annotated = []
        for option in options:
            source = self._objects.get(option.object_id or "")
            if option.kind is ActionKind.ACTIVATE_ABILITY and isinstance(source, Permanent):
                semantics = self.interpreter.activated_ability_semantics(
                    source.card, option.oracle_fragment or ""
                )
                if (
                    semantics is not None
                    and semantics.coverage.fully_supported
                    and semantics.program.effect_kind
                    in {
                        ActivatedEffectKind.ADD_ANY_COLOR_MANA,
                        ActivatedEffectKind.ADD_FIXED_COLOR_MANA,
                    }
                ):
                    colors = (
                        (option.choice_ids[0],)
                        if option.choice_ids
                        else (semantics.program.mana_color or "",)
                    )
                    followups = tuple(
                        dict.fromkeys(
                            followup
                            for color in colors
                            if color
                            for followup in self._mana_followups_for(
                                player_index,
                                source,
                                color,
                                semantics.program.mana_allowed_contexts,
                            )
                        )
                    )
                    option = replace(
                        option,
                        mana_followups=followups,
                        restricted_mana_ability=(
                            semantics.program.mana_allowed_contexts is not None
                        ),
                    )
            annotated.append(option)
        options = annotated
        options.append(ActionOption(ActionKind.PASS, player_index))
        return tuple(options)

    def _witness_unsupported_activation_contexts(self, player_index: int) -> None:
        """Witness only fixed-cost unsupported activations provably available now."""
        for occurrence in tuple(self.semantic_occurrences):
            source = self._objects.get(occurrence.object_id)
            if (
                not isinstance(source, Permanent)
                or not self.is_authoritative(source, "battlefield")
                or source.controller != player_index
            ):
                continue
            fragment = occurrence.oracle_fragment
            match = re.match(
                r"^(?P<cost>(?:\{[0-9WUBRG]+\})+)(?P<rest>(?:, \{T\})?[^:]*):", fragment
            )
            if match is None:
                continue
            requirement = self.activation_mana_requirement(match.group("cost"))
            needs_tap = "{T}" in match.group("rest")
            if requirement is None or (needs_tap and source.tapped):
                continue
            available = tuple(
                permanent
                for permanent in self.players[player_index].battlefield
                if permanent.card.is_land and not permanent.tapped and permanent is not source
            )
            if len(available) < requirement.total:
                continue
            subjects = (source.object_id,) + tuple(
                permanent.object_id for permanent in available[: requirement.total]
            )
            self._new_opportunity_context(
                "activation_available",
                controller=player_index,
                source_id=source.object_id,
                subject_ids=subjects,
                facts=(
                    ("mana_required", str(requirement.total)),
                    ("source_tap_required", str(needs_tap).lower()),
                    ("source_tapped", str(source.tapped).lower()),
                    ("timing", self.step.value),
                ),
            )

    def _can_pay_with_hypothetical_mana(
        self,
        player_index: int,
        requirement: ManaRequirement,
        context: ManaSpendingContext,
        color: str,
        *,
        excluded_source: Permanent | None = None,
    ) -> bool:
        """Purely check whether one hypothetical mana would enable this payment."""
        pool = self.floating_mana.snapshot(player_index, context)
        pool[color] = pool.get(color, 0) + 1
        available = [
            permanent
            for permanent in self.players[player_index].battlefield
            if permanent.card.is_land and not permanent.tapped and permanent is not excluded_source
        ]
        return self._select_mana_sources(requirement, available, pool) is not None

    def _mana_followups_for(
        self,
        player_index: int,
        mana_source: Permanent,
        color: str,
        allowed_contexts: tuple[str, ...] | None,
        *,
        priority: bool = False,
    ) -> tuple[str, ...]:
        """Describe newly enabled supported actions without authorizing or mutating them."""
        if not allowed_contexts:
            return ()
        contexts = set(allowed_contexts)
        followups: list[str] = []
        if "artifact_spell" in contexts and not priority:
            for card in self.players[player_index].hand:
                if "Artifact" not in self._card_types_from_type_line(card.card.type_line):
                    continue
                if self.payment_plan(player_index, card) is not None:
                    continue
                program = self.interpreter.cast_program(card.card)
                if program.kind not in {
                    CastKind.CREATURE,
                    CastKind.PERMANENT,
                    CastKind.DRAW_CARDS,
                    CastKind.DAMAGE_3_OPPOSING_CREATURE,
                    CastKind.DEAL_DAMAGE,
                    CastKind.DESTROY_ARTIFACT_ENCHANTMENT_OR_POWER_4_CREATURE,
                }:
                    continue
                requirement = self.mana_requirement(card)
                if requirement is not None and self._can_pay_with_hypothetical_mana(
                    player_index,
                    requirement,
                    ManaSpendingContext.ARTIFACT_SPELL,
                    color,
                ):
                    followups.append(f"cast:{card.object_id}")
            graveyard_permissions = tuple(
                (permission, fragment)
                for source in self.players[player_index].battlefield
                if (permission := self._graveyard_cast_permission(source)) is not None
                for fragment in (permission[1],)
            )
            for card in self.players[player_index].graveyard:
                if (
                    not card.card.is_creature
                    or self.payment_plan(player_index, card, allow_graveyard=True) is not None
                ):
                    continue
                if not any(
                    self._graveyard_card_qualifies(card.card, permission[0])
                    for permission, _fragment in graveyard_permissions
                ):
                    continue
                program = self.interpreter.cast_program(card.card)
                requirement = self.mana_requirement(card)
                if (
                    program.kind is not CastKind.UNSUPPORTED
                    and requirement is not None
                    and self._can_pay_with_hypothetical_mana(
                        player_index,
                        requirement,
                        ManaSpendingContext.ARTIFACT_SPELL,
                        color,
                    )
                ):
                    followups.append(f"cast-graveyard:{card.object_id}")
        if "activated_ability" not in contexts:
            return tuple(followups)

        for card in self.players[player_index].hand:
            for fragment in self.interpreter.fragments(card.card):
                semantics = self.interpreter.activated_ability_semantics(card.card, fragment)
                if (
                    semantics is None
                    or not semantics.coverage.fully_supported
                    or semantics.program.effect_kind is not ActivatedEffectKind.SEARCH_LAND_TYPE
                    or not semantics.program.cost.discard_source
                    or self._hand_activation_mana_sources(player_index, card, fragment) is not None
                ):
                    continue
                requirement = self.activation_mana_requirement(semantics.program.cost.mana_cost)
                if requirement is not None and self._can_pay_with_hypothetical_mana(
                    player_index,
                    requirement,
                    ManaSpendingContext.ACTIVATED_ABILITY,
                    color,
                ):
                    followups.append(f"activate-hand:{card.object_id}:{fragment}")

        for card in self.players[player_index].graveyard:
            for fragment in self.interpreter.fragments(card.card):
                semantics = self.interpreter.activated_ability_semantics(card.card, fragment)
                if (
                    semantics is None
                    or not semantics.coverage.fully_supported
                    or semantics.program.effect_kind
                    is not ActivatedEffectKind.RETURN_SELF_FROM_GRAVEYARD_TAPPED
                    or self._graveyard_activation_mana_sources(player_index, card, fragment)
                    is not None
                ):
                    continue
                requirement = self.activation_mana_requirement(semantics.program.cost.mana_cost)
                if requirement is not None and self._can_pay_with_hypothetical_mana(
                    player_index,
                    requirement,
                    ManaSpendingContext.ACTIVATED_ABILITY,
                    color,
                ):
                    followups.append(f"activate-graveyard:{card.object_id}:{fragment}")

        if priority:
            legal_targets = set(self._legal_counter_target_ids(player_index))
            priority_effects = {
                ActivatedEffectKind.COUNTER_TARGET_SPELL,
                ActivatedEffectKind.GRANT_REACH_UNTIL_EOT,
            }
        else:
            legal_targets = set()
            priority_effects = None
        for source in self.players[player_index].battlefield:
            if source is mana_source:
                continue
            for fragment in self.interpreter.fragments(source.rules_card):
                semantics = self.interpreter.activated_ability_semantics(source.card, fragment)
                if semantics is None or not semantics.coverage.fully_supported:
                    continue
                program = semantics.program
                if program.effect_kind in {
                    ActivatedEffectKind.ADD_ANY_COLOR_MANA,
                    ActivatedEffectKind.ADD_FIXED_COLOR_MANA,
                }:
                    continue
                if priority_effects is not None and program.effect_kind not in priority_effects:
                    continue
                if not priority and (
                    self.stack
                    or self.step not in {TurnStep.PRECOMBAT_MAIN, TurnStep.POSTCOMBAT_MAIN}
                ):
                    continue
                cost = program.cost
                if cost.discard_source or cost.sacrifice_source or cost.remove_counter_target:
                    continue
                requirement = self.activation_mana_requirement(cost.mana_cost)
                if requirement is None:
                    continue
                if cost.tap_source and (
                    source.tapped
                    or (
                        source.card.is_creature
                        and source.summoning_sick
                        and not self._has_keyword(source, "Haste")
                        and not self.has_temporary_keyword(source, TemporaryKeyword.HASTE)
                    )
                ):
                    continue
                if program.effect_kind is ActivatedEffectKind.COUNTER_TARGET_SPELL:
                    if not legal_targets:
                        continue
                elif priority and program.effect_kind is ActivatedEffectKind.GRANT_REACH_UNTIL_EOT:
                    if not self._attackers_declared or self.step is not TurnStep.DECLARE_ATTACKERS:
                        continue
                elif program.effect_kind is ActivatedEffectKind.MUTAGEN_COUNTER:
                    if not any(
                        permanent.card.is_creature
                        and self.is_authoritative(permanent, "battlefield")
                        for player in self.players
                        for permanent in player.battlefield
                    ):
                        continue
                elif (
                    program.effect_kind
                    is ActivatedEffectKind.RETURN_ANOTHER_CREATURE_YOU_CONTROL_TO_OWNERS_HAND
                ):
                    if not any(
                        permanent is not source and permanent.card.is_creature
                        for permanent in self.players[player_index].battlefield
                    ):
                        continue
                elif program.effect_kind is ActivatedEffectKind.ATTACH_EQUIPMENT:
                    if not any(
                        permanent.card.is_creature and permanent.controller == player_index
                        for permanent in self.players[player_index].battlefield
                    ):
                        continue
                elif program.target_count or program.choices_required:
                    continue
                if self.activation_payment_plan(player_index, source, fragment) is not None:
                    continue
                if self._can_pay_with_hypothetical_mana(
                    player_index,
                    requirement,
                    ManaSpendingContext.ACTIVATED_ABILITY,
                    color,
                    excluded_source=source if cost.tap_source else None,
                ):
                    followups.append(f"activate:{source.object_id}:{fragment}")
        return tuple(followups)

    def _uses_restricted_mana(self, plan: ActivationPaymentPlan | None, player_index: int) -> bool:
        if plan is None or plan.mana_payment is None:
            return False
        restricted = {
            lot.production.event_id
            for lot in self.floating_mana.lots(player_index)
            if lot.production.allowed_contexts is not None
        }
        return any(
            allocation.production_event_id in restricted
            for allocation in plan.mana_payment.allocations
        )

    def _graveyard_cast_permission(self, source: Permanent) -> tuple[int, str] | None:
        if not self.is_authoritative(source, "battlefield"):
            return None
        for fragment in self.interpreter.fragments(source.rules_card):
            match = re.match(
                r"^During your turn, you may cast creature spells with power or toughness "
                r"(?P<limit>\d+) or less from your graveyard\.",
                fragment,
            )
            if match is not None:
                return int(match.group("limit")), fragment
        return None

    @staticmethod
    def _graveyard_card_qualifies(card: CardFact, limit: int) -> bool:
        return (
            card.is_creature
            and card.power is not None
            and card.toughness is not None
            and (card.power <= limit or card.toughness <= limit)
        )

    def _witness_graveyard_cast_permissions(self, player_index: int) -> None:
        """Witness only permissions whose represented P/T and timing predicates are true."""
        pattern = re.compile(
            r"^During your turn, you may cast creature spells with power or toughness "
            r"(?P<limit>\d+) or less from your graveyard\."
        )
        for occurrence in tuple(self.semantic_occurrences):
            source = self._objects.get(occurrence.object_id)
            match = pattern.match(occurrence.oracle_fragment)
            if (
                match is None
                or not isinstance(source, Permanent)
                or not self.is_authoritative(source, "battlefield")
                or source.controller != player_index
            ):
                continue
            limit = int(match.group("limit"))
            candidates = tuple(
                card.object_id
                for card in self.players[player_index].graveyard
                if card.card.is_creature
                and card.card.power is not None
                and card.card.toughness is not None
                and (card.card.power <= limit or card.card.toughness <= limit)
            )
            if candidates:
                self._record_opportunity(
                    occurrence,
                    cause_kind="legal_action_context",
                    cause_id=(
                        f"legal-main:{self.turn}:{self.step.value}:{player_index}:"
                        + ",".join(candidates)
                    ),
                    cause_subject_ids=candidates,
                )

    def _is_legal_counter_target(self, target: object, controller: int) -> bool:
        if not isinstance(target, StackObject) or not self.is_authoritative(target, "stack"):
            return False
        if target.target_id is None:
            return False
        protected = self._objects.get(target.target_id)
        return (
            isinstance(protected, Permanent)
            and self.is_authoritative(protected, "battlefield")
            and protected.controller == controller
            and protected.card.is_creature
            or (
                isinstance(protected, Permanent)
                and self.is_authoritative(protected, "battlefield")
                and protected.controller == controller
                and "Artifact" in protected.type_line
            )
        )

    def _is_legal_ooze_target(self, target: object, controller: int) -> bool:
        return (
            isinstance(target, StackObject)
            and self.is_authoritative(target, "stack")
            and target.controller != controller
        )

    def _legal_counter_target_ids(self, controller: int) -> tuple[str, ...]:
        return tuple(
            spell.object_id
            for spell in self.stack
            if isinstance(spell, StackObject)
            and spell.controller != controller
            and self._is_legal_counter_target(spell, controller)
        )

    def _hand_response_options(self, player_index: int) -> tuple[ActionOption, ...]:
        """Expose one bounded class of supported hand-instants for an opponent spell.

        This deliberately covers only the current supported counterspell path and only the
        original pending spell. It is not a general nested-priority or counter-war surface.
        """
        state = self.priority_state
        if (
            state is None
            or state.resolution_pending
            or state.player_index != player_index
            or len(self.stack) != 1
            or not isinstance(self.stack[-1], StackObject)
        ):
            return ()
        target = self.stack[-1]
        if target.controller == player_index:
            return ()
        options = []
        for card in self.players[player_index].hand:
            program = self.interpreter.cast_program(card.card)
            if (
                "Instant" not in card.card.type_line
                or program.kind is not CastKind.OOZE_SPILL
                or self.payment_plan(player_index, card) is None
                or not self._is_legal_ooze_target(target, player_index)
            ):
                continue
            options.append(
                ActionOption(
                    ActionKind.CAST,
                    player_index,
                    object_id=card.object_id,
                    target_id=target.object_id,
                    oracle_fragment=card.card.oracle_text,
                    priority_epoch=state.epoch,
                )
            )
        return tuple(options)

    def _announce_hand_response(
        self, player_index: int, card: CardObject, target: StackObject
    ) -> StackObject | None:
        """Announce one supported hand instant against the current opponent spell."""
        state = self.priority_state
        if (
            state is None
            or state.resolution_pending
            or state.player_index != player_index
            or len(self.stack) != 1
            or self.stack[-1] is not target
            or target.controller == player_index
            or not self.is_authoritative(card, "hand")
            or card.owner != player_index
            or "Instant" not in card.card.type_line
            or self.interpreter.cast_program(card.card).kind is not CastKind.OOZE_SPILL
            or not self._is_legal_ooze_target(target, player_index)
        ):
            return None
        plan = self.payment_plan(player_index, card)
        if plan is None:
            return None
        spell = self._commit_announcement_payment(
            card,
            plan,
            cast_kind=CastKind.OOZE_SPILL,
            target_id=target.object_id,
        )
        self.log(
            "spell_cast",
            player=self.players[player_index].name,
            card=spell.name,
            stack_object_id=spell.object_id,
            target_id=target.object_id,
            response=True,
        )
        self.log(
            "response_selected",
            player=self.players[player_index].name,
            player_index=player_index,
            response_card=spell.name,
            response_object_id=spell.object_id,
            target_spell_id=target.object_id,
            priority_epoch=state.epoch,
        )
        self.log(
            "response_target_selected",
            response_object_id=spell.object_id,
            target_spell_id=target.object_id,
            target_card=target.card.name,
        )
        self._begin_priority_window()
        return spell

    def _log_supported_hand_responses(self) -> None:
        state = self.priority_state
        if state is None:
            return
        for option in self._hand_response_options(state.player_index):
            key = (state.epoch, option.object_id or "", option.target_id or "")
            if key in self._response_exposure_keys:
                continue
            self._response_exposure_keys.add(key)
            self.log(
                "legal_response_exposed",
                player=self.players[state.player_index].name,
                player_index=state.player_index,
                response_object_id=option.object_id,
                target_spell_id=option.target_id,
                priority_epoch=state.epoch,
            )

    def _counter_activation_options(self, player_index: int) -> tuple[ActionOption, ...]:
        state = self.priority_state
        if (
            state is None
            or state.resolution_pending
            or state.player_index != player_index
            or not self.stack
        ):
            return ()
        target_ids = self._legal_counter_target_ids(player_index)
        if not target_ids:
            return ()
        options = []
        for source in self.players[player_index].battlefield:
            for fragment in self.interpreter.fragments(source.rules_card):
                semantics = self.interpreter.activated_ability_semantics(source.card, fragment)
                plan = self.activation_payment_plan(player_index, source, fragment)
                if (
                    semantics is None
                    or not semantics.coverage.fully_supported
                    or semantics.program.effect_kind is not ActivatedEffectKind.COUNTER_TARGET_SPELL
                    or plan is None
                ):
                    continue
                for target_id in target_ids:
                    options.append(
                        ActionOption(
                            ActionKind.ACTIVATE_ABILITY,
                            player_index,
                            object_id=source.object_id,
                            target_id=target_id,
                            oracle_fragment=fragment,
                            priority_epoch=state.epoch,
                            uses_restricted_mana=self._uses_restricted_mana(plan, player_index),
                        )
                    )
        return tuple(options)

    def _priority_reach_activation_options(self, player_index: int) -> tuple[ActionOption, ...]:
        """Offer supported reach grants to the player holding stack priority."""
        state = self.priority_state
        if state is None or state.resolution_pending or state.player_index != player_index:
            return ()
        options = []
        for source in self.players[player_index].battlefield:
            for fragment in self.interpreter.fragments(source.rules_card):
                semantics = self.interpreter.activated_ability_semantics(source.card, fragment)
                plan = self.activation_payment_plan(player_index, source, fragment)
                if (
                    semantics is None
                    or not semantics.coverage.fully_supported
                    or semantics.program.effect_kind
                    is not ActivatedEffectKind.GRANT_REACH_UNTIL_EOT
                    or plan is None
                ):
                    continue
                options.append(
                    ActionOption(
                        ActionKind.ACTIVATE_ABILITY,
                        player_index,
                        object_id=source.object_id,
                        oracle_fragment=fragment,
                        priority_epoch=state.epoch,
                        uses_restricted_mana=self._uses_restricted_mana(plan, player_index),
                    )
                )
        return tuple(options)

    def _priority_mana_ability_options(self, player_index: int) -> tuple[ActionOption, ...]:
        """Offer immediate mana abilities to the player who currently holds priority."""
        state = self.priority_state
        if state is None or state.resolution_pending or state.player_index != player_index:
            return ()
        options = []
        for source in self.players[player_index].battlefield:
            for fragment in self.interpreter.fragments(source.rules_card):
                semantics = self.interpreter.activated_ability_semantics(source.card, fragment)
                if (
                    semantics is None
                    or not semantics.coverage.fully_supported
                    or semantics.program.effect_kind
                    not in {
                        ActivatedEffectKind.ADD_ANY_COLOR_MANA,
                        ActivatedEffectKind.ADD_FIXED_COLOR_MANA,
                    }
                    or self.activation_payment_plan(player_index, source, fragment) is None
                ):
                    continue
                choices = (
                    tuple((color,) for color in ("W", "U", "B", "R", "G", "C"))
                    if semantics.program.effect_kind is ActivatedEffectKind.ADD_ANY_COLOR_MANA
                    else ((),)
                )
                contexts = semantics.program.mana_allowed_contexts
                options.extend(
                    ActionOption(
                        ActionKind.ACTIVATE_ABILITY,
                        player_index,
                        object_id=source.object_id,
                        oracle_fragment=fragment,
                        priority_epoch=state.epoch,
                        choice_ids=choice_ids,
                        mana_followups=self._mana_followups_for(
                            player_index,
                            source,
                            choice_ids[0] if choice_ids else semantics.program.mana_color or "",
                            contexts,
                            priority=True,
                        ),
                        restricted_mana_ability=(contexts is not None),
                    )
                    for choice_ids in choices
                )
        return tuple(options)

    def legal_priority_actions(self, player_index: int) -> tuple[ActionOption, ...]:
        """Expose only immutable engine-generated choices for the bounded priority window."""
        state = self.priority_state
        if (
            self.terminal
            or state is None
            or state.resolution_pending
            or player_index != state.player_index
        ):
            return ()
        return (
            ActionOption(
                ActionKind.PASS_PRIORITY,
                player_index,
                priority_epoch=state.epoch,
            ),
            *self._hand_response_options(player_index),
            *self._aura_cast_options(player_index, priority=True),
            *self.legal_hand_activated_ability_actions(player_index),
            *self.legal_graveyard_activated_ability_actions(player_index),
            *self._counter_activation_options(player_index),
            *self._priority_reach_activation_options(player_index),
            *self._priority_mana_ability_options(player_index),
        )

    def execute_priority_action(self, option: ActionOption) -> bool:
        """Revalidate and apply one pilot-selected bounded priority decision."""
        if option not in self.legal_priority_actions(option.player_index):
            raise ValueError("priority action is not currently legal")
        if option.kind is ActionKind.ACTIVATE_ABILITY:
            source = self._objects.get(option.object_id or "")
            if isinstance(source, CardObject) and option.oracle_fragment is not None:
                if self.is_authoritative(source, "graveyard"):
                    return (
                        self.announce_graveyard_activated_ability(
                            option.player_index, source, option.oracle_fragment
                        )
                        is not None
                    )
                return (
                    self.announce_hand_activated_ability(
                        option.player_index, source, option.oracle_fragment
                    )
                    is not None
                )
            if not isinstance(source, Permanent) or option.oracle_fragment is None:
                raise ValueError("counter activation option is malformed")
            target_ids = () if option.target_id is None else (option.target_id,)
            ability = self.announce_activated_ability(
                option.player_index,
                source,
                option.oracle_fragment,
                target_ids=target_ids,
                choice_ids=option.choice_ids,
            )
            if ability is None:
                raise ValueError("counter activation option became illegal")
            return True
        if option.kind is ActionKind.CAST:
            card = self._objects.get(option.object_id or "")
            target = self._objects.get(option.target_id or "")
            if isinstance(card, CardObject) and self.interpreter.aura_program(card.card):
                spell = self.announce_spell(option.player_index, card, target)
                if spell is None:
                    raise ValueError("Aura response became illegal")
                self._begin_priority_window(priority_player=option.player_index)
                return True
            if not isinstance(card, CardObject) or not isinstance(target, StackObject):
                raise ValueError("hand response option is malformed")
            spell = self._announce_hand_response(option.player_index, card, target)
            if spell is None:
                raise ValueError("hand response option became illegal")
            return True
        if option.kind is not ActionKind.PASS_PRIORITY:
            raise ValueError("unsupported priority action kind")
        state = self.priority_state
        assert state is not None
        passes = state.consecutive_passes + (option.player_index,)
        pending = len(passes) == 2
        next_player = option.player_index if pending else 1 - option.player_index
        self.priority_state = PriorityState(state.epoch, next_player, passes, pending)
        if self.stack and isinstance(self.stack[-1], ActivatedAbilityObject):
            stack_object_id = self.stack[-1].object_id
            for index, evidence in enumerate(self.food_activation_evidence):
                if evidence.stack_object_id == stack_object_id:
                    self.food_activation_evidence[index] = replace(
                        evidence,
                        priority_passes=passes,
                        resolution_permitted=pending,
                    )
                    break
        self.log(
            "priority_passed",
            player=self.players[option.player_index].name,
            player_index=option.player_index,
            priority_epoch=state.epoch,
            consecutive_passes=len(passes),
            resolution_pending=pending,
        )
        if not pending:
            self.log(
                "priority_granted",
                player=self.players[next_player].name,
                player_index=next_player,
                priority_epoch=state.epoch,
            )
        else:
            self.log(
                "stack_resolution_permitted" if self.stack else "priority_window_passed",
                stack_object_id=self.stack[-1].object_id if self.stack else None,
                priority_epoch=state.epoch,
            )
        return True

    def process_priority_resolution(self) -> bool:
        """Perform an engine-permitted resolution after the represented all-pass sequence."""
        if self.terminal:
            raise ValueError("terminal game cannot resolve the stack")
        state = self.priority_state
        if state is None or not state.resolution_pending:
            raise ValueError("stack resolution is not permitted")
        if not self.stack:
            self.priority_state = None
            return True
        self.priority_state = None
        self._priority_resolution_in_progress = True
        try:
            self.resolve_top_of_stack()
        finally:
            self._priority_resolution_in_progress = False
        self.check_state_based_actions()
        if not self.terminal:
            self._put_pending_triggers_on_stack()
        if not self.terminal and self.stack and self.priority_state is None:
            self._begin_priority_window()
        elif (
            not self.terminal
            and self.step is TurnStep.COMBAT_DAMAGE
            and self._combat_damage_resolved
        ):
            self._advance_after_combat_damage()
        elif (
            not self.terminal
            and self.step is TurnStep.DECLARE_ATTACKERS
            and self._attackers_declared
            and not self._defer_attacker_step_transition
        ):
            self.transition_to(TurnStep.DECLARE_BLOCKERS)
        return True

    def _advance_after_combat_damage(self) -> None:
        """Advance only after damage-created Stack and Priority work is complete."""
        if self.step is not TurnStep.COMBAT_DAMAGE or not self._combat_damage_resolved:
            raise ValueError("combat damage is not ready to advance")
        if self.stack or self.priority_state is not None:
            return
        if self.terminal:
            return
        if self._combat_damage_step_kind is CombatDamageStepKind.FIRST_STRIKE:
            self._start_combat_damage_step(CombatDamageStepKind.REGULAR, 2, 2)
        else:
            self._combat_damage_step_kind = CombatDamageStepKind.COMPLETE
            self.transition_to(TurnStep.END_OF_COMBAT)

    def _record_represented_priority_action(self, player_index: int) -> None:
        """Reset passes after an engine-validated response; no such response exists yet."""
        state = self.priority_state
        if (
            state is None
            or state.resolution_pending
            or state.player_index != player_index
            or not self.stack
        ):
            raise ValueError("represented priority action is not currently legal")
        self.priority_state = PriorityState(state.epoch, player_index)
        self.log(
            "priority_action_taken",
            player=self.players[player_index].name,
            player_index=player_index,
            priority_epoch=state.epoch,
        )

    def _begin_priority_window(
        self, *, allow_empty: bool = False, priority_player: int | None = None
    ) -> None:
        if self.terminal:
            raise ValueError("terminal game cannot open a priority window")
        if not self.stack and not allow_empty:
            raise ValueError("priority requires a nonempty stack")
        if allow_empty and self.step in {TurnStep.SETUP, TurnStep.UNTAP, TurnStep.CLEANUP}:
            raise ValueError("this step has no ordinary priority window")
        epoch = self._next_priority_epoch
        self._next_priority_epoch += 1
        holder = self.active_player if priority_player is None else priority_player
        self.priority_state = PriorityState(epoch, holder)
        top = self.stack[-1] if self.stack else None
        self.log(
            "response_window_opened",
            stack_object_id=top.object_id if top is not None else None,
            stack_card=top.name if isinstance(top, StackObject) else None,
            priority_epoch=epoch,
        )
        self._witness_unsupported_stack_responses()
        self._log_supported_hand_responses()
        self.log(
            "priority_granted",
            player=self.players[holder].name,
            player_index=holder,
            priority_epoch=epoch,
        )

    def _witness_unsupported_stack_responses(self) -> None:
        """Freeze a counterspell opportunity only when spell, card, and mana all exist."""
        if not self.stack or not isinstance(self.stack[-1], StackObject):
            return
        target = self.stack[-1]
        for player_index, player in enumerate(self.players):
            if player_index == target.controller:
                continue
            for card in tuple(player.hand):
                grouped: dict[str, list[str]] = {}
                for fragment, reason in self.interpreter.unsupported_fragments(card.card):
                    grouped.setdefault(fragment, []).append(reason)
                for fragment, reasons in grouped.items():
                    match = re.match(
                        r"^Counter target (?P<noncreature>noncreature )?spell\.", fragment
                    )
                    if (
                        match is None
                        or not self.can_afford(player_index, card)
                        or (match.group("noncreature") and target.card.is_creature)
                    ):
                        continue
                    self._register_semantic_occurrence(
                        card, player_index, fragment, tuple(sorted(set(reasons)))
                    )
                    self._new_opportunity_context(
                        "stack_response",
                        controller=player_index,
                        source_id=card.object_id,
                        subject_ids=(target.object_id,),
                        facts=(
                            ("response_cost", card.mana_cost),
                            ("target_is_creature", str(target.card.is_creature).lower()),
                        ),
                        stack_object_id=target.object_id,
                    )

    def execute_main_action(self, option: ActionOption) -> bool:
        """Revalidate and execute one engine-issued main-phase option."""
        if option not in self.legal_main_actions(option.player_index):
            raise ValueError("action is not currently legal")
        if option.kind is ActionKind.PASS:
            return True
        obj = self._objects.get(option.object_id or "")
        if option.kind is ActionKind.PLAY_LAND:
            if not isinstance(obj, CardObject):
                raise ValueError("land option does not identify a card object")
            return self.play_land(option.player_index, obj)
        if option.kind is ActionKind.CAST:
            if not isinstance(obj, CardObject):
                raise ValueError("cast option does not identify a card object")
            target = self._objects.get(option.target_id or "")
            if target is not None and not isinstance(target, Permanent):
                raise ValueError("target option does not identify a permanent")
            if obj.name in {"Skateboard", "Spicy Oatmeal Pizza"}:
                self.log(
                    "utility_artifact_action_selected",
                    player=self.players[option.player_index].name,
                    card=obj.name,
                    object_id=obj.object_id,
                )
            spell = self.announce_spell(
                option.player_index,
                obj,
                target,
                cast_from_graveyard=(
                    isinstance(obj, CardObject)
                    and option.oracle_fragment is not None
                    and self.is_authoritative(obj, "graveyard")
                ),
            )
            if spell is None:
                return False

            # A cast can create authenticated triggered abilities above the spell on the
            # Stack. Main-action execution must yield to the ordinary priority lifecycle
            # before resolving any of those objects. Keep the legacy Game.cast() wrapper
            # unchanged for callers that explicitly rely on its immediate-resolution
            # compatibility behavior.
            cast_event = next(
                (
                    event
                    for event in self._rules_events.values()
                    if event.kind is RulesEventKind.SPELL_CAST
                    and event.source_id == spell.object_id
                    and event.subject_ids == (spell.object_id,)
                ),
                None,
            )
            cast_trigger_pending = cast_event is not None and any(
                isinstance(stack_object, TriggeredAbilityObject)
                and stack_object.event is cast_event
                for stack_object in self.stack
            )
            if cast_trigger_pending:
                if self.priority_state is None:
                    self._begin_priority_window()
                return True

            self.resolve_top_of_stack()
            return True
        if option.kind is ActionKind.ACTIVATE_ABILITY:
            if isinstance(obj, CardObject) and option.oracle_fragment is not None:
                if self.is_authoritative(obj, "graveyard"):
                    return (
                        self.announce_graveyard_activated_ability(
                            option.player_index, obj, option.oracle_fragment
                        )
                        is not None
                    )
                return (
                    self.announce_hand_activated_ability(
                        option.player_index, obj, option.oracle_fragment
                    )
                    is not None
                )
            if not isinstance(obj, Permanent):
                raise ValueError("activation option does not identify a permanent")
            if option.oracle_fragment is None:
                raise ValueError("activation option lacks an Oracle fragment")
            target_ids = () if option.target_id is None else (option.target_id,)
            return self.activate_ability(
                option.player_index,
                obj,
                option.oracle_fragment,
                target_ids=target_ids,
                choice_ids=option.choice_ids,
            )
        raise ValueError("unsupported main action kind")

    def legal_attack_options(self, player_index: int) -> tuple[ActionOption, ...]:
        if (
            self.terminal
            or player_index != self.active_player
            or self.step is not TurnStep.DECLARE_ATTACKERS
        ):
            return ()
        attacker_ids = tuple(obj.object_id for obj in self.legal_attackers(player_index))
        options = [ActionOption(ActionKind.DECLARE_ATTACKERS, player_index)]
        if attacker_ids:
            options.append(
                ActionOption(
                    ActionKind.DECLARE_ATTACKERS,
                    player_index,
                    attacker_ids=attacker_ids,
                )
            )
        return tuple(options)

    def legal_block_options(
        self, attack: ActionOption, defender_index: int
    ) -> tuple[ActionOption, ...]:
        if self.terminal or self.step is not TurnStep.DECLARE_BLOCKERS:
            return ()
        if attack.attacker_ids != self._combat_attackers:
            return ()
        attackers = [self._objects[object_id] for object_id in attack.attacker_ids]
        if not all(isinstance(obj, Permanent) for obj in attackers):
            return ()
        available = [
            p for p in self.players[defender_index].battlefield if p.is_creature and not p.tapped
        ]
        options = [ActionOption(ActionKind.DECLARE_BLOCKERS, defender_index)]

        def visit(index, remaining, assignment):
            if index == len(attackers):
                if assignment:
                    options.append(
                        ActionOption(ActionKind.DECLARE_BLOCKERS, defender_index, blocks=assignment)
                    )
                return
            attacker = attackers[index]
            for count in range(len(remaining) + 1):
                for group in permutations(remaining, count):
                    blocks = tuple((attacker.object_id, blocker.object_id) for blocker in group)
                    if not self._valid_block_assignment([attacker], blocks, defender_index):
                        continue
                    used = {blocker.object_id for blocker in group}
                    visit(
                        index + 1,
                        tuple(blocker for blocker in remaining if blocker.object_id not in used),
                        assignment + blocks,
                    )

        # The old Cartesian product validated only at the leaves. Removing used
        # blockers and illegal per-attacker groups early preserves its exact
        # surviving option order, including the pilot's first-max tie break.
        visit(0, tuple(available), ())
        return tuple(options)

    def _sneak_semantics(self, card: CardObject):
        for fragment in self.interpreter.fragments(card.card):
            semantics = self.interpreter.sneak_semantic_coverage(card.card, fragment)
            if semantics is not None and semantics.coverage.fully_supported:
                return fragment, semantics
        return None

    def _unblocked_attackers(self, player_index: int) -> tuple[Permanent, ...]:
        blocked = {attacker_id for attacker_id, _blocker_id in self._combat_blocks}
        result: list[Permanent] = []
        for object_id in self._combat_attackers:
            attacker = self._objects.get(object_id)
            if (
                object_id not in blocked
                and isinstance(attacker, Permanent)
                and self.is_authoritative(attacker, "battlefield")
                and attacker.controller == player_index
            ):
                result.append(attacker)
        return tuple(result)

    def sneak_payment_plan(
        self, player_index: int, card: CardObject, attacker: Permanent
    ) -> SneakPaymentPlan | None:
        """Build one immutable fixed-cost Sneak plan without mutating game state."""
        if (
            player_index != self.active_player
            or self.step is not TurnStep.DECLARE_BLOCKERS
            or not self._blockers_declared
            or self.priority_state is not None
            or self.stack
            or not self.is_authoritative(card, "hand")
            or card.owner != player_index
            or attacker not in self._unblocked_attackers(player_index)
        ):
            return None
        interpreted = self._sneak_semantics(card)
        if interpreted is None:
            return None
        fragment, semantics = interpreted
        program: SneakProgram = semantics.program
        assert program.mana_cost is not None
        requirement = self.activation_mana_requirement(program.mana_cost)
        if requirement is None:
            return None
        available = [
            permanent
            for permanent in self.players[player_index].battlefield
            if permanent.card.is_land and not permanent.tapped and permanent is not attacker
        ]
        if any("/" in symbol for symbol in requirement.colored):
            selected = self._select_mana_sources(requirement, available)
            if selected is None:
                return None
            _floating_colors, chosen = selected
        else:
            chosen = []
            for color in requirement.colored:
                mana_source = next(
                    (permanent for permanent in available if self._mana_color(permanent) == color),
                    None,
                )
                if mana_source is None:
                    return None
                chosen.append(mana_source)
                available.remove(mana_source)
            if len(available) < requirement.generic:
                return None
            chosen.extend(available[: requirement.generic])
        return SneakPaymentPlan(
            player_index,
            card.object_id,
            attacker.object_id,
            requirement,
            tuple(source.object_id for source in chosen),
            1 - player_index,
            fragment,
        )

    def legal_sneak_actions(self, player_index: int) -> tuple[ActionOption, ...]:
        """Generate represented Sneak announcements after blockers are declared."""
        if (
            self.terminal
            or player_index != self.active_player
            or self.step is not TurnStep.DECLARE_BLOCKERS
            or not self._blockers_declared
            or self.priority_state is not None
            or self.stack
        ):
            return ()
        options: list[ActionOption] = []
        for card in self.players[player_index].hand:
            interpreted = self._sneak_semantics(card)
            if interpreted is None:
                continue
            fragment, _semantics = interpreted
            for attacker in self._unblocked_attackers(player_index):
                if self.sneak_payment_plan(player_index, card, attacker) is not None:
                    options.append(
                        ActionOption(
                            ActionKind.CAST,
                            player_index,
                            object_id=card.object_id,
                            cost_object_id=attacker.object_id,
                            oracle_fragment=fragment,
                        )
                    )
        options.append(ActionOption(ActionKind.PASS, player_index))
        return tuple(options)

    def execute_attack_action(
        self, attack: ActionOption, *, defer_step_transition: bool = False
    ) -> None:
        """Declare attackers; optionally defer the next step for Stage 002 priority."""
        if attack not in self.legal_attack_options(attack.player_index):
            raise ValueError("attack option is not currently legal")
        attackers = [self._objects[object_id] for object_id in attack.attacker_ids]
        if not all(isinstance(obj, Permanent) for obj in attackers):
            raise ValueError("combat option references a nonpermanent")
        for attacker in attackers:
            if not self._has_keyword(attacker, "Vigilance"):  # type: ignore[arg-type]
                attacker.tapped = True  # type: ignore[union-attr]
        self._combat_attackers = attack.attacker_ids
        self._attackers_declared = True
        self.log("attackers_declared", attackers=list(attack.attacker_ids))
        self.resolve_attack_pt_effects(attackers)  # type: ignore[arg-type]
        self._defer_attacker_step_transition = defer_step_transition
        if not defer_step_transition and self.priority_state is None:
            self.transition_to(TurnStep.DECLARE_BLOCKERS)

    def execute_block_action(
        self, blocks: ActionOption, *, defer_step_transition: bool = False
    ) -> None:
        """Declare blockers; optionally defer combat damage for Stage 002 priority."""
        attack = ActionOption(
            ActionKind.DECLARE_ATTACKERS,
            self.active_player,
            attacker_ids=self._combat_attackers,
        )
        defender = 1 - self.active_player
        if blocks not in self.legal_block_options(attack, defender):
            raise ValueError("block option is not currently legal")
        attackers = [self._objects[object_id] for object_id in self._combat_attackers]
        if not all(isinstance(obj, Permanent) for obj in attackers):
            raise ValueError("combat state references a nonpermanent attacker")
        if blocks.blocks and not self._valid_block_assignment(attackers, blocks.blocks, defender):
            raise ValueError("block option became stale or illegal")
        self._combat_blocks = blocks.blocks
        self._blockers_declared = True
        self.log("blockers_declared", blocks=[list(pair) for pair in blocks.blocks])
        if not defer_step_transition and not any(
            option.kind is ActionKind.CAST
            for option in self.legal_sneak_actions(self.active_player)
        ):
            self.transition_to(TurnStep.COMBAT_DAMAGE)

    def execute_sneak_action(
        self, option: ActionOption, *, defer_step_transition: bool = False
    ) -> bool:
        """Revalidate one Sneak choice; Stage 002 can defer post-blocker priority."""
        if option not in self.legal_sneak_actions(option.player_index):
            raise ValueError("Sneak action is not currently legal")
        if option.kind is ActionKind.PASS:
            if not defer_step_transition:
                self.transition_to(TurnStep.COMBAT_DAMAGE)
            return True
        card = self._objects.get(option.object_id or "")
        attacker = self._objects.get(option.cost_object_id or "")
        if not isinstance(card, CardObject) or not isinstance(attacker, Permanent):
            raise ValueError("Sneak option references an invalid runtime object")
        plan = self.sneak_payment_plan(option.player_index, card, attacker)
        if plan is None or plan.oracle_fragment != option.oracle_fragment:
            raise ValueError("Sneak option became stale or illegal")
        self._commit_sneak_announcement(card, attacker, plan)
        return True

    def evaluated_strike_keywords(self, permanent: Permanent) -> frozenset[StrikeKeyword]:
        """Evaluate the represented printed and static combat-step keyword characteristics."""
        if not self.is_authoritative(permanent, "battlefield"):
            return frozenset()
        keywords = {
            keyword
            for keyword in StrikeKeyword
            if keyword.value.replace("_", " ").casefold()
            in {value.casefold() for value in permanent.rules_card.keywords}
        }
        keywords.update(
            effect.keyword
            for effect in permanent.active_temporary_keyword_effects
            if isinstance(effect.keyword, StrikeKeyword)
        )
        for fragment in self.interpreter.fragments(permanent.rules_card):
            semantics = self.interpreter.strike_semantic_coverage(permanent.card, fragment)
            if semantics is None or not semantics.coverage.fully_supported:
                continue
            if semantics.program.applicability is StrikeApplicability.SELF or (
                semantics.program.applicability is StrikeApplicability.SELF_DURING_CONTROLLER_TURN
                and permanent.controller == self.active_player
            ):
                keywords.add(semantics.program.keyword)
        if permanent.object_id in self._combat_attackers:
            for source in self.players[permanent.controller].battlefield:
                for fragment in self.interpreter.fragments(source.rules_card):
                    semantics = self.interpreter.strike_semantic_coverage(source.card, fragment)
                    if (
                        semantics is not None
                        and semantics.coverage.fully_supported
                        and semantics.program.applicability
                        is StrikeApplicability.ATTACKING_CREATURES_YOU_CONTROL
                        and (
                            permanent.ability_loss_timestamp is None
                            or source.entered_timestamp > permanent.ability_loss_timestamp
                        )
                    ):
                        keywords.add(semantics.program.keyword)
        return frozenset(keywords)

    def _combat_permanent(self, object_id: str, role: str) -> Permanent:
        obj = self._objects.get(object_id)
        if not isinstance(obj, Permanent):
            raise ValueError(f"combat state references a fabricated or nonpermanent {role}")
        return obj

    def _start_combat_damage_step(
        self, kind: CombatDamageStepKind, sequence: int, total_steps: int
    ) -> None:
        self._combat_damage_step_kind = kind
        self._combat_damage_step_number = sequence
        self._combat_damage_total_steps = total_steps
        self._combat_damage_resolved = False
        self.log(
            "combat_damage_step_started",
            damage_step=kind.value,
            sequence=sequence,
            total_steps=total_steps,
        )

    def _begin_combat_damage_steps(self) -> None:
        """Determine the CR 510.4 one- or two-step combat-damage sequence."""
        combatant_ids = tuple(
            dict.fromkeys(
                self._combat_attackers
                + tuple(blocker_id for _attacker_id, blocker_id in self._combat_blocks)
            )
        )
        combatants = tuple(
            self._combat_permanent(object_id, "combatant") for object_id in combatant_ids
        )
        remaining = tuple(
            permanent for permanent in combatants if self.is_authoritative(permanent, "battlefield")
        )
        evaluated = {
            permanent.object_id: self.evaluated_strike_keywords(permanent)
            for permanent in remaining
        }
        self._first_damage_qualified_ids = tuple(
            permanent.object_id
            for permanent in remaining
            if evaluated[permanent.object_id]
            & {StrikeKeyword.FIRST_STRIKE, StrikeKeyword.DOUBLE_STRIKE}
        )
        self._first_double_strike_ids = tuple(
            permanent.object_id
            for permanent in remaining
            if StrikeKeyword.DOUBLE_STRIKE in evaluated[permanent.object_id]
        )
        self._regular_damage_initial_ids = tuple(
            permanent.object_id
            for permanent in remaining
            if not evaluated[permanent.object_id]
            & {StrikeKeyword.FIRST_STRIKE, StrikeKeyword.DOUBLE_STRIKE}
        )
        if self._first_damage_qualified_ids:
            self._start_combat_damage_step(CombatDamageStepKind.FIRST_STRIKE, 1, 2)
        else:
            self._start_combat_damage_step(CombatDamageStepKind.REGULAR, 1, 1)

    def _damage_step_eligible_ids(self) -> set[str]:
        if self._combat_damage_step_kind is CombatDamageStepKind.FIRST_STRIKE:
            return set(self._first_damage_qualified_ids)
        if self._combat_damage_step_kind is not CombatDamageStepKind.REGULAR:
            raise ValueError("combat damage step is not active")
        current_double = {
            object_id
            for object_id in self._combat_attackers
            + tuple(blocker_id for _attacker_id, blocker_id in self._combat_blocks)
            if isinstance((obj := self._objects.get(object_id)), Permanent)
            and self.is_authoritative(obj, "battlefield")
            and StrikeKeyword.DOUBLE_STRIKE in self.evaluated_strike_keywords(obj)
        }
        return set(self._regular_damage_initial_ids) | current_double

    def _combat_assignment(
        self,
        source: Permanent,
        *,
        target: Permanent | None = None,
        target_player: int | None = None,
        amount: int | None = None,
        trample: bool = False,
        lethal_required: int | None = None,
    ) -> CombatDamageAssignment:
        if self._combat_damage_step_kind is CombatDamageStepKind.FIRST_STRIKE:
            role = (
                "double_strike_first"
                if source.object_id in self._first_double_strike_ids
                else "first_strike"
            )
        else:
            role = (
                "double_strike_second"
                if StrikeKeyword.DOUBLE_STRIKE in self.evaluated_strike_keywords(source)
                else "regular"
            )
        return CombatDamageAssignment(
            source.object_id,
            None if target is None else target.object_id,
            target_player,
            max(0, source.power) if amount is None else amount,
            role,
            trample,
            lethal_required,
        )

    def evaluated_trample(self, permanent: Permanent) -> bool:
        """Evaluate only authoritative, fully supported Trample characteristics."""
        if not self.is_authoritative(permanent, "battlefield"):
            return False
        if isinstance(permanent.card, TokenDefinition) and "trample" in {
            keyword.casefold() for keyword in permanent.rules_card.keywords
        }:
            return True
        return any(
            semantics is not None
            and semantics.coverage.payload_executable
            and semantics.coverage.parent_executable
            for fragment in self.interpreter.fragments(permanent.rules_card)
            if (semantics := self.interpreter.trample_semantic_coverage(permanent.card, fragment))
            is not None
        )

    def evaluated_lifelink(self, source: CardObject | StackObject | Permanent) -> bool:
        """Evaluate only authoritative intrinsic Lifelink on the damage source."""
        if not (
            self.is_authoritative(source, "battlefield") or self.is_authoritative(source, "stack")
        ):
            return False
        if isinstance(source.card, TokenDefinition) and "lifelink" in {
            keyword.casefold() for keyword in source.rules_card.keywords
        }:
            return True
        return any(
            semantics.coverage.fully_supported
            for fragment in self.interpreter.fragments(source.rules_card)
            if (semantics := self.interpreter.lifelink_semantic_coverage(source.card, fragment))
            is not None
        )

    def _apply_lifelink_result(
        self,
        source: CardObject | StackObject | Permanent,
        amount: int,
        *,
        combat: bool,
        damage_step: CombatDamageStepKind | None,
        target_ids: tuple[str, ...],
        target_players: tuple[int, ...],
    ) -> LifelinkEvidence:
        """Apply CR 120.3f once for one authoritative source's damage event."""
        if not self.evaluated_lifelink(source):
            raise ValueError("Lifelink result requires an authoritative source with lifelink")
        if amount <= 0:
            raise ValueError("Lifelink result requires positive damage")
        controller = source.controller
        life_before = self.players[controller].life
        event = self.gain_life(
            controller,
            amount,
            source_card=source.card.name,
            oracle_fragment="Lifelink",
            defer_trigger_delivery=True,
        )
        evidence = LifelinkEvidence(
            event.event_id,
            source.object_id,
            controller,
            amount,
            combat,
            damage_step,
            target_ids,
            target_players,
            life_before,
            self.players[controller].life,
        )
        self.lifelink_evidence.append(evidence)
        self.log(
            "lifelink_result",
            event_id=event.event_id,
            source_id=source.object_id,
            source_card=source.card.name,
            controller=self.players[controller].name,
            amount=amount,
            combat=combat,
            damage_step=None if damage_step is None else damage_step.value,
            target_ids=list(target_ids),
            target_players=[self.players[index].name for index in target_players],
            life_before=evidence.life_before,
            life_after=evidence.life_after,
        )
        return evidence

    def resolve_combat_damage(self) -> CombatDamageStepEvidence:
        """Resolve exactly one authoritative CR 510.4 combat-damage step."""
        if (
            self.step is not TurnStep.COMBAT_DAMAGE
            or self._combat_damage_resolved
            or self._combat_damage_step_kind
            not in {CombatDamageStepKind.FIRST_STRIKE, CombatDamageStepKind.REGULAR}
        ):
            raise ValueError("combat damage step is not ready to resolve")
        if len(set(self._combat_attackers)) != len(self._combat_attackers):
            raise ValueError("combat state contains a duplicate attacker")
        if len({blocker_id for _attacker_id, blocker_id in self._combat_blocks}) != len(
            self._combat_blocks
        ):
            raise ValueError("combat state contains a duplicate blocker")

        defender_index = 1 - self.active_player
        attackers = {
            object_id: self._combat_permanent(object_id, "attacker")
            for object_id in self._combat_attackers
        }
        blocks: dict[str, tuple[Permanent, ...]] = {}
        for attacker_id, blocker_id in self._combat_blocks:
            blocker = self._combat_permanent(blocker_id, "blocker")
            blocks[attacker_id] = blocks.get(attacker_id, ()) + (blocker,)
        if any(attacker_id not in attackers for attacker_id in blocks):
            raise ValueError("combat state assigns a blocker to a nonattacker")
        eligible = self._damage_step_eligible_ids()
        assignments: list[CombatDamageAssignment] = []
        damaged_pairs: list[tuple[Permanent, Permanent]] = []
        trample_inputs: dict[
            str, tuple[str | None, int, int | None, int | None, int, int, int]
        ] = {}
        for attacker_id, attacker in attackers.items():
            attacker_present = self.is_authoritative(attacker, "battlefield")
            blockers = blocks.get(attacker_id, ())
            present = tuple(
                blocker for blocker in blockers if self.is_authoritative(blocker, "battlefield")
            )
            if not blockers:
                if attacker_present and attacker_id in eligible and attacker.power > 0:
                    assignments.append(
                        self._combat_assignment(attacker, target_player=defender_index)
                    )
                continue
            if attacker_present and attacker_id in eligible and attacker.power > 0:
                power = max(0, attacker.power)
                remaining = power
                first = present[0] if present else None
                first_any = blockers[0] if blockers else None
                for index, blocker in enumerate(present):
                    if remaining <= 0:
                        break
                    lethal = max(0, blocker.toughness - blocker.damage)
                    is_last = index == len(present) - 1
                    amount = (
                        min(remaining, lethal)
                        if self.evaluated_trample(attacker) or not is_last
                        else remaining
                    )
                    assignments.append(
                        self._combat_assignment(
                            attacker,
                            target=blocker,
                            amount=amount,
                            trample=self.evaluated_trample(attacker),
                            lethal_required=lethal if self.evaluated_trample(attacker) else None,
                        )
                    )
                    remaining -= amount
                    damaged_pairs.append((attacker, blocker))
                if self.evaluated_trample(attacker):
                    trample_inputs[attacker_id] = (
                        first_any.object_id if first_any else None,
                        power,
                        first.toughness if first else None,
                        first.damage if first else None,
                        max(0, first.toughness - first.damage) if first else 0,
                        power - remaining,
                        remaining,
                    )
                    if remaining:
                        assignments.append(
                            self._combat_assignment(
                                attacker,
                                target_player=defender_index,
                                amount=remaining,
                                trample=True,
                                lethal_required=0,
                            )
                        )
            for blocker in present:
                if blocker.object_id in eligible and blocker.power > 0:
                    assignments.append(self._combat_assignment(blocker, target=attacker))

        if len(
            {
                (assignment.source_id, assignment.target_id, assignment.target_player)
                for assignment in assignments
            }
        ) != len(assignments):
            raise AssertionError("a combatant repeated one assignment in a damage step")
        for source_id in {assignment.source_id for assignment in assignments}:
            source_assignments = [
                assignment for assignment in assignments if assignment.source_id == source_id
            ]
            if len(source_assignments) <= 1:
                continue
            source = self._combat_permanent(source_id, "damage source")
            is_multi_block_attacker = source_id in attackers and len(blocks.get(source_id, ())) > 1
            if (not self.evaluated_trample(source) and not is_multi_block_attacker) or sum(
                item.target_player is not None for item in source_assignments
            ) > 1:
                raise AssertionError("split assignments require bounded combat assignment")
        before_remaining = {
            permanent.object_id
            for permanent in tuple(attackers.values())
            + tuple(
                blocker
                for group in blocks.values()
                for blocker in (group if isinstance(group, tuple) else (group,))
            )
            if self.is_authoritative(permanent, "battlefield")
        }
        trample_life_before: dict[str, int] = {}
        trample_life_after: dict[str, int] = {}
        lifelink_assignments: dict[str, list[CombatDamageAssignment]] = {}
        for assignment in assignments:
            source = self._combat_permanent(assignment.source_id, "damage source")
            if self.evaluated_lifelink(source):
                lifelink_assignments.setdefault(source.object_id, []).append(assignment)
            if assignment.source_id in trample_inputs:
                trample_life_before.setdefault(
                    assignment.source_id, self.players[defender_index].life
                )
            if assignment.target_player is not None:
                self.players[assignment.target_player].life -= assignment.amount
                self.log(
                    "combat_damage_player",
                    source=source.card.name,
                    source_id=source.object_id,
                    target_player=assignment.target_player,
                    damage=assignment.amount,
                    damage_step=self._combat_damage_step_kind.value,
                    role=assignment.role,
                )
                if assignment.amount > 0:
                    event = self._new_rules_event(
                        RulesEventKind.COMBAT_DAMAGE_TO_PLAYER,
                        source.controller,
                        (source.object_id,),
                        source_id=source.object_id,
                        target_player=assignment.target_player,
                        amount=assignment.amount,
                    )
                    for fragment in self.interpreter.fragments(source.rules_card):
                        semantics = self.interpreter.combat_damage_draw_discard_semantic_coverage(
                            source.card, fragment
                        )
                        if semantics is not None and semantics.coverage.fully_supported:
                            self._enqueue_trigger(
                                event, source, fragment, TriggerEffect.COMBAT_DAMAGE_DRAW_DISCARD
                            )
            else:
                assert assignment.target_id is not None
                target = self._combat_permanent(assignment.target_id, "damage target")
                target.damage += assignment.amount
                self.log(
                    "combat_damage_assignment",
                    source=source.card.name,
                    source_id=source.object_id,
                    target=target.card.name,
                    target_id=target.object_id,
                    damage=assignment.amount,
                    damage_step=self._combat_damage_step_kind.value,
                    role=assignment.role,
                )
            if assignment.source_id in trample_inputs:
                trample_life_after[assignment.source_id] = self.players[defender_index].life
        for source_id, source_assignments in lifelink_assignments.items():
            source = self._combat_permanent(source_id, "Lifelink damage source")
            self._apply_lifelink_result(
                source,
                sum(assignment.amount for assignment in source_assignments),
                combat=True,
                damage_step=self._combat_damage_step_kind,
                target_ids=tuple(
                    assignment.target_id
                    for assignment in source_assignments
                    if assignment.target_id is not None
                ),
                target_players=tuple(
                    assignment.target_player
                    for assignment in source_assignments
                    if assignment.target_player is not None
                ),
            )
        for attacker, blocker in dict.fromkeys(damaged_pairs):
            self.log(
                "combat_damage_creatures",
                attacker=attacker.card.name,
                blocker=blocker.card.name,
            )

        resolved_kind = self._combat_damage_step_kind
        resolved_sequence = self._combat_damage_step_number
        resolved_total = self._combat_damage_total_steps
        self.check_state_based_actions()
        self.check_life()
        if self.winner is None and self.pending_triggers:
            self._put_pending_triggers_on_stack()
            self._drain_triggered_abilities()
        after_remaining = {
            object_id
            for object_id in before_remaining
            if isinstance((obj := self._objects.get(object_id)), Permanent)
            and self.is_authoritative(obj, "battlefield")
        }
        removed = tuple(sorted(before_remaining - after_remaining))
        trample_results: list[TrampleDamageEvidence] = []
        for source_id, (
            blocker_id,
            attacker_power,
            blocker_toughness,
            blocker_damage_before,
            lethal,
            blocker_assigned,
            player_assigned,
        ) in trample_inputs.items():
            blocker_after = self._objects.get(blocker_id) if blocker_id is not None else None
            blocker_survived = isinstance(blocker_after, Permanent) and self.is_authoritative(
                blocker_after, "battlefield"
            )
            trample_results.append(
                TrampleDamageEvidence(
                    source_id,
                    blocker_id,
                    resolved_kind,
                    attacker_power,
                    blocker_toughness,
                    blocker_damage_before,
                    lethal,
                    blocker_assigned,
                    player_assigned,
                    defender_index,
                    trample_life_before[source_id],
                    trample_life_after[source_id],
                    blocker_after.damage if blocker_survived else None,
                    blocker_survived,
                )
            )
        evidence = CombatDamageStepEvidence(
            resolved_kind,
            resolved_sequence,
            resolved_total,
            tuple(assignments),
            removed,
            tuple(trample_results),
        )
        self.combat_damage_evidence.append(evidence)
        self.log(
            "combat_damage_step_resolved",
            damage_step=resolved_kind.value,
            sequence=resolved_sequence,
            total_steps=resolved_total,
            assignments=len(assignments),
            removed_before_next_step=list(removed),
        )
        self._combat_damage_resolved = True
        self._advance_after_combat_damage()
        return evidence

    def _raphael_permission_for(self, player_index: int, card: CardObject) -> str | None:
        for source_id, (expiry_turn, chosen_id) in self._raphael_permissions.items():
            if expiry_turn != self.turn or chosen_id != card.object_id:
                continue
            if any(
                linked_id == card.object_id and owner_id == source_id
                for linked_id, _linked_card, owner_id in self._raphael_linked_exile.get(
                    source_id, ()
                )
            ):
                source = self._objects.get(source_id)
                if (
                    isinstance(source, Permanent)
                    and source.controller == player_index
                    and card.owner == player_index
                ):
                    return source_id
        return None

    def play_land(self, player_index: int, card: CardObject, *, from_raphael: bool = False) -> bool:
        player = self.players[player_index]
        if player_index != self.active_player or self.step not in {
            TurnStep.PRECOMBAT_MAIN,
            TurnStep.POSTCOMBAT_MAIN,
        }:
            return False
        if (
            not card.is_land
            or not (
                self.is_authoritative(card, "exile")
                if from_raphael
                else self.is_authoritative(card, "hand")
            )
            or card.owner != player_index
            or player.lands_played >= 1
            or (from_raphael and self._raphael_permission_for(player_index, card) is None)
        ):
            return False
        self.move_object(
            card,
            "battlefield",
            controller=player_index,
            summoning_sick=False,
            reason="raphael_land_played" if from_raphael else "land_played",
        )
        self.refresh_static_pt_modifiers()
        player.lands_played += 1
        self.log("land_played", player=player.name, card=card.name)
        return True

    @staticmethod
    def _mana_color(source: Permanent) -> str | None:
        match = re.search(r"Add \{([WUBRG])\}", source.rules_card.oracle_text)
        if match:
            return match.group(1)
        return {
            "Plains": "W",
            "Island": "U",
            "Swamp": "B",
            "Mountain": "R",
            "Forest": "G",
        }.get(source.card.name)

    @staticmethod
    def _mana_symbol_options(symbol: str) -> tuple[str, ...] | None:
        """Return the colors that can pay one fixed or hybrid symbol."""
        if symbol in {"W", "U", "B", "R", "G"}:
            return (symbol,)
        options = tuple(symbol.split("/"))
        if len(options) == 2 and set(options) == {"U", "R"}:
            return options
        return None

    def _select_mana_sources(
        self,
        requirement: ManaRequirement,
        available: list[Permanent],
        floating: dict[str, int] | None = None,
    ) -> tuple[list[str], list[Permanent]] | None:
        """Select colored and generic payment sources deterministically."""
        pool = {} if floating is None else dict(floating)
        floating_colors: list[str] = []
        chosen: list[Permanent] = []
        for symbol in requirement.colored:
            options = self._mana_symbol_options(symbol)
            if options is None:
                return None
            floating_color = next((color for color in options if pool.get(color, 0)), None)
            if floating_color is not None:
                pool[floating_color] -= 1
                floating_colors.append(floating_color)
                continue
            source = next(
                (permanent for permanent in available if self._mana_color(permanent) in options),
                None,
            )
            if source is None:
                return None
            chosen.append(source)
            available.remove(source)
        remaining_generic = requirement.generic
        for color in sorted(pool):
            take = min(pool[color], remaining_generic)
            floating_colors.extend([color] * take)
            remaining_generic -= take
            if remaining_generic == 0:
                break
        if len(available) < remaining_generic:
            return None
        chosen.extend(available[:remaining_generic])
        return floating_colors, chosen

    @staticmethod
    def mana_requirement(card: CardFact | CardObject) -> ManaRequirement | None:
        """Construct a fixed generic/colored mana cost, including hybrid symbols."""
        symbols = re.findall(r"\{([^}]+)\}", card.mana_cost)
        generic = 0
        colored: list[str] = []
        for symbol in symbols:
            if symbol.isdecimal():
                generic += int(symbol)
            elif Game._mana_symbol_options(symbol) is not None:
                colored.append(symbol)
            else:
                return None
        requirement = ManaRequirement(generic, tuple(colored))
        if requirement.total != card.mana_value:
            return None
        return requirement

    @staticmethod
    def activation_mana_requirement(mana_cost: str) -> ManaRequirement | None:
        """Construct one represented fixed activation mana requirement."""
        symbols = re.findall(r"\{([^}]+)\}", mana_cost)
        if "".join(f"{{{symbol}}}" for symbol in symbols) != mana_cost:
            return None
        generic = 0
        colored: list[str] = []
        for symbol in symbols:
            if symbol.isdecimal():
                generic += int(symbol)
            elif Game._mana_symbol_options(symbol) is not None:
                colored.append(symbol)
            else:
                return None
        return ManaRequirement(generic, tuple(colored))

    def _build_activation_payment_plan(
        self,
        player_index: int,
        source_id: str,
        oracle_fragment: str,
        requirement: ManaRequirement,
        available: list[Permanent],
        *,
        tap_source: bool = False,
        sacrifice_source: bool = False,
        counter_target_id: str | None = None,
        discard_source: bool = False,
    ) -> ActivationPaymentPlan | None:
        """Plan a supported activation with one typed, source-exact mana allocation."""
        if player_index not in range(2):
            return None
        ability_object_number = self._next_object_number + int(sacrifice_source or discard_source)
        payment_id = f"object-{ability_object_number:06d}"
        selected = self._select_mana_sources(
            requirement,
            list(available),
            self.floating_mana.snapshot(player_index, ManaSpendingContext.ACTIVATED_ABILITY),
        )
        if selected is None:
            return None
        floating_colors, chosen = selected
        mana_payment = None
        if floating_colors:
            requirements: dict[str, int] = {}
            for color in floating_colors:
                requirements[color] = requirements.get(color, 0) + 1
            mana_payment = self.floating_mana.plan_payment(
                player_index,
                requirements,
                payment_id,
                ManaSpendingContext.ACTIVATED_ABILITY,
            )
            if mana_payment is None:
                return None
        return ActivationPaymentPlan(
            player_index,
            source_id,
            oracle_fragment,
            requirement,
            tuple(permanent.object_id for permanent in chosen),
            tap_source,
            sacrifice_source,
            counter_target_id,
            payment_id,
            mana_payment,
        )

    def activation_payment_plan(
        self, player_index: int, source: Permanent, oracle_fragment: str
    ) -> ActivationPaymentPlan | None:
        """Build a deterministic activation payment without mutating game state."""
        if (
            player_index not in range(2)
            or not self.is_authoritative(source, "battlefield")
            or source.controller != player_index
        ):
            return None
        if oracle_fragment not in self.interpreter.fragments(source.rules_card):
            return None
        semantics = self.interpreter.activated_ability_semantics(source.card, oracle_fragment)
        if semantics is None or not semantics.coverage.fully_supported:
            return None
        if semantics.program.cost.discard_source:
            return None
        if (
            semantics.program.effect_kind is ActivatedEffectKind.ADVANCE_CLASS_LEVEL
            and source.class_level != semantics.program.class_level_target - 1
        ):
            return None
        cost = semantics.program.cost
        requirement = self.activation_mana_requirement(cost.mana_cost)
        if requirement is None:
            return None
        if cost.tap_source and (
            source.tapped
            or (
                source.card.is_creature
                and source.summoning_sick
                and not self._has_keyword(source, "Haste")
                and not self.has_temporary_keyword(source, TemporaryKeyword.HASTE)
            )
        ):
            return None
        available = [
            permanent
            for permanent in self.players[player_index].battlefield
            if permanent.card.is_land
            and not permanent.tapped
            and (not cost.tap_source or permanent is not source)
        ]
        counter_target_id = None
        if cost.remove_counter_target:
            eligible = tuple(
                permanent
                for permanent in self.players[player_index].battlefield
                if self.is_authoritative(permanent, "battlefield")
                and permanent.card.is_creature
                and permanent.counters.get("+1/+1", 0) > 0
            )
            offered = tuple(sorted(permanent.object_id for permanent in eligible))
            if not offered:
                return None
            counter_target_id = self.counter_target_chooser(player_index, source.object_id, offered)
            if counter_target_id not in offered:
                raise ValueError("counter-cost target chooser must return an eligible creature")
        return self._build_activation_payment_plan(
            player_index,
            source.object_id,
            oracle_fragment,
            requirement,
            available,
            tap_source=cost.tap_source,
            sacrifice_source=cost.sacrifice_source,
            counter_target_id=counter_target_id,
        )

    def legal_activated_ability_actions(self, player_index: int) -> tuple[ActionOption, ...]:
        """Generate bounded engine-owned activation options for the current priority window."""
        if (
            player_index != self.active_player
            or self.step not in {TurnStep.PRECOMBAT_MAIN, TurnStep.POSTCOMBAT_MAIN}
            or self.stack
        ):
            return ()
        options: list[ActionOption] = []
        for source in self.players[player_index].battlefield:
            for fragment in self.interpreter.fragments(source.rules_card):
                plan = self.activation_payment_plan(player_index, source, fragment)
                if plan is None:
                    continue
                semantics = self.interpreter.activated_ability_semantics(source.card, fragment)
                if semantics is None or not semantics.coverage.fully_supported:
                    continue
                choice_sets = (
                    tuple((color,) for color in ("W", "U", "B", "R", "G", "C"))
                    if semantics.program.effect_kind is ActivatedEffectKind.ADD_ANY_COLOR_MANA
                    else ((),)
                )
                if semantics.program.effect_kind is ActivatedEffectKind.MUTAGEN_COUNTER:
                    for target in self.players[0].battlefield + self.players[1].battlefield:
                        if self.is_authoritative(target, "battlefield") and target.card.is_creature:
                            options.append(
                                ActionOption(
                                    ActionKind.ACTIVATE_ABILITY,
                                    player_index,
                                    object_id=source.object_id,
                                    target_id=target.object_id,
                                    oracle_fragment=fragment,
                                )
                            )
                elif (
                    semantics.program.effect_kind
                    is ActivatedEffectKind.RETURN_ANOTHER_CREATURE_YOU_CONTROL_TO_OWNERS_HAND
                ):
                    for target in self.players[player_index].battlefield:
                        if target is source or not target.card.is_creature:
                            continue
                        options.append(
                            ActionOption(
                                ActionKind.ACTIVATE_ABILITY,
                                player_index,
                                object_id=source.object_id,
                                target_id=target.object_id,
                                oracle_fragment=fragment,
                            )
                        )
                elif semantics.program.effect_kind is ActivatedEffectKind.ATTACH_EQUIPMENT:
                    for target in self.players[player_index].battlefield:
                        if target.card.is_creature and target.controller == player_index:
                            options.append(
                                ActionOption(
                                    ActionKind.ACTIVATE_ABILITY,
                                    player_index,
                                    object_id=source.object_id,
                                    target_id=target.object_id,
                                    oracle_fragment=fragment,
                                )
                            )
                else:
                    options.extend(
                        ActionOption(
                            ActionKind.ACTIVATE_ABILITY,
                            player_index,
                            object_id=source.object_id,
                            oracle_fragment=fragment,
                            choice_ids=choice_ids,
                        )
                        for choice_ids in choice_sets
                    )
        return tuple(options)

    def legal_hand_activated_ability_actions(self, player_index: int) -> tuple[ActionOption, ...]:
        """Offer Oracle-derived landcycling from hand at its ordinary instant timing."""
        options = []
        for card in self.players[player_index].hand:
            for fragment in self.interpreter.fragments(card.card):
                plan = self._hand_activation_mana_sources(player_index, card, fragment)
                if plan is None:
                    continue
                options.append(
                    ActionOption(
                        ActionKind.ACTIVATE_ABILITY,
                        player_index,
                        object_id=card.object_id,
                        oracle_fragment=fragment,
                        priority_epoch=self.priority_state.epoch if self.priority_state else None,
                        uses_restricted_mana=self._uses_restricted_mana(plan, player_index),
                    )
                )
        return tuple(options)

    def legal_graveyard_activated_ability_actions(
        self, player_index: int
    ) -> tuple[ActionOption, ...]:
        """Offer Tunnel Rats from the graveyard whenever its controller can activate it."""
        state = self.priority_state
        if state is not None:
            if state.resolution_pending or state.player_index != player_index:
                return ()
        elif (
            self.stack
            or player_index != self.active_player
            or self.step
            not in {
                TurnStep.PRECOMBAT_MAIN,
                TurnStep.POSTCOMBAT_MAIN,
            }
        ):
            return ()
        options = []
        for source in self.players[player_index].graveyard:
            for fragment in self.interpreter.fragments(source.card):
                semantics = self.interpreter.activated_ability_semantics(source.card, fragment)
                if (
                    semantics is None
                    or not semantics.coverage.fully_supported
                    or semantics.program.effect_kind
                    is not ActivatedEffectKind.RETURN_SELF_FROM_GRAVEYARD_TAPPED
                    or self._graveyard_activation_mana_sources(player_index, source, fragment)
                    is None
                ):
                    continue
                plan = self._graveyard_activation_mana_sources(player_index, source, fragment)
                options.append(
                    ActionOption(
                        ActionKind.ACTIVATE_ABILITY,
                        player_index,
                        object_id=source.object_id,
                        oracle_fragment=fragment,
                        priority_epoch=state.epoch if state is not None else None,
                        uses_restricted_mana=self._uses_restricted_mana(plan, player_index),
                    )
                )
        return tuple(options)

    def _graveyard_activation_mana_sources(
        self, player_index: int, source: CardObject, oracle_fragment: str
    ) -> ActivationPaymentPlan | None:
        if (
            player_index not in range(2)
            or not self.is_authoritative(source, "graveyard")
            or source.owner != player_index
        ):
            return None
        semantics = self.interpreter.activated_ability_semantics(source.card, oracle_fragment)
        if (
            semantics is None
            or not semantics.coverage.fully_supported
            or semantics.program.effect_kind
            is not ActivatedEffectKind.RETURN_SELF_FROM_GRAVEYARD_TAPPED
        ):
            return None
        requirement = self.activation_mana_requirement(semantics.program.cost.mana_cost)
        if requirement is None:
            return None
        available = [
            permanent
            for permanent in self.players[player_index].battlefield
            if permanent.card.is_land and not permanent.tapped
        ]
        return self._build_activation_payment_plan(
            player_index,
            source.object_id,
            oracle_fragment,
            requirement,
            available,
        )

    def _hand_activation_mana_sources(
        self, player_index: int, card: CardObject, fragment: str
    ) -> ActivationPaymentPlan | None:
        if (
            not self.is_authoritative(card, "hand")
            or card.owner != player_index
            or player_index not in range(2)
        ):
            return None
        semantics = self.interpreter.activated_ability_semantics(card.card, fragment)
        if (
            fragment not in self.interpreter.fragments(card.card)
            or semantics is None
            or not semantics.coverage.fully_supported
            or semantics.program.effect_kind is not ActivatedEffectKind.SEARCH_LAND_TYPE
            or not semantics.program.cost.discard_source
        ):
            return None
        requirement = self.activation_mana_requirement(semantics.program.cost.mana_cost)
        if requirement is None:
            return None
        available = [
            land
            for land in self.players[player_index].battlefield
            if land.card.is_land and not land.tapped and self.is_authoritative(land, "battlefield")
        ]
        return self._build_activation_payment_plan(
            player_index,
            card.object_id,
            fragment,
            requirement,
            available,
            discard_source=True,
        )

    def announce_hand_activated_ability(
        self, player_index: int, card: CardObject, fragment: str
    ) -> ActivatedAbilityObject | None:
        """Pay mana and discard as one authoritative hand activation transaction."""
        if (
            self.priority_state is None
            and (
                player_index != self.active_player
                or self.step not in {TurnStep.PRECOMBAT_MAIN, TurnStep.POSTCOMBAT_MAIN}
                or self.stack
            )
        ) or (
            self.priority_state is not None
            and (
                self.priority_state.player_index != player_index
                or self.priority_state.resolution_pending
            )
        ):
            return None
        plan = self._hand_activation_mana_sources(player_index, card, fragment)
        if plan is None:
            return None
        if plan.mana_payment is not None:
            self.floating_mana.validate_payment(player_index, plan.mana_payment)
        lands = tuple(self._objects[item] for item in plan.mana_source_ids)
        if not all(isinstance(land, Permanent) for land in lands):
            return None
        semantics = self.interpreter.activated_ability_semantics(card.card, fragment)
        assert semantics is not None
        owner = self.players[card.owner]
        hand_index = owner.hand.index(card)
        previous_number = self._next_object_number
        previous_taps = tuple(land.tapped for land in lands)
        allocations: tuple[PaymentAllocation, ...] = ()
        discarded = None
        ability = None
        try:
            discarded = CardObject(
                self._allocate_object_id(), card.card, card.owner, card.owner, "graveyard"
            )
            ability = ActivatedAbilityObject(
                self._allocate_object_id(),
                player_index,
                card.object_id,
                card.card,
                fragment,
                semantics.program,
                tuple(land.object_id for land in lands),
                False,
                discarded_destination_id=discarded.object_id,
            )
            for land in lands:
                land.tapped = True
            owner.hand.pop(hand_index)
            owner.graveyard.append(discarded)
            card.zone = "former"
            self._register(discarded)
            self._register(ability)
            self.stack.append(ability)
            if plan.mana_payment is not None:
                allocations = self.floating_mana.commit_payment(player_index, plan.mana_payment)
        except Exception:
            for land, tapped in zip(lands, previous_taps, strict=True):
                land.tapped = tapped
            if discarded is not None:
                owner.graveyard[:] = [item for item in owner.graveyard if item is not discarded]
                self._objects.pop(discarded.object_id, None)
            if card not in owner.hand:
                owner.hand.insert(hand_index, card)
            card.zone = "hand"
            if ability is not None:
                self.stack[:] = [item for item in self.stack if item is not ability]
                self._objects.pop(ability.object_id, None)
            self._next_object_number = previous_number
            raise
        self.activation_evidence.append(
            ActivationEvidence(
                ability.object_id,
                card.object_id,
                player_index,
                fragment,
                ability.mana_source_ids,
                False,
                False,
                payment_id=plan.payment_id,
                mana_requirement=plan.requirement,
                mana_allocations=allocations,
            )
        )
        self.log(
            "zone_changed",
            card=card.name,
            owner=owner.name,
            source_object_id=card.object_id,
            destination_object_id=discarded.object_id,
            source_zone="hand",
            destination_zone="graveyard",
            reason="landcycling_discard_cost",
        )
        self.log(
            "activation_cost_paid",
            player=owner.name,
            player_index=player_index,
            source_id=card.object_id,
            stack_object_id=ability.object_id,
            oracle_fragment=fragment,
            generic=plan.requirement.generic,
            colored=list(plan.requirement.colored),
            mana_cost=semantics.program.cost.mana_cost,
            mana_source_ids=list(ability.mana_source_ids),
            payment_id=plan.payment_id,
            spending_context=ManaSpendingContext.ACTIVATED_ABILITY.value,
            mana_allocations=[
                {
                    "production_event_id": item.production_event_id,
                    "color": item.color,
                    "quantity": item.quantity,
                }
                for item in allocations
            ],
            discard_source=True,
            discarded_destination_id=discarded.object_id,
        )
        self.log(
            "activation_announced",
            player=owner.name,
            player_index=player_index,
            source=card.name,
            source_id=card.object_id,
            stack_object_id=ability.object_id,
            oracle_fragment=fragment,
        )
        self._begin_priority_window()
        return ability

    def announce_graveyard_activated_ability(
        self, player_index: int, source: CardObject, oracle_fragment: str
    ) -> ActivatedAbilityObject | None:
        state = self.priority_state
        if (
            player_index not in range(2)
            or not self.is_authoritative(source, "graveyard")
            or source.owner != player_index
            or (
                state is not None
                and (state.resolution_pending or state.player_index != player_index)
            )
            or (
                state is None
                and (
                    self.stack
                    or player_index != self.active_player
                    or self.step not in {TurnStep.PRECOMBAT_MAIN, TurnStep.POSTCOMBAT_MAIN}
                )
            )
        ):
            return None
        semantics = self.interpreter.activated_ability_semantics(source.card, oracle_fragment)
        if (
            semantics is None
            or not semantics.coverage.fully_supported
            or semantics.program.effect_kind
            is not ActivatedEffectKind.RETURN_SELF_FROM_GRAVEYARD_TAPPED
        ):
            return None
        payment_plan = self._graveyard_activation_mana_sources(
            player_index, source, oracle_fragment
        )
        if payment_plan is None:
            return None
        if payment_plan.mana_payment is not None:
            self.floating_mana.validate_payment(player_index, payment_plan.mana_payment)
        chosen = tuple(self._objects[item] for item in payment_plan.mana_source_ids)
        if not all(isinstance(permanent, Permanent) for permanent in chosen):
            return None
        previous_taps = tuple(permanent.tapped for permanent in chosen)
        previous_number = self._next_object_number
        ability = None
        allocations: tuple[PaymentAllocation, ...] = ()
        try:
            for permanent in chosen:
                permanent.tapped = True
            ability = ActivatedAbilityObject(
                self._allocate_object_id(),
                player_index,
                source.object_id,
                source.card,
                oracle_fragment,
                semantics.program,
                payment_plan.mana_source_ids,
                False,
                False,
            )
            self._register(ability)
            self.stack.append(ability)
            if payment_plan.mana_payment is not None:
                allocations = self.floating_mana.commit_payment(
                    player_index, payment_plan.mana_payment
                )
        except Exception:
            for permanent, tapped in zip(chosen, previous_taps, strict=True):
                permanent.tapped = tapped
            if ability is not None:
                self.stack[:] = [item for item in self.stack if item is not ability]
                self._objects.pop(ability.object_id, None)
            self._next_object_number = previous_number
            raise
        self.activation_evidence.append(
            ActivationEvidence(
                ability.object_id,
                source.object_id,
                player_index,
                oracle_fragment,
                ability.mana_source_ids,
                False,
                False,
                payment_id=payment_plan.payment_id,
                mana_requirement=payment_plan.requirement,
                mana_allocations=allocations,
            )
        )
        self.log(
            "graveyard_ability_announced",
            source_id=source.object_id,
            stack_object_id=ability.object_id,
            reason="tunnel_rats_return",
        )
        self.log(
            "activation_announced",
            player=self.players[player_index].name,
            player_index=player_index,
            source=source.card.name,
            source_id=source.object_id,
            stack_object_id=ability.object_id,
            oracle_fragment=oracle_fragment,
        )
        self.log(
            "activation_cost_paid",
            player=self.players[player_index].name,
            player_index=player_index,
            source_id=source.object_id,
            stack_object_id=ability.object_id,
            oracle_fragment=oracle_fragment,
            generic=payment_plan.requirement.generic,
            colored=list(payment_plan.requirement.colored),
            mana_source_ids=[p.object_id for p in chosen],
            payment_id=payment_plan.payment_id,
            spending_context=ManaSpendingContext.ACTIVATED_ABILITY.value,
            mana_allocations=[
                {
                    "production_event_id": item.production_event_id,
                    "color": item.color,
                    "quantity": item.quantity,
                }
                for item in allocations
            ],
            floating_mana=[
                {"color": item.color, "quantity": item.quantity} for item in allocations
            ],
            tap_source=False,
            sacrifice_source=False,
            sacrificed_destination_id=None,
        )
        self.log(
            "activated_ability_stacked",
            stack_object_id=ability.object_id,
            source_id=source.object_id,
            controller=self.players[player_index].name,
        )
        self._begin_priority_window()
        return ability

    def announce_activated_ability(
        self,
        player_index: int,
        source: Permanent,
        oracle_fragment: str,
        *,
        target_ids: tuple[str, ...] = (),
        choice_ids: tuple[str, ...] = (),
    ) -> ActivatedAbilityObject | None:
        """Revalidate, transactionally pay, and put one activated ability on the stack."""
        if (
            not self.is_authoritative(source, "battlefield")
            or (
                player_index != self.active_player
                and not (
                    self.priority_state is not None
                    and self.priority_state.player_index == player_index
                )
            )
            or (
                self.stack
                and not (
                    self.priority_state is not None
                    and self.priority_state.player_index == player_index
                )
            )
            or source.controller != player_index
        ):
            return None
        if oracle_fragment not in self.interpreter.fragments(source.rules_card):
            return None
        semantics = self.interpreter.activated_ability_semantics(source.card, oracle_fragment)
        if semantics is None or not semantics.coverage.fully_supported:
            return None
        if semantics.program.cost.discard_source:
            return None
        if semantics.program.effect_kind is ActivatedEffectKind.ADVANCE_CLASS_LEVEL and (
            self.priority_state is not None
            or self.step not in {TurnStep.PRECOMBAT_MAIN, TurnStep.POSTCOMBAT_MAIN}
            or source.class_level != semantics.program.class_level_target - 1
        ):
            return None
        if semantics.program.effect_kind is ActivatedEffectKind.MUTAGEN_COUNTER and (
            player_index != self.active_player
            or self.step not in {TurnStep.PRECOMBAT_MAIN, TurnStep.POSTCOMBAT_MAIN}
            or self.stack
            or self.priority_state is not None
        ):
            return None
        counter_target = semantics.program.effect_kind is ActivatedEffectKind.COUNTER_TARGET_SPELL
        mutagen_counter = semantics.program.effect_kind is ActivatedEffectKind.MUTAGEN_COUNTER
        targeted_return = (
            semantics.program.effect_kind
            is ActivatedEffectKind.RETURN_ANOTHER_CREATURE_YOU_CONTROL_TO_OWNERS_HAND
        )
        targeted_equipment = semantics.program.effect_kind is ActivatedEffectKind.ATTACH_EQUIPMENT
        if semantics.program.effect_kind is not ActivatedEffectKind.ADD_ANY_COLOR_MANA and (
            choice_ids or semantics.program.choices_required
        ):
            return None
        if (
            semantics.program.effect_kind is ActivatedEffectKind.ADD_ANY_COLOR_MANA
            and choice_ids not in {("W",), ("U",), ("B",), ("R",), ("G",), ("C",)}
        ):
            return None
        if counter_target:
            if len(target_ids) != 1 or not self._is_legal_counter_target(
                self._objects.get(target_ids[0]), player_index
            ):
                return None
        elif mutagen_counter:
            if len(target_ids) != 1:
                return None
            target = self._objects.get(target_ids[0])
            if (
                not isinstance(target, Permanent)
                or not self.is_authoritative(target, "battlefield")
                or not target.card.is_creature
            ):
                return None
        elif targeted_return:
            if len(target_ids) != 1:
                return None
            target = self._objects.get(target_ids[0])
            if (
                not isinstance(target, Permanent)
                or not self.is_authoritative(target, "battlefield")
                or target is source
                or target.controller != player_index
                or not target.card.is_creature
            ):
                return None
        elif targeted_equipment:
            if len(target_ids) != 1:
                return None
            target = self._objects.get(target_ids[0])
            if (
                not isinstance(target, Permanent)
                or not self.is_authoritative(target, "battlefield")
                or target.controller != player_index
                or not target.card.is_creature
            ):
                return None
        elif target_ids or semantics.program.target_count:
            return None
        plan = self.activation_payment_plan(player_index, source, oracle_fragment)
        if plan is None:
            return None
        if plan.mana_payment is not None:
            self.floating_mana.validate_payment(player_index, plan.mana_payment)
        mana_sources: list[Permanent] = []
        for object_id in plan.mana_source_ids:
            candidate = self._objects.get(object_id)
            if not isinstance(candidate, Permanent) or not self.is_authoritative(
                candidate, "battlefield"
            ):
                raise ValueError("activation mana source is not authoritative")
            mana_sources.append(candidate)
        if len({candidate.object_id for candidate in mana_sources}) != len(mana_sources):
            raise ValueError("activation payment cannot reuse a mana source")
        prior_mana_taps = tuple(candidate.tapped for candidate in mana_sources)
        prior_source_tapped = source.tapped
        counter_target = (
            self._objects.get(plan.counter_target_id) if plan.counter_target_id else None
        )
        prior_counter_count = (
            counter_target.counters.get("+1/+1", 0)
            if isinstance(counter_target, Permanent)
            else None
        )
        starting_object_number = self._next_object_number
        source_index = self.players[source.controller].battlefield.index(source)
        sacrificed: CardObject | None = None
        ability: ActivatedAbilityObject | None = None
        allocations: tuple[PaymentAllocation, ...] = ()
        try:
            if plan.sacrifice_source:
                sacrificed = CardObject(
                    self._allocate_object_id(),
                    source.card,
                    source.owner,
                    source.owner,
                    "graveyard",
                    is_token=source.is_token,
                )
            ability = ActivatedAbilityObject(
                object_id=self._allocate_object_id(),
                controller=player_index,
                source_id=source.object_id,
                source_card=source.card,
                oracle_fragment=oracle_fragment,
                program=semantics.program,
                mana_source_ids=plan.mana_source_ids,
                tap_source=plan.tap_source,
                sacrifice_source=plan.sacrifice_source,
                sacrificed_destination_id=(
                    sacrificed.object_id if sacrificed is not None else None
                ),
                target_ids=target_ids,
                choice_ids=choice_ids,
                cost_target_id=plan.counter_target_id,
                cost_target_card=(
                    counter_target.card if isinstance(counter_target, Permanent) else None
                ),
                cost_target_object=counter_target
                if isinstance(counter_target, Permanent)
                else None,
            )
            for mana_source in mana_sources:
                mana_source.tapped = True
            if plan.tap_source:
                source.tapped = True
            if plan.counter_target_id is not None:
                if (
                    not isinstance(counter_target, Permanent)
                    or not self.is_authoritative(counter_target, "battlefield")
                    or counter_target.controller != player_index
                    or not counter_target.card.is_creature
                    or counter_target.counters.get("+1/+1", 0) <= 0
                ):
                    raise ValueError("counter-cost target became illegal")
                counter_target.counters["+1/+1"] -= 1
                if counter_target.counters["+1/+1"] == 0:
                    del counter_target.counters["+1/+1"]
                self.log(
                    "counter_removed_as_activation_cost",
                    source_id=source.object_id,
                    cost_target_id=counter_target.object_id,
                    counter_type="+1/+1",
                    counters_before=prior_counter_count,
                    counters_after=counter_target.counters.get("+1/+1", 0),
                )
            if sacrificed is not None:
                self.players[source.controller].battlefield.pop(source_index)
                self.players[source.owner].graveyard.append(sacrificed)
                source.zone = "former"
                self._register(sacrificed)
            mana_ability = semantics.program.effect_kind in {
                ActivatedEffectKind.ADD_ANY_COLOR_MANA,
                ActivatedEffectKind.ADD_FIXED_COLOR_MANA,
            }
            self._register(ability)
            if mana_ability:
                ability.zone = "former"
            else:
                self.stack.append(ability)
            if plan.mana_payment is not None:
                allocations = self.floating_mana.commit_payment(player_index, plan.mana_payment)
        except Exception:
            for mana_source, tapped in zip(mana_sources, prior_mana_taps, strict=True):
                mana_source.tapped = tapped
            source.tapped = prior_source_tapped
            if isinstance(counter_target, Permanent) and prior_counter_count is not None:
                counter_target.counters["+1/+1"] = prior_counter_count
            if sacrificed is not None:
                self.players[source.owner].graveyard[:] = [
                    item for item in self.players[source.owner].graveyard if item is not sacrificed
                ]
                self._objects.pop(sacrificed.object_id, None)
                if source not in self.players[source.controller].battlefield:
                    self.players[source.controller].battlefield.insert(source_index, source)
                source.zone = "battlefield"
            if ability is not None:
                self.stack[:] = [entry for entry in self.stack if entry is not ability]
                self._objects.pop(ability.object_id, None)
            self._next_object_number = starting_object_number
            raise
        mana_ability = semantics.program.effect_kind in {
            ActivatedEffectKind.ADD_ANY_COLOR_MANA,
            ActivatedEffectKind.ADD_FIXED_COLOR_MANA,
        }
        evidence = ActivationEvidence(
            ability.object_id,
            source.object_id,
            player_index,
            oracle_fragment,
            plan.mana_source_ids,
            plan.tap_source,
            mana_ability,
            plan.counter_target_id,
            payment_id=plan.payment_id,
            mana_requirement=plan.requirement,
            mana_allocations=allocations,
        )
        self.activation_evidence.append(evidence)
        if sacrificed is not None:
            self.log(
                "zone_changed",
                card=source.card.name,
                owner=self.players[source.owner].name,
                source_object_id=source.object_id,
                destination_object_id=sacrificed.object_id,
                source_zone="battlefield",
                destination_zone="graveyard",
                reason="activation_sacrifice_cost",
            )
        self.log(
            "activation_announced",
            player=self.players[player_index].name,
            player_index=player_index,
            source=source.card.name,
            source_id=source.object_id,
            stack_object_id=ability.object_id,
            oracle_fragment=oracle_fragment,
        )
        self.log(
            "activation_cost_paid",
            player=self.players[player_index].name,
            player_index=player_index,
            source_id=source.object_id,
            stack_object_id=ability.object_id,
            oracle_fragment=oracle_fragment,
            generic=plan.requirement.generic,
            colored=list(plan.requirement.colored),
            mana_source_ids=list(plan.mana_source_ids),
            payment_id=plan.payment_id,
            spending_context=ManaSpendingContext.ACTIVATED_ABILITY.value,
            mana_allocations=[
                {
                    "production_event_id": item.production_event_id,
                    "color": item.color,
                    "quantity": item.quantity,
                }
                for item in allocations
            ],
            tap_source=plan.tap_source,
            sacrifice_source=plan.sacrifice_source,
            sacrificed_destination_id=(sacrificed.object_id if sacrificed is not None else None),
        )
        if mana_ability:
            mana_color = (
                choice_ids[0]
                if semantics.program.effect_kind is ActivatedEffectKind.ADD_ANY_COLOR_MANA
                else semantics.program.mana_color
            )
            if mana_color is None:
                raise AssertionError("fixed mana ability lacks its interpreted output color")
            allowed_contexts = semantics.program.mana_allowed_contexts
            self.floating_mana.add(
                player_index,
                source.object_id,
                mana_color,
                1,
                ability.object_id,
                controller=player_index,
                allowed_contexts=allowed_contexts,
                expiration_boundary=(f"turn-{self.turn}:step-end:{self.step.value}"),
            )
            self.log(
                "floating_mana_produced",
                source_id=source.object_id,
                stack_object_id=ability.object_id,
                player_index=player_index,
                controller=player_index,
                color=mana_color,
                quantity=1,
                allowed_contexts=allowed_contexts,
                oracle_fragment=oracle_fragment,
                source_oracle_id=source.card.oracle_id,
                source_type_line=source.card.type_line,
            )
            self.log(
                "activated_ability_resolved",
                stack_object_id=ability.object_id,
                source_id=source.object_id,
                card=source.card.name,
                controller=self.players[player_index].name,
                delivered=True,
                mana_ability=True,
            )
        else:
            self.log(
                "activated_ability_stacked",
                stack_object_id=ability.object_id,
                source_id=source.object_id,
                controller=self.players[player_index].name,
            )
        if sacrificed is not None:
            self.check_state_based_actions()
        if not mana_ability:
            self._begin_priority_window()
        if (
            sacrificed is not None
            and semantics.program.effect_kind is ActivatedEffectKind.GAIN_THREE_LIFE
        ):
            assert self.priority_state is not None
            self.food_activation_evidence.append(
                FoodActivationEvidence(
                    source_id=source.object_id,
                    source_name=source.card.name,
                    source_type_line=source.card.type_line,
                    source_owner=source.owner,
                    controller=player_index,
                    source_was_token=source.is_token,
                    oracle_fragment=oracle_fragment,
                    turn=self.turn,
                    step=self.step.value,
                    source_zone_before="battlefield",
                    mana_requirement=plan.requirement,
                    mana_source_ids=plan.mana_source_ids,
                    source_tapped_before=prior_source_tapped,
                    tap_paid=plan.tap_source,
                    sacrifice_paid=True,
                    sacrificed_destination_id=sacrificed.object_id,
                    sacrificed_destination_zone="graveyard",
                    stack_object_id=ability.object_id,
                    priority_epoch=self.priority_state.epoch,
                    resolved=False,
                    final_source_disposition=sacrificed.zone,
                )
            )
        return ability

    def activate_ability(
        self,
        player_index: int,
        source: Permanent,
        oracle_fragment: str,
        *,
        target_ids: tuple[str, ...] = (),
        choice_ids: tuple[str, ...] = (),
    ) -> bool:
        """Announce one ability and open the bounded engine-owned priority window."""
        ability = self.announce_activated_ability(
            player_index, source, oracle_fragment, target_ids=target_ids, choice_ids=choice_ids
        )
        return ability is not None

    def _validate_counterspell_provenance(self, ability: ActivatedAbilityObject) -> None:
        if ability.program.effect_kind is not ActivatedEffectKind.COUNTER_TARGET_SPELL:
            return
        semantics = self.interpreter.activated_ability_semantics(
            ability.source_card, ability.oracle_fragment
        )
        source = self._objects.get(ability.source_id)
        activation = next(
            (
                item
                for item in self.activation_evidence
                if item.stack_object_id == ability.object_id
            ),
            None,
        )
        sacrificed = self._objects.get(ability.sacrificed_destination_id or "")
        if (
            semantics is None
            or not semantics.coverage.fully_supported
            or semantics.program != ability.program
            or activation is None
            or activation.resolved is not False
            or activation.source_id != ability.source_id
            or activation.controller != ability.controller
            or activation.oracle_fragment != ability.oracle_fragment
            or activation.mana_source_ids != ability.mana_source_ids
            or not ability.sacrifice_source
            or not isinstance(source, Permanent)
            or source.card is not ability.source_card
            or source.zone != "former"
            or not isinstance(sacrificed, CardObject)
            or sacrificed.card is not ability.source_card
            or sacrificed.zone != "graveyard"
            or len(ability.target_ids) != 1
            or not isinstance(self._objects.get(ability.target_ids[0]), StackObject)
            or self._objects.get(ability.target_ids[0]).object_id != ability.target_ids[0]
        ):
            raise ValueError("counter activation provenance is invalid")

    def _validate_counter_cost_provenance(self, ability: ActivatedAbilityObject) -> None:
        if not ability.program.cost.remove_counter_target:
            return
        target = self._objects.get(ability.cost_target_id or "")
        if (
            ability.cost_target_id is None
            or ability.cost_target_object is None
            or ability.cost_target_object.object_id != ability.cost_target_id
            or ability.cost_target_object.card is not ability.cost_target_card
            or (target is not None and target is not ability.cost_target_object)
        ):
            raise ValueError("counter-cost target provenance is invalid")

    def _resolve_activated_ability(self, ability: ActivatedAbilityObject) -> None:
        if (
            not self.stack
            or self.stack[-1] is not ability
            or not self.is_authoritative(ability, "stack")
        ):
            raise ValueError("activated ability must be the authoritative top stack object")
        if any(item.stack_object_id == ability.object_id for item in self.food_activation_evidence):
            self._validate_food_activation_linkage(ability)
        self._validate_counterspell_provenance(ability)
        self._validate_counter_cost_provenance(ability)
        semantics = self.interpreter.activated_ability_semantics(
            ability.source_card, ability.oracle_fragment
        )
        if (
            semantics is None
            or not semantics.coverage.fully_supported
            or semantics.program != ability.program
        ):
            raise AssertionError("stacked activation no longer has executable semantics")
        if ability.program.effect_kind is ActivatedEffectKind.SEARCH_LAND_TYPE:
            source = self._objects.get(ability.source_id)
            discarded = self._objects.get(ability.discarded_destination_id or "")
            if (
                not isinstance(source, CardObject)
                or source.zone != "former"
                or source.card is not ability.source_card
                or not isinstance(discarded, CardObject)
                or discarded.card is not ability.source_card
                or discarded.owner != ability.controller
                or ability.discarded_destination_id != discarded.object_id
                or not self.is_authoritative(discarded, "graveyard")
            ):
                raise ValueError("landcycling discard provenance is invalid")
        self.stack.pop()
        ability.zone = "former"
        source = self._objects.get(ability.source_id)
        source_permanent = (
            source
            if isinstance(source, Permanent) and self.is_authoritative(source, "battlefield")
            else None
        )
        delivered = False
        food_life_before: int | None = None
        if ability.program.effect_kind is ActivatedEffectKind.SEARCH_LAND_TYPE:
            land_type = self.interpreter.LANDCYCLING.fullmatch(ability.oracle_fragment)
            assert land_type is not None
            player = self.players[ability.controller]
            matches = sorted(
                (
                    card
                    for card in player.library
                    if re.search(rf"\b{land_type.group('land')}\b", card.card.type_line)
                ),
                key=lambda card: card.object_id,
            )
            found = matches[0] if matches else None
            if found is not None:
                self.log(
                    "landcycling_revealed",
                    source_id=ability.source_id,
                    stack_object_id=ability.object_id,
                    card=found.name,
                    library_object_id=found.object_id,
                )
                in_hand = self.move_object(found, "hand", reason="landcycling_search")
                delivered = True
                self.log(
                    "landcycling_found",
                    source_id=ability.source_id,
                    stack_object_id=ability.object_id,
                    card=in_hand.name,
                    hand_object_id=in_hand.object_id,
                )
            player.library[:] = self.rng.shuffled(
                player.library, domain=f"landcycling:{ability.object_id}"
            )
            self.log(
                "landcycling_shuffled",
                source_id=ability.source_id,
                stack_object_id=ability.object_id,
                found=delivered,
                library_size=len(player.library),
            )
        if (
            ability.program.effect_kind is ActivatedEffectKind.ADVANCE_CLASS_LEVEL
            and source_permanent is not None
            and source_permanent.class_level == ability.program.class_level_target - 1
            and "Class" in source_permanent.card.type_line
        ):
            previous_level = source_permanent.class_level
            source_permanent.class_level = ability.program.class_level_target
            event = self._new_rules_event(
                RulesEventKind.CLASS_LEVEL_ADVANCED,
                ability.controller,
                (source_permanent.object_id,),
                source_id=source_permanent.object_id,
            )
            if source_permanent.class_level == 2:
                recovery_fragment = CardInterpreter.CLASS_LEVEL_TWO_RECOVERY
                self._enqueue_trigger(
                    event,
                    source_permanent,
                    recovery_fragment,
                    TriggerEffect.CLASS_LEVEL_TWO_RECOVERY,
                )
            self.log(
                "class_level_advanced",
                source_id=source_permanent.object_id,
                stack_object_id=ability.object_id,
                from_level=previous_level,
                to_level=source_permanent.class_level,
                oracle_fragment=ability.oracle_fragment,
            )
            delivered = True
        if ability.program.effect_kind is ActivatedEffectKind.GRANT_REACH_UNTIL_EOT:
            if isinstance(source_permanent, Permanent) and self.is_authoritative(
                source_permanent, "battlefield"
            ):
                source_permanent.temporary_keyword_effects.append(
                    TemporaryKeywordEffect(
                        TemporaryKeyword.REACH,
                        "until_end_of_turn",
                        source_permanent.object_id,
                        ability.oracle_fragment,
                        timestamp=self._effect_timestamp(),
                    )
                )
                self.log(
                    "frog_butler_reach_granted",
                    source_id=source_permanent.object_id,
                    stack_object_id=ability.object_id,
                )
                delivered = True
        elif ability.program.effect_kind in {
            ActivatedEffectKind.ADD_ANY_COLOR_MANA,
            ActivatedEffectKind.ADD_FIXED_COLOR_MANA,
        }:
            mana_color = (
                ability.choice_ids[0]
                if ability.program.effect_kind is ActivatedEffectKind.ADD_ANY_COLOR_MANA
                else ability.program.mana_color
            )
            if mana_color is None:
                raise AssertionError("fixed mana ability lacks its interpreted output color")
            self.floating_mana.add(
                ability.controller,
                ability.source_id,
                mana_color,
                1,
                ability.object_id,
                controller=ability.controller,
                allowed_contexts=ability.program.mana_allowed_contexts,
                expiration_boundary=(f"turn-{self.turn}:step-end:{self.step.value}"),
            )
            self.log(
                "floating_mana_produced",
                source_id=ability.source_id,
                stack_object_id=ability.object_id,
                player_index=ability.controller,
                color=mana_color,
                quantity=1,
                allowed_contexts=ability.program.mana_allowed_contexts,
            )
            delivered = True
        if (
            ability.program.effect_kind is ActivatedEffectKind.RETURN_SELF_FROM_GRAVEYARD_TAPPED
            and isinstance(source, CardObject)
            and self.is_authoritative(source, "graveyard")
        ):
            self.players[source.owner].graveyard.remove(source)
            source.zone = "former"
            returned = self.create_permanent(
                source.card, ability.controller, tapped=True, summoning_sick=False
            )
            self.log(
                "tunnel_rats_returned",
                source_id=source.object_id,
                permanent_id=returned.object_id,
                tapped=True,
            )
            delivered = True
        food_life_after: int | None = None
        if ability.program.effect_kind is ActivatedEffectKind.DRAW_CARD:
            before = len(self.players[ability.controller].hand)
            drew = self.draw(self.players[ability.controller], 1)
            self.log(
                "ray_fillets_draw_resolved",
                stack_object_id=ability.object_id,
                source_id=ability.source_id,
                cost_target_id=ability.cost_target_id,
                cards_drawn=1 if drew else 0,
                hand_size_before=before,
                hand_size_after=len(self.players[ability.controller].hand),
            )
            delivered = drew
        elif ability.program.effect_kind is ActivatedEffectKind.GRANT_TOKEN_HASTE_UNTIL_EOT:
            recipients = [
                p
                for player in self.players
                for p in player.battlefield
                if p.controller == ability.controller and p.is_token and p.card.is_creature
            ]
            for recipient in recipients:
                if not any(
                    e.keyword is TemporaryKeyword.HASTE
                    and e.source_id == ability.source_id
                    and e.oracle_fragment == ability.oracle_fragment
                    for e in recipient.temporary_keyword_effects
                ):
                    recipient.temporary_keyword_effects.append(
                        TemporaryKeywordEffect(
                            TemporaryKeyword.HASTE,
                            "until_end_of_turn",
                            ability.source_id,
                            ability.oracle_fragment,
                            timestamp=self._effect_timestamp(),
                        )
                    )
            self.log(
                "token_haste_resolved",
                stack_object_id=ability.object_id,
                source_id=ability.source_id,
                recipient_ids=[p.object_id for p in recipients],
                quantity=len(recipients),
            )
        elif ability.program.effect_kind is ActivatedEffectKind.MUTAGEN_COUNTER:
            target = self._objects.get(ability.target_ids[0]) if ability.target_ids else None
            if (
                isinstance(target, Permanent)
                and self.is_authoritative(target, "battlefield")
                and target.card.is_creature
            ):
                self.place_counters(
                    target,
                    "+1/+1",
                    1,
                    source_card=ability.source_card.name,
                    oracle_fragment=ability.oracle_fragment,
                    source_id=ability.source_id,
                    stack_object_id=ability.object_id,
                )
                self.log(
                    "mutagen_counter_placed",
                    source_id=ability.source_id,
                    target_id=target.object_id,
                    stack_object_id=ability.object_id,
                )
                delivered = True
            else:
                self.log(
                    "mutagen_counter_failed_closed",
                    source_id=ability.source_id,
                    target_id=ability.target_ids[0] if ability.target_ids else None,
                )
        elif ability.program.effect_kind is ActivatedEffectKind.COUNTER_TARGET_SPELL:
            target = (
                self._objects.get(ability.target_ids[0]) if len(ability.target_ids) == 1 else None
            )
            legal = self._is_legal_counter_target(target, ability.controller)
            if legal:
                assert isinstance(target, StackObject)
                target_card = self.move_object(target, "graveyard", reason="spell_countered")
                self.log(
                    "spell_countered",
                    stack_object_id=ability.object_id,
                    ability_source_id=ability.source_id,
                    target_spell_id=target.object_id,
                    target_object_id=target.target_id,
                    target_card=target.card.name,
                    controller=ability.controller,
                    oracle_fragment=ability.oracle_fragment,
                    target_relationship="targets_artifact_or_creature_you_control",
                    countered_object_id=target_card.object_id,
                )
                delivered = True
            else:
                self.log(
                    "activated_ability_resolved_no_effect",
                    stack_object_id=ability.object_id,
                    source_id=ability.source_id,
                    target_spell_id=(ability.target_ids[0] if ability.target_ids else None),
                    reason="counter_target_illegal_at_resolution",
                )
        elif (
            ability.program.effect_kind is ActivatedEffectKind.GRANT_SELF_FIRST_STRIKE_UNTIL_EOT
            and source_permanent is not None
        ):
            source_permanent.temporary_keyword_effects.append(
                TemporaryKeywordEffect(
                    StrikeKeyword.FIRST_STRIKE,
                    "until_end_of_turn",
                    ability.source_id,
                    ability.oracle_fragment,
                    timestamp=self._effect_timestamp(),
                )
            )
            delivered = True
            self.log(
                "temporary_keyword_granted",
                source_id=ability.source_id,
                target_id=source_permanent.object_id,
                keyword=StrikeKeyword.FIRST_STRIKE.value,
                duration="until_end_of_turn",
                oracle_fragment=ability.oracle_fragment,
            )
        elif (
            ability.program.effect_kind
            is ActivatedEffectKind.RETURN_ANOTHER_CREATURE_YOU_CONTROL_TO_OWNERS_HAND
        ):
            target = self._objects.get(ability.target_ids[0])
            if (
                isinstance(target, Permanent)
                and self.is_authoritative(target, "battlefield")
                and target.object_id != ability.source_id
                and target.controller == ability.controller
                and target.card.is_creature
            ):
                replacement = self.move_object(
                    target, "hand", reason="activated_return_to_owners_hand"
                )
                delivered = True
                self.log(
                    "target_returned_to_hand",
                    stack_object_id=ability.object_id,
                    source_id=ability.source_id,
                    target_id=target.object_id,
                    destination_object_id=replacement.object_id,
                    owner=self.players[target.owner].name,
                )
            else:
                self.log(
                    "activated_ability_resolved_no_effect",
                    stack_object_id=ability.object_id,
                    source_id=ability.source_id,
                    reason="target_illegal_at_resolution",
                )
        elif ability.program.effect_kind is ActivatedEffectKind.ATTACH_EQUIPMENT:
            target = self._objects.get(ability.target_ids[0]) if ability.target_ids else None
            legal = (
                isinstance(source_permanent, Permanent)
                and self.is_authoritative(source_permanent, "battlefield")
                and "Equipment" in source_permanent.type_line
                and isinstance(target, Permanent)
                and self.is_authoritative(target, "battlefield")
                and target.controller == ability.controller
                and target.card.is_creature
            )
            if legal:
                source_permanent.attached_to = target.object_id
                delivered = True
                self.log(
                    "equipment_attached",
                    stack_object_id=ability.object_id,
                    source_id=source_permanent.object_id,
                    card=source_permanent.card.name,
                    target_id=target.object_id,
                    player=self.players[ability.controller].name,
                )
            else:
                self.log(
                    "equipment_attach_failed_closed",
                    stack_object_id=ability.object_id,
                    source_id=ability.source_id,
                    target_id=ability.target_ids[0] if ability.target_ids else None,
                )
        elif ability.program.effect_kind is ActivatedEffectKind.GAIN_THREE_LIFE:
            food_life_before = self.players[ability.controller].life
            self.gain_life(
                ability.controller,
                3,
                source_card=ability.source_card.name,
                oracle_fragment=ability.oracle_fragment,
                defer_trigger_delivery=True,
            )
            food_life_after = self.players[ability.controller].life
            delivered = True
        elif ability.program.effect_kind is ActivatedEffectKind.ADVANCE_CLASS_LEVEL:
            pass
        elif ability.program.effect_kind is ActivatedEffectKind.RETURN_SELF_FROM_GRAVEYARD_TAPPED:
            self.log(
                "activated_ability_resolved_no_effect",
                stack_object_id=ability.object_id,
                source_id=ability.source_id,
                reason="source_no_longer_in_graveyard",
            )
        else:
            self.log(
                "activated_ability_resolved_no_effect",
                stack_object_id=ability.object_id,
                source_id=ability.source_id,
                reason="source_not_on_battlefield",
            )
        for index, evidence in enumerate(self.activation_evidence):
            if evidence.stack_object_id == ability.object_id:
                self.activation_evidence[index] = replace(evidence, resolved=True)
                break
        if ability.program.effect_kind is ActivatedEffectKind.GAIN_THREE_LIFE:
            for index, evidence in enumerate(self.food_activation_evidence):
                if evidence.stack_object_id == ability.object_id:
                    self.food_activation_evidence[index] = replace(
                        evidence,
                        resolved=True,
                        life_before=food_life_before,
                        life_after=food_life_after,
                        amount_gained=(
                            food_life_after - food_life_before
                            if food_life_before is not None and food_life_after is not None
                            else None
                        ),
                    )
                    break
        self.log(
            "activated_ability_resolved",
            stack_object_id=ability.object_id,
            source_id=ability.source_id,
            card=ability.source_card.name,
            controller=self.players[ability.controller].name,
            delivered=delivered,
        )
        if ability.program.effect_kind in {
            ActivatedEffectKind.GAIN_THREE_LIFE,
            ActivatedEffectKind.ADVANCE_CLASS_LEVEL,
        }:
            self._put_pending_triggers_on_stack()

    def _validate_food_activation_linkage(self, ability: ActivatedAbilityObject) -> None:
        """Authenticate one canonical Food stack object from immutable payment evidence."""
        activations = [
            item for item in self.activation_evidence if item.stack_object_id == ability.object_id
        ]
        foods = [
            item
            for item in self.food_activation_evidence
            if item.stack_object_id == ability.object_id
        ]
        if len(activations) != 1 or len(foods) != 1:
            raise AssertionError("Food stack object lacks unique activation provenance")
        activation = activations[0]
        food = foods[0]
        sacrificed = self._objects.get(food.sacrificed_destination_id)
        if (
            activation.resolved != food.resolved
            or ability.source_id != activation.source_id
            or ability.source_id != food.source_id
            or ability.controller != activation.controller
            or ability.controller != food.controller
            or ability.oracle_fragment != activation.oracle_fragment
            or ability.oracle_fragment != food.oracle_fragment
            or ability.mana_source_ids != activation.mana_source_ids
            or ability.mana_source_ids != food.mana_source_ids
            or ability.tap_source != activation.tap_source
            or ability.tap_source != food.tap_paid
            or not ability.sacrifice_source
            or not food.sacrifice_paid
            or ability.sacrificed_destination_id != food.sacrificed_destination_id
            or ability.source_card.name != food.source_name
            or ability.source_card.type_line != food.source_type_line
            or not isinstance(sacrificed, CardObject)
            or sacrificed.card != ability.source_card
            or sacrificed.owner != food.source_owner
            or sacrificed.is_token != food.source_was_token
            or ability.program.effect_kind is not ActivatedEffectKind.GAIN_THREE_LIFE
        ):
            raise AssertionError("Food stack object disagrees with activation provenance")

    def payment_plan(
        self,
        player_index: int,
        card: CardObject,
        *,
        allow_graveyard: bool = False,
        allow_exile: bool = False,
    ) -> PaymentPlan | None:
        source_zone = "graveyard" if allow_graveyard else ("exile" if allow_exile else "hand")
        if not self.is_authoritative(card, source_zone) or card.owner != player_index:
            return None
        requirement = self.mana_requirement(card)
        if requirement is None:
            return None
        card_types = self._card_types_from_type_line(card.card.type_line)
        spending_context = (
            ManaSpendingContext.ARTIFACT_SPELL
            if "Artifact" in card_types
            else ManaSpendingContext.NONARTIFACT_SPELL
        )
        pool = self.floating_mana.snapshot(player_index, spending_context)
        available = [
            p for p in self.players[player_index].battlefield if p.card.is_land and not p.tapped
        ]
        selected = self._select_mana_sources(requirement, available, pool)
        if selected is None:
            return None
        floating, chosen = selected
        mana_payment = None
        if floating:
            floating_requirements: dict[str, int] = {}
            for color in floating:
                floating_requirements[color] = floating_requirements.get(color, 0) + 1
            mana_payment = self.floating_mana.plan_payment(
                player_index,
                floating_requirements,
                card.object_id,
                spending_context,
            )
            if mana_payment is None:
                return None
        return PaymentPlan(
            player_index,
            card.object_id,
            requirement,
            tuple(p.object_id for p in chosen),
            tuple(floating),
            mana_payment,
        )

    def can_afford(self, player_index: int, card: CardFact | CardObject) -> bool:
        if isinstance(card, CardObject):
            return self.payment_plan(player_index, card) is not None
        requirement = self.mana_requirement(card)
        if requirement is None:
            return False
        available = [
            permanent
            for permanent in self.players[player_index].battlefield
            if permanent.card.is_land and not permanent.tapped
        ]
        return self._select_mana_sources(requirement, available) is not None

    def _commit_announcement_payment(
        self,
        card: CardObject,
        plan: PaymentPlan,
        *,
        cast_kind: CastKind,
        target_id: str | None,
        cast_from_graveyard: bool = False,
        finality_on_entry: bool = False,
        cast_from_raphael: bool = False,
    ) -> StackObject:
        """Atomically pay a revalidated plan and move the represented card Hand -> Stack."""
        if plan != self.payment_plan(
            plan.player_index,
            card,
            allow_graveyard=cast_from_graveyard,
            allow_exile=cast_from_raphael,
        ):
            raise ValueError("payment plan is no longer legal")
        if plan.mana_payment is not None:
            self.floating_mana.validate_payment(plan.player_index, plan.mana_payment)
        elif plan.floating_colors:
            raise ValueError("floating mana is missing exact production allocations")
        sources: list[Permanent] = []
        for object_id in plan.source_ids:
            source = self._objects.get(object_id)
            if not isinstance(source, Permanent) or not self.is_authoritative(
                source, "battlefield"
            ):
                raise ValueError("payment source is not authoritative")
            sources.append(source)
        previous_tapped = tuple(source.tapped for source in sources)
        original_zone = card.zone
        original_container = self._authoritative_container(card)
        original_index = next(index for index, obj in enumerate(original_container) if obj is card)
        starting_object_number = self._next_object_number
        starting_event_count = len(self.events)
        try:
            for source in sources:
                source.tapped = True
            spell = self.move_object(
                card,
                "stack",
                controller=plan.player_index,
                cast_kind=cast_kind,
                target_id=target_id,
                cast_from_graveyard=cast_from_graveyard,
                finality_on_entry=finality_on_entry,
                cast_from_raphael=cast_from_raphael,
                reason="spell_cast_from_graveyard" if cast_from_graveyard else "spell_cast",
            )
        except Exception:
            for source, tapped in zip(sources, previous_tapped, strict=True):
                source.tapped = tapped
            raise
        assert isinstance(spell, StackObject)
        try:
            allocations = (
                ()
                if plan.mana_payment is None
                else self.floating_mana.commit_payment(plan.player_index, plan.mana_payment)
            )
        except Exception:
            # The zone move has already committed. A rejected mana payment must
            # not leave a paid-looking spell, tapped land, or zone-change log.
            # The ledger validates the exact plan before recording consumption.
            self.stack.remove(spell)
            self._objects.pop(spell.object_id, None)
            original_container.insert(original_index, card)
            card.zone = original_zone
            self._next_object_number = starting_object_number
            del self.events[starting_event_count:]
            for source, tapped in zip(sources, previous_tapped, strict=True):
                source.tapped = tapped
            raise
        cast_event = self._record_spell_cast_event(spell)
        spending_context = (
            ManaSpendingContext.ARTIFACT_SPELL
            if "Artifact" in self._card_types_from_type_line(card.card.type_line)
            else ManaSpendingContext.NONARTIFACT_SPELL
        )
        self.spell_payment_evidence.append(
            SpellPaymentEvidence(
                card.object_id,
                card.object_id,
                spell.object_id,
                cast_event.event_id,
                plan.player_index,
                card.card.oracle_id,
                card.card.type_line,
                spending_context,
                plan.requirement,
                plan.source_ids,
                allocations,
            )
        )
        self.log(
            "cost_paid",
            player=self.players[plan.player_index].name,
            card=card.name,
            generic=plan.requirement.generic,
            colored=list(plan.requirement.colored),
            source_ids=list(plan.source_ids),
            payment_id=card.object_id,
            spell_object_id=spell.object_id,
            spell_event_id=cast_event.event_id,
            spending_context=spending_context.value,
            mana_allocations=[
                {
                    "production_event_id": item.production_event_id,
                    "color": item.color,
                    "quantity": item.quantity,
                }
                for item in allocations
            ],
        )
        return spell

    def _record_spell_cast_event(self, spell: StackObject) -> RulesEvent:
        """Record the actual cast at its authoritative Hand-to-Stack boundary."""
        if not self.is_authoritative(spell, "stack"):
            raise ValueError("spell cast evidence requires an authoritative stack object")
        event = self._new_rules_event(
            RulesEventKind.SPELL_CAST,
            spell.controller,
            (spell.object_id,),
            source_id=spell.object_id,
            card_oracle_id=spell.card.oracle_id,
            card_type_line=spell.card.type_line,
        )
        self._process_artifact_spell_cast_triggers(event)
        return event

    def _process_artifact_spell_cast_triggers(self, event: RulesEvent) -> None:
        """Deliver supported artifact-cast token abilities from authenticated casts."""
        self._authenticate_original_rules_event(event)
        if (
            event.kind is not RulesEventKind.SPELL_CAST
            or event.player_index not in {0, 1}
            or event.card_type_line is None
            or "Artifact" not in self._card_types_from_type_line(event.card_type_line)
            or event.source_id is None
            or event.subject_ids != (event.source_id,)
        ):
            return
        spell = self._objects.get(event.source_id)
        if not isinstance(spell, StackObject) or spell.card.oracle_id != event.card_oracle_id:
            raise ValueError("artifact cast event lost its original spell object")
        for source in tuple(self.players[event.player_index].battlefield):
            if not self.is_authoritative(source, "battlefield"):
                continue
            for fragment in self.interpreter.fragments(source.rules_card):
                if self.interpreter.ARTIFACT_CAST_TOKEN_TRIGGER.fullmatch(fragment) is None:
                    continue
                coverage = self.interpreter.token_semantic_coverage(source.card, fragment)
                if coverage is None or not coverage.fully_supported:
                    continue
                self._enqueue_trigger(event, source, fragment, TriggerEffect.CREATE_TOKEN)
        self._put_pending_triggers_on_stack({TriggerEffect.CREATE_TOKEN})

    def _commit_sneak_announcement(
        self, card: CardObject, attacker: Permanent, plan: SneakPaymentPlan
    ) -> StackObject:
        """Atomically pay fixed Sneak mana plus the authoritative return cost."""
        if plan != self.sneak_payment_plan(plan.player_index, card, attacker):
            raise ValueError("Sneak payment plan is no longer legal")
        sources: list[Permanent] = []
        for object_id in plan.mana_source_ids:
            source = self._objects.get(object_id)
            if (
                not isinstance(source, Permanent)
                or not self.is_authoritative(source, "battlefield")
                or source.tapped
                or not source.card.is_land
            ):
                raise ValueError("Sneak mana source is not authoritative")
            sources.append(source)
        if len({source.object_id for source in sources}) != len(sources):
            raise ValueError("Sneak payment cannot reuse a mana source")

        # Construct both new zone incarnations before mutating any authoritative container.
        returned = CardObject(
            self._allocate_object_id(),
            attacker.card,
            attacker.owner,
            attacker.owner,
            "hand",
            is_token=attacker.is_token,
        )
        spell = StackObject(
            self._allocate_object_id(),
            card.card,
            card.owner,
            plan.player_index,
            self.interpreter.cast_program(card.card).kind,
            sneak_returned_attacker_id=attacker.object_id,
            sneak_returned_hand_id=returned.object_id,
            sneak_defending_player=plan.defending_player,
            sneak_oracle_fragment=plan.oracle_fragment,
            sneak_mana_source_ids=plan.mana_source_ids,
        )

        battlefield = self.players[attacker.controller].battlefield
        hand = self.players[card.owner].hand
        if not self._identity_contains(battlefield, attacker) or not self._identity_contains(
            hand, card
        ):
            raise ValueError("Sneak source zones changed before commitment")
        attacker_index = next(i for i, value in enumerate(battlefield) if value is attacker)
        card_index = next(i for i, value in enumerate(hand) if value is card)
        for source in sources:
            source.tapped = True
        battlefield.pop(attacker_index)
        hand.pop(card_index)
        self.players[attacker.owner].hand.append(returned)
        self.stack.append(spell)
        attacker.zone = "former"
        card.zone = "former"
        self._register(returned)
        self._register(spell)
        self._record_spell_cast_event(spell)
        self._combat_attackers = tuple(
            object_id for object_id in self._combat_attackers if object_id != attacker.object_id
        )
        self._combat_blocks = tuple(
            pair for pair in self._combat_blocks if pair[0] != attacker.object_id
        )
        self.refresh_static_pt_modifiers()

        self.log(
            "zone_changed",
            card=attacker.card.name,
            owner=self.players[attacker.owner].name,
            source_object_id=attacker.object_id,
            destination_object_id=returned.object_id,
            source_zone="battlefield",
            destination_zone="hand",
            reason="sneak_return_cost",
        )
        self.log(
            "zone_changed",
            card=card.card.name,
            owner=self.players[card.owner].name,
            source_object_id=card.object_id,
            destination_object_id=spell.object_id,
            source_zone="hand",
            destination_zone="stack",
            reason="sneak_spell_cast",
        )
        self.log(
            "sneak_cost_paid",
            player=self.players[plan.player_index].name,
            card=card.card.name,
            mana_source_ids=list(plan.mana_source_ids),
            returned_attacker_id=attacker.object_id,
            returned_hand_id=returned.object_id,
        )
        self.log(
            "sneak_announced",
            player=self.players[plan.player_index].name,
            card=spell.name,
            hand_object_id=card.object_id,
            stack_object_id=spell.object_id,
            oracle_fragment=plan.oracle_fragment,
        )
        self.check_state_based_actions()
        self._begin_priority_window()
        assert self.priority_state is not None
        self.sneak_evidence.append(
            SneakEvidence(
                card.card.name,
                card.object_id,
                plan.player_index,
                self.turn,
                self.step.value,
                plan.oracle_fragment,
                plan.requirement,
                plan.mana_source_ids,
                attacker.object_id,
                returned.object_id,
                plan.defending_player,
                spell.object_id,
                self.priority_state.epoch,
            )
        )
        return spell

    def cast(
        self,
        player_index: int,
        card: CardObject,
        target: Permanent | None = None,
        *,
        cast_from_graveyard: bool = False,
    ) -> bool:
        """Compatibility action: announce a represented spell, then resolve it immediately.

        Immediate resolution is an explicit temporary boundary until a priority controller owns
        pass sequencing. Every represented spell still traverses the authoritative stack lifecycle.
        """
        spell = self.announce_spell(
            player_index, card, target, cast_from_graveyard=cast_from_graveyard
        )
        if spell is None:
            return False
        self.resolve_top_of_stack()
        return True

    def announce_spell(
        self,
        player_index: int,
        card: CardObject,
        target: Permanent | None = None,
        *,
        cast_from_graveyard: bool = False,
        cast_from_exile: bool = False,
    ) -> StackObject | None:
        """Validate announcement, pay represented mana, and atomically move Hand -> Stack."""
        player = self.players[player_index]
        flash_priority = (
            self.priority_state is not None
            and not self.priority_state.resolution_pending
            and self.priority_state.player_index == player_index
            and self.interpreter.aura_program(card.card) is not None
            and "Flash" in self.interpreter.fragments(card.card)
        )
        if (
            (
                not flash_priority
                and (
                    player_index != self.active_player
                    or self.step not in {TurnStep.PRECOMBAT_MAIN, TurnStep.POSTCOMBAT_MAIN}
                    or (
                        (self.priority_state is not None or self.stack)
                        and self.interpreter.aura_program(card.card) is not None
                    )
                )
            )
            or not (
                self.is_authoritative(card, "graveyard")
                if cast_from_graveyard
                else (
                    self.is_authoritative(card, "exile")
                    if cast_from_exile
                    else self.is_authoritative(card, "hand")
                )
            )
            or card.owner != player_index
        ):
            return None
        permission = None
        if cast_from_exile and self._raphael_permission_for(player_index, card) is None:
            return None
        if cast_from_graveyard:
            permission = next(
                (
                    self._graveyard_cast_permission(source)
                    for source in player.battlefield
                    if self._graveyard_cast_permission(source) is not None
                ),
                None,
            )
            if (
                permission is None
                or not card.card.is_creature
                or not self._graveyard_card_qualifies(card.card, permission[0])
            ):
                return None
        program = self.interpreter.cast_program(card.card)
        target_id: str | None = None
        if program.kind is CastKind.AURA:
            if not self.legal_aura_target(card.card, target, player_index):
                return None
            target_id = target.object_id
        elif program.kind in {CastKind.DAMAGE_3_OPPOSING_CREATURE, CastKind.DEAL_DAMAGE}:
            if (
                target is None
                or not self.is_authoritative(target, "battlefield")
                or target.controller == player_index
            ):
                self.log(
                    "dead_interaction", player=player.name, card=card.name, reason="no_legal_target"
                )
                return None
            target_id = target.object_id
        elif program.kind is CastKind.OOZE_SPILL:
            if (
                target is None
                or not isinstance(target, StackObject)
                or not self._is_legal_ooze_target(target, player_index)
            ):
                return None
            target_id = target.object_id
        elif program.kind is CastKind.DESTROY_ARTIFACT_ENCHANTMENT_OR_POWER_4_CREATURE:
            if (
                target is None
                or not self.is_authoritative(target, "battlefield")
                or not self._is_destroy_artifact_enchantment_or_power_4_creature_target(target)
            ):
                self.log(
                    "dead_interaction", player=player.name, card=card.name, reason="no_legal_target"
                )
                return None
            target_id = target.object_id
        elif program.kind is CastKind.UNSUPPORTED:
            fragments = [line.strip() for line in card.oracle_text.splitlines() if line.strip()]
            for fragment in fragments or [card.type_line]:
                self.unsupported(
                    card.card,
                    "spell_or_permanent_semantics_not_implemented",
                    player_index=player_index,
                    oracle_fragment=fragment,
                )
            return None

        requirement = self.mana_requirement(card)
        if requirement is None:
            self.unsupported(
                card.card,
                "mana_cost_not_implemented",
                player_index=player_index,
                oracle_fragment=card.mana_cost or "zero mana cost",
            )
            return None
        plan = self.payment_plan(
            player_index, card, allow_graveyard=cast_from_graveyard, allow_exile=cast_from_exile
        )
        if plan is None:
            return None
        spell = self._commit_announcement_payment(
            card,
            plan,
            cast_kind=program.kind,
            target_id=target_id,
            cast_from_graveyard=cast_from_graveyard,
            finality_on_entry=cast_from_graveyard,
            cast_from_raphael=cast_from_exile,
        )
        self.log(
            "spell_cast",
            player=player.name,
            card=spell.name,
            stack_object_id=spell.object_id,
            target_id=target_id,
        )
        return spell

    def resolve_top_of_stack(self) -> CardObject | Permanent | None:
        """Resolve the authoritative top spell or triggered ability."""
        if self.terminal:
            raise ValueError("terminal game cannot resolve the stack")
        if not self.stack:
            raise ValueError("cannot resolve an empty stack")
        spell = self.stack[-1]
        stack_object_id = spell.object_id
        if not self.is_authoritative(spell, "stack"):
            raise ValueError("top stack object is not authoritative")
        if isinstance(spell, TriggeredAbilityObject):
            if spell.effect in {
                TriggerEffect.LTB_MUTAGEN,
                TriggerEffect.PARAMECIA_EXILE_CHOICE,
                TriggerEffect.PARAMECIA_REFLEXIVE_RETURN,
                TriggerEffect.RAPHAEL_ALLIANCE_EXILE,
                TriggerEffect.RAPHAEL_ATTACK_PLAY,
                TriggerEffect.ETB_VIGILANTE,
                TriggerEffect.VIGILANTE_DISCARD,
                TriggerEffect.ETB_KRANG_REFILL,
                TriggerEffect.ETB_MILL_THREE,
                TriggerEffect.ETB_JURY_RIG,
                TriggerEffect.ETB_FOOD_SEARCH,
                TriggerEffect.ETB_DRAW_DISCARD,
                TriggerEffect.COMBAT_DAMAGE_DRAW_DISCARD,
                TriggerEffect.ETB_MILL_DRAW_DISCARD,
                TriggerEffect.CLASS_LEVEL_TWO_RECOVERY,
                TriggerEffect.DISCARD_DRAW,
                TriggerEffect.DIES_DRAW,
                TriggerEffect.SNEAK_ETB_CONDITION,
                TriggerEffect.ETB_DRAIN_GAIN_SCRY,
                TriggerEffect.ETB_SELF_LIFE_GAIN,
                TriggerEffect.PERMANENT_LEFT_SELF_COUNTER,
                TriggerEffect.ETB_ARTIFACT_DRAW,
                TriggerEffect.ETB_TAP_STUN,
                TriggerEffect.DEAL_DAMAGE,
                TriggerEffect.APRIL_END_STEP_DRAW,
            } and (
                not self._priority_resolution_in_progress
                and (self.priority_state is None or not self.priority_state.resolution_pending)
            ):
                raise ValueError(
                    "represented triggered ability cannot resolve before all players pass"
                )
            if (
                spell.effect is TriggerEffect.CREATE_TOKEN
                and spell.event.kind is RulesEventKind.SPELL_CAST
                and not self._priority_resolution_in_progress
                and (self.priority_state is None or not self.priority_state.resolution_pending)
            ):
                raise ValueError("artifact-cast token trigger requires Priority resolution")
            self._resolve_triggered_ability(spell)
            return None
        if isinstance(spell, ActivatedAbilityObject):
            if not self._priority_resolution_in_progress and (
                self.priority_state is None or not self.priority_state.resolution_pending
            ):
                raise ValueError("activated ability cannot resolve before all players pass")
            self._resolve_activated_ability(spell)
            return None
        player = self.players[spell.controller]
        target = self._objects.get(spell.target_id or "")
        sneak_cast = spell.sneak_returned_attacker_id is not None
        if sneak_cast and (
            not self._priority_resolution_in_progress
            and (self.priority_state is None or not self.priority_state.resolution_pending)
        ):
            raise ValueError("Sneak spell cannot resolve before all players pass")

        if spell.cast_kind is CastKind.AURA and not self.legal_aura_target(
            spell.card, target, spell.controller
        ):
            resolved = self.move_object(spell, "graveyard", reason="aura_all_targets_illegal")
            self.log(
                "aura_failed",
                card=spell.name,
                source_id=stack_object_id,
                target_id=spell.target_id,
                reason="all_targets_illegal",
            )
            return resolved
        if spell.cast_kind in {CastKind.CREATURE, CastKind.PERMANENT, CastKind.AURA}:
            permanent = self.move_object(
                spell,
                "battlefield",
                controller=spell.controller,
                summoning_sick=True,
                reason=(
                    "sneak_creature_resolved"
                    if sneak_cast
                    else (
                        "creature_resolved"
                        if spell.cast_kind is CastKind.CREATURE
                        else "permanent_resolved"
                    )
                ),
            )
            assert isinstance(permanent, Permanent)
            if spell.cast_kind is CastKind.AURA:
                self.attach_aura(permanent, target)
                self.log(
                    "aura_resolved",
                    card=spell.name,
                    stack_object_id=stack_object_id,
                    source_id=permanent.object_id,
                    target_id=target.object_id,
                    target=target.card.name,
                    controller=spell.controller,
                    power=target.power,
                    toughness=target.toughness,
                    oracle_fragment=self.interpreter.aura_program(spell.card).oracle_fragment,
                )
            if spell.finality_on_entry:
                permanent.counters["finality"] = permanent.counters.get("finality", 0) + 1
                self.log(
                    "finality_counter_placed",
                    source_id=spell.object_id,
                    target_id=permanent.object_id,
                    card=permanent.card.name,
                    counter_type="finality",
                    total=permanent.counters["finality"],
                )
            if sneak_cast:
                permanent.tapped = True
                self._combat_attackers = self._combat_attackers + (permanent.object_id,)
                self.log(
                    "sneak_creature_resolved",
                    player=player.name,
                    card=spell.name,
                    stack_object_id=stack_object_id,
                    permanent_object_id=permanent.object_id,
                    defending_player=spell.sneak_defending_player,
                    tapped=True,
                    attacking=True,
                )
                for index, evidence in enumerate(self.sneak_evidence):
                    if evidence.stack_object_id == stack_object_id:
                        self.sneak_evidence[index] = SneakEvidence(
                            evidence.card_name,
                            evidence.hand_object_id,
                            evidence.controller,
                            evidence.turn,
                            evidence.step,
                            evidence.oracle_fragment,
                            evidence.mana_requirement,
                            evidence.mana_source_ids,
                            evidence.returned_attacker_id,
                            evidence.returned_hand_id,
                            evidence.defending_player,
                            evidence.stack_object_id,
                            evidence.priority_epoch,
                            permanent.object_id,
                            True,
                            True,
                        )
                        break
            else:
                self.log(
                    "creature_resolved"
                    if spell.cast_kind is CastKind.CREATURE
                    else "permanent_resolved",
                    player=player.name,
                    card=spell.name,
                )
            self.refresh_static_pt_modifiers()
            self._process_creatures_entered_triggers(
                (permanent,),
                source_id=stack_object_id if sneak_cast else None,
                defer_triggers=sneak_cast,
                after_event=lambda source, _event: self.report_unsupported_abilities(
                    spell.controller, spell.card, source=source
                ),
            )
            if not sneak_cast:
                self.check_state_based_actions()
            return permanent

        legal_target = spell.cast_kind is CastKind.DRAW_CARDS or (
            isinstance(target, Permanent) and self.is_authoritative(target, "battlefield")
        )
        if spell.cast_kind in {CastKind.DAMAGE_3_OPPOSING_CREATURE, CastKind.DEAL_DAMAGE}:
            legal_target = legal_target and target.controller != spell.controller
        elif spell.cast_kind is CastKind.OOZE_SPILL:
            legal_target = self._is_legal_ooze_target(target, spell.controller)
        elif spell.cast_kind is CastKind.DESTROY_ARTIFACT_ENCHANTMENT_OR_POWER_4_CREATURE:
            legal_target = (
                legal_target
                and isinstance(target, Permanent)
                and self._is_destroy_artifact_enchantment_or_power_4_creature_target(target)
            )
        if not legal_target:
            resolved_card = self.move_object(spell, "graveyard", reason="spell_resolved")
            assert isinstance(resolved_card, CardObject)
            self.log(
                "spell_resolved_no_effect",
                event_id=f"spell:{stack_object_id}:resolved",
                player=player.name,
                card=spell.name,
                source_id=resolved_card.object_id,
                oracle_fragment=spell.card.oracle_text,
                target_source_id=spell.target_id,
                reason="all_targets_illegal",
            )
            return resolved_card
        if spell.cast_kind not in {CastKind.OOZE_SPILL, CastKind.DRAW_CARDS}:
            assert isinstance(target, Permanent)
        filter_plan = None
        filter_semantics = None
        if spell.cast_kind is CastKind.OOZE_SPILL:
            assert isinstance(target, StackObject)
            countered = self.move_object(target, "graveyard", reason="ooze_spill_countered")
            self.log(
                "spell_countered",
                stack_object_id=spell.object_id,
                target_spell_id=target.object_id,
                target_object_id=target.target_id,
                target_card=target.card.name,
                controller=spell.controller,
                oracle_fragment=spell.card.oracle_text,
                target_relationship="counter_target_spell",
                countered_object_id=countered.object_id,
            )
            mutagen = self.interpreter.PREDEFINED_TOKENS["mutagen"]
            program = TokenCreationProgram(mutagen, 1)
            created = self.create_tokens(
                spell.controller,
                program,
                source_card=spell.card.name,
                oracle_fragment=spell.card.oracle_text,
                source_id=spell.object_id,
            )
            self.log(
                "ooze_spill_resolved",
                stack_object_id=spell.object_id,
                target_spell_id=target.object_id,
                countered_object_id=countered.object_id,
                mutagen_token_id=created[0].object_id,
            )
        elif spell.cast_kind is CastKind.DRAW_CARDS:
            draw_semantics = next(
                (
                    self.interpreter.draw_cards_semantic_coverage(spell.card, fragment)
                    for fragment in self.interpreter.fragments(spell.card)
                    if self.interpreter.draw_cards_semantic_coverage(spell.card, fragment)
                    is not None
                ),
                None,
            )
            if draw_semantics is None or not draw_semantics.coverage.fully_supported:
                raise AssertionError("stacked draw spell no longer has executable semantics")
            draw_succeeded = self.draw(player, draw_semantics.program.quantity)
            self.log(
                "draw_spell_resolved",
                stack_object_id=spell.object_id,
                player=player.name,
                card=spell.name,
                quantity=draw_semantics.program.quantity,
                draw_succeeded=draw_succeeded,
            )
        elif spell.cast_kind in {CastKind.DAMAGE_3_OPPOSING_CREATURE, CastKind.DEAL_DAMAGE}:
            semantics = self.interpreter.damage_semantic_coverage(
                spell.card, spell.card.oracle_text
            )
            if semantics is None or not semantics.coverage.payload_executable:
                raise AssertionError("stacked damage spell no longer has executable semantics")
            assert semantics.program.amount is not None
            filter_semantics = self.interpreter.hand_bottom_draw_semantic_coverage(
                spell.card, spell.card.oracle_text
            )
            filter_executable = (
                filter_semantics is not None and filter_semantics.coverage.fully_supported
            )
            self.deal_damage(
                DamageTransaction(
                    spell.controller,
                    spell,
                    DamageTargetKind.CREATURE,
                    semantics.program.amount,
                    spell.card.oracle_text,
                    target=target,
                ),
                defer_post_damage=filter_executable,
            )
            if filter_executable:
                assert filter_semantics is not None
                filter_plan = self.choose_hand_bottom_draw(
                    spell.controller, filter_semantics.program
                )
                self.commit_hand_bottom_draw(
                    spell.controller,
                    filter_semantics.program,
                    filter_plan,
                    source_id=spell.object_id,
                    oracle_fragment=spell.card.oracle_text,
                )
        elif spell.cast_kind is CastKind.DESTROY_ARTIFACT_ENCHANTMENT_OR_POWER_4_CREATURE:
            self.destroy(target)
        resolved_card = self.move_object(spell, "graveyard", reason="spell_resolved")
        assert isinstance(resolved_card, CardObject)
        self.report_unsupported_abilities(spell.controller, spell.card, source=resolved_card)
        self._witness_resolved_unsupported_instructions(resolved_card)
        self.log(
            "spell_resolved",
            event_id=f"spell:{stack_object_id}:resolved",
            player=player.name,
            card=spell.name,
            source_id=resolved_card.object_id,
            oracle_fragment=spell.card.oracle_text,
            target=(target.card.name if isinstance(target, Permanent) else None),
            target_source_id=(target.object_id if isinstance(target, Permanent) else None),
        )
        if filter_plan is not None:
            self.check_state_based_actions()
            self.check_life()
            self._put_pending_triggers_on_stack()
            self._drain_triggered_abilities()
        return resolved_card

    @staticmethod
    def _is_destroy_artifact_enchantment_or_power_4_creature_target(
        target: Permanent,
    ) -> bool:
        """Evaluate the bounded target predicate from current battlefield characteristics."""
        card_types = set(target.type_line.split(" — ", 1)[0].split())
        return (
            "Artifact" in card_types
            or "Enchantment" in card_types
            or ("Creature" in card_types and target.power >= 4)
        )

    def legal_attackers(self, player_index: int) -> list[Permanent]:
        return [
            p
            for p in self.players[player_index].battlefield
            if p.is_creature
            and not p.tapped
            and (
                not p.summoning_sick
                or self._has_keyword(p, "Haste")
                or self.has_temporary_keyword(p, TemporaryKeyword.HASTE)
            )
            and self.attacking_restriction(p) is None
        ]

    def attacking_restriction(self, attacker: Permanent) -> tuple[str, str] | None:
        """Return the first Oracle-derived restriction that makes an attack illegal."""
        if attacker.aura_attack_restrictions:
            return attacker.aura_attack_restrictions[0][1], "aura_cant_attack"
        for fragment in self.interpreter.fragments(attacker.rules_card):
            if not self.interpreter.CANT_ATTACK_UNLESS_ANOTHER_ARTIFACT.fullmatch(fragment):
                continue
            has_other_artifact = any(
                permanent is not attacker
                and permanent.controller == attacker.controller
                and self.is_authoritative(permanent, "battlefield")
                and "Artifact" in permanent.card.type_line
                for permanent in self.players[attacker.controller].battlefield
            )
            if not has_other_artifact:
                return fragment, "attack_requires_another_controlled_artifact"
        return None

    def has_temporary_keyword(self, permanent: Permanent, keyword: TemporaryKeyword) -> bool:
        """Read a current bounded temporary keyword from authoritative incarnation state."""
        return self.is_authoritative(permanent, "battlefield") and any(
            effect.keyword is keyword for effect in permanent.active_temporary_keyword_effects
        )

    def blocking_restriction(
        self, attacker: Permanent, blocker: Permanent
    ) -> tuple[str, str] | None:
        """Return the first Oracle-derived restriction that makes this block illegal."""
        if self._has_flying(attacker) and not (
            self._has_flying(blocker) or self._has_reach(blocker)
        ):
            return "Flying", "flying_requires_flying_or_reach"
        for fragment in self.interpreter.fragments(attacker.rules_card):
            if self.interpreter.CANT_BE_BLOCKED_IF_ARTIFACT_ENTERED_THIS_TURN.fullmatch(
                fragment
            ) and any(
                turn == self.turn and controller == attacker.controller
                for turn, controller, _object_id in self._artifact_entries_this_turn
            ):
                return fragment, "artifact_entered_under_your_control_this_turn"
            match = self.interpreter.CANT_BE_BLOCKED_BY_POWER_OR_GREATER.fullmatch(fragment)
            if match and blocker.power >= int(match.group(1)):
                return fragment, "blocker_power_at_or_above_restriction"
            if (
                self.interpreter.CANT_BE_BLOCKED_BY_GREATER_POWER.fullmatch(fragment)
                and blocker.power > attacker.power
            ):
                return fragment, "blocker_power_greater_than_attacker"
        return None

    @staticmethod
    def _has_keyword(permanent: Permanent, keyword: str) -> bool:
        return keyword.casefold() in {value.casefold() for value in permanent.rules_card.keywords}

    def _has_flying(self, permanent: Permanent) -> bool:
        return self._has_keyword(permanent, "Flying") or any(
            effect.keyword is TemporaryKeyword.FLYING
            for effect in permanent.active_temporary_keyword_effects
        )

    def _has_reach(self, permanent: Permanent) -> bool:
        return self._has_keyword(permanent, "Reach") or any(
            effect.keyword is TemporaryKeyword.REACH
            for effect in permanent.active_temporary_keyword_effects
        )

    def _has_menace(self, attacker: Permanent) -> bool:
        return (
            "menace" in {keyword.casefold() for keyword in attacker.rules_card.keywords}
            or any(
                effect.keyword is TemporaryKeyword.MENACE
                for effect in attacker.active_temporary_keyword_effects
            )
            or any(
                fragment.casefold().startswith("menace")
                for fragment in self.interpreter.fragments(attacker.rules_card)
            )
        )

    def _valid_block_assignment(
        self,
        attackers: list[Permanent],
        assignment: tuple[tuple[str, str], ...],
        defender_index: int,
    ) -> bool:
        by_attacker: dict[str, list[str]] = {}
        for attacker_id, blocker_id in assignment:
            by_attacker.setdefault(attacker_id, []).append(blocker_id)
        if len({blocker_id for _, blocker_id in assignment}) != len(assignment):
            return False
        attacker_map = {attacker.object_id: attacker for attacker in attackers}
        if set(by_attacker) - set(attacker_map):
            return False
        for attacker in attackers:
            blocker_ids = by_attacker.get(attacker.object_id, [])
            if self._has_menace(attacker) and blocker_ids and len(blocker_ids) < 2:
                return False
            if blocker_ids and any(
                "can't be blocked by more than one creature" in fragment.casefold()
                for fragment in self.interpreter.fragments(attacker.rules_card)
            ):
                return False
            for blocker_id in blocker_ids:
                blocker = self._objects.get(blocker_id)
                if not isinstance(blocker, Permanent) or not self.can_block(
                    attacker, blocker, defender_index
                ):
                    return False
        return True

    def _witness_unsupported_block_context(self, attacker: Permanent, blocker: Permanent) -> None:
        """Record a Menace opportunity only for an authoritative blocker candidate."""
        if not (
            self.step is TurnStep.DECLARE_BLOCKERS
            and self.is_authoritative(attacker, "battlefield")
            and self.is_authoritative(blocker, "battlefield")
            and attacker.object_id in self._combat_attackers
        ):
            return
        for occurrence in self.semantic_occurrences:
            if occurrence.object_id == attacker.object_id and occurrence.oracle_fragment.startswith(
                "Menace "
            ):
                self._record_opportunity(
                    occurrence,
                    cause_kind="legal_block_context",
                    cause_id=(
                        f"block:{self.turn}:{self.step.value}:"
                        f"{attacker.object_id}:{blocker.object_id}"
                    ),
                    cause_subject_ids=(attacker.object_id, blocker.object_id),
                )

    def can_block(self, attacker: Permanent, blocker: Permanent, defender_index: int) -> bool:
        return (
            blocker.controller == defender_index
            and any(candidate is blocker for candidate in self.players[defender_index].battlefield)
            and blocker.is_creature
            and not blocker.tapped
            and self.blocking_restriction(attacker, blocker) is None
        )

    def generate_blocks(
        self,
        attackers: list[Permanent],
        defender_index: int,
        *,
        log_rejections: bool = True,
    ) -> dict[str, Permanent]:
        """Generate deterministic one-to-one blocks using the same legality as validation."""
        available = [
            permanent
            for permanent in self.players[defender_index].battlefield
            if permanent.is_creature and not permanent.tapped
        ]
        blocks: dict[str, Permanent] = {}
        for attacker in attackers:
            for blocker in available:
                self._witness_unsupported_block_context(attacker, blocker)
                restriction = self.blocking_restriction(attacker, blocker)
                if restriction is not None:
                    fragment, reason = restriction
                    if log_rejections:
                        self.log(
                            "block_candidate_rejected",
                            attacker=attacker.card.name,
                            blocker=blocker.card.name,
                            oracle_fragment=fragment,
                            reason=reason,
                            attacker_power=attacker.power,
                            blocker_power=blocker.power,
                        )
                    continue
                blocks[attacker.object_id] = blocker
                available.remove(blocker)
                break
        return blocks

    def combat(
        self,
        attackers: list[Permanent],
        blocks: dict[str, Permanent] | None = None,
        *,
        auto_assign_blockers: bool = False,
    ) -> None:
        """Compatibility adapter over the three authoritative combat actions."""
        if self.step is not TurnStep.DECLARE_ATTACKERS:
            raise ValueError("attackers can be declared only during declare attackers")
        attacker_ids = tuple(attacker.object_id for attacker in attackers)
        attack = next(
            (
                option
                for option in self.legal_attack_options(self.active_player)
                if option.attacker_ids == attacker_ids
                and all(self._objects.get(attacker.object_id) is attacker for attacker in attackers)
            ),
            None,
        )
        if attack is None:
            raise ValueError("illegal attacker")
        defender = 1 - self.active_player
        if not auto_assign_blockers:
            blocks = blocks or {}
            attacker_id_set = set(attacker_ids)
            if any(attacker_id not in attacker_id_set for attacker_id in blocks):
                raise ValueError("block assigned to a nonattacker")
            if len({blocker.object_id for blocker in blocks.values()}) != len(blocks):
                raise ValueError("illegal blocker")
            if any(
                not self.is_authoritative(blocker, "battlefield")
                or not self.can_block(
                    self._objects[attacker_id],
                    blocker,
                    defender,  # type: ignore[arg-type]
                )
                for attacker_id, blocker in blocks.items()
            ):
                raise ValueError("illegal blocker")
        self.execute_attack_action(attack)
        if auto_assign_blockers:
            if blocks is not None:
                raise ValueError("cannot provide blocks when auto-assigning blockers")
            block_options = self.legal_block_options(attack, defender)
            max_blocks = max(len(option.blocks) for option in block_options)
            block_option = max(
                (option for option in block_options if len(option.blocks) == max_blocks),
                key=lambda option: tuple(
                    -attack.attacker_ids.index(attacker_id) for attacker_id, _ in option.blocks
                ),
            )
        else:
            assert blocks is not None
            block_option = ActionOption(
                ActionKind.DECLARE_BLOCKERS,
                defender,
                blocks=tuple(
                    (attacker_id, blocker.object_id) for attacker_id, blocker in blocks.items()
                ),
            )
        self.execute_block_action(block_option)
        if self.step is TurnStep.DECLARE_BLOCKERS:
            self.execute_sneak_action(ActionOption(ActionKind.PASS, self.active_player))
        while self.step is TurnStep.COMBAT_DAMAGE:
            self.resolve_combat_damage()

    def end_turn(self) -> None:
        """Compatibility helper: follow legal transitions through cleanup."""
        if self.step in {TurnStep.SETUP, TurnStep.CLEANUP}:
            raise ValueError("end_turn is legal only during an active turn")
        while self.step is not TurnStep.POSTCOMBAT_MAIN:
            if self.step is TurnStep.COMBAT_DAMAGE:
                self.resolve_combat_damage()
            else:
                self.advance_step()
        self.advance_to(TurnStep.CLEANUP)

    def put_permanents_into_graveyard(
        self,
        permanents: tuple[Permanent, ...],
        *,
        state_based_action: str | None = None,
    ) -> tuple[CardObject, ...]:
        """Move one simultaneous battlefield batch with a shared last-known trigger snapshot."""
        if len({permanent.object_id for permanent in permanents}) != len(permanents):
            raise ValueError("simultaneous departure batch contains duplicate objects")
        if any(not self.is_authoritative(permanent, "battlefield") for permanent in permanents):
            raise ValueError("simultaneous departure requires authoritative permanents")
        authority = self._battlefield_authority_snapshot()
        sources = self._permanent_left_trigger_sources()
        # All departing objects use pre-event abilities, including suppressed dies/LTB text.
        deferred = getattr(self, "_continuous_refresh_deferred", False)
        self._continuous_refresh_deferred = True
        try:
            return tuple(
                self.put_into_graveyard(
                    permanent,
                    state_based_action=state_based_action,
                    _departure_authority=authority,
                    _departure_sources=sources,
                )
                for permanent in permanents
            )
        finally:
            self._continuous_refresh_deferred = deferred
            self.refresh_static_pt_modifiers()

    def put_into_graveyard(
        self,
        permanent: Permanent,
        *,
        state_based_action: str | None = None,
        _departure_authority: tuple[tuple[str, int], ...] | None = None,
        _departure_sources: tuple[tuple[Permanent, str], ...] | None = None,
    ) -> CardObject:
        if not self.is_authoritative(permanent, "battlefield"):
            raise ValueError("permanent is not on the battlefield")
        owner = self.players[permanent.owner]
        controller = permanent.controller
        battlefield_authority = (
            self._battlefield_authority_snapshot()
            if _departure_authority is None
            else _departure_authority
        )
        paramecia_fragment = self._paramecia_fragment(permanent.rules_card)
        dies_draw_fragments = tuple(
            fragment
            for fragment in self.interpreter.fragments(permanent.rules_card)
            if (coverage := self.interpreter.dies_draw_semantic_coverage(permanent.card, fragment))
            is not None
            and coverage.fully_supported
        )
        last_known_type_line = permanent.type_line
        last_known_is_creature = permanent.is_creature
        self.alliance_modes_chosen.pop(permanent.object_id, None)
        finality = permanent.counters.get("finality", 0) > 0
        destination = "exile" if finality else "graveyard"
        replacement = self.move_object(
            permanent,
            destination,
            reason=("finality_exile" if finality else (state_based_action or "put_into_graveyard")),
            _departure_authority=battlefield_authority,
            _departure_sources=_departure_sources,
        )
        assert isinstance(replacement, CardObject)
        self.refresh_static_pt_modifiers()
        self.log(
            "permanent_to_exile" if finality else "permanent_to_graveyard",
            player=owner.name,
            card=permanent.card.name,
            state_based_action=state_based_action,
        )
        if (dies_draw_fragments or paramecia_fragment) and last_known_is_creature and not finality:
            event = self._new_rules_event(
                RulesEventKind.CREATURE_DIED,
                controller,
                (permanent.object_id,),
                source_id=permanent.object_id,
                battlefield_authority=battlefield_authority,
                last_known_battlefield=(
                    (
                        permanent.object_id,
                        controller,
                        last_known_type_line,
                        last_known_is_creature,
                    ),
                ),
            )
            if paramecia_fragment:
                self._paramecia_departures[permanent.object_id] = (
                    permanent,
                    replacement,
                    event,
                    paramecia_fragment,
                )
                self._enqueue_trigger(
                    event, permanent, paramecia_fragment, TriggerEffect.PARAMECIA_EXILE_CHOICE
                )
            for fragment in dies_draw_fragments:
                self._enqueue_trigger(event, permanent, fragment, TriggerEffect.DIES_DRAW)
        return replacement

    def destroy(self, permanent: Permanent, *, state_based_action: str | None = None) -> None:
        self.put_into_graveyard(permanent, state_based_action=state_based_action)

    def check_state_based_actions(self) -> None:
        self.refresh_static_pt_modifiers()
        while True:
            changed = self.aura_state_based_actions()
            for action in self.state_based_actions:
                if action.apply(self):
                    changed = True
                    self.refresh_static_pt_modifiers()
            if not changed:
                break
        self.check_life()
        if not self.terminal and self._put_pending_triggers_on_stack(
            {
                TriggerEffect.DIES_DRAW,
                TriggerEffect.PERMANENT_LEFT_SELF_COUNTER,
                TriggerEffect.LTB_MUTAGEN,
                TriggerEffect.PARAMECIA_EXILE_CHOICE,
            }
        ):
            self._drain_triggered_abilities()
        self.check_invariants()

    def check_invariants(self) -> None:
        try:
            self._validate_stun_history()
        except ValueError as error:
            raise AssertionError(str(error)) from error
        combat_ids = self._combat_attackers + tuple(
            blocker_id for _attacker_id, blocker_id in self._combat_blocks
        )
        evidence_ids = [item.event_id for item in self._rules_event_evidence]
        if (
            len(evidence_ids) != len(set(evidence_ids))
            or set(evidence_ids) != set(self._rules_events)
            or [item.event_cursor for item in self._rules_event_evidence]
            != list(range(1, len(self._rules_event_evidence) + 1))
        ):
            raise AssertionError("rules-event evidence ledger is incomplete or duplicated")
        for event in self._rules_events.values():
            try:
                self._authenticate_original_rules_event(event)
            except ValueError as error:
                raise AssertionError(str(error)) from error
        occurrence_by_id = {item.occurrence_id: item for item in self.semantic_occurrences}
        if len(occurrence_by_id) != len(self.semantic_occurrences):
            raise AssertionError("semantic occurrence IDs must be unique")
        if len({item.opportunity_key for item in self.opportunity_witnesses}) != len(
            self.opportunity_witnesses
        ):
            raise AssertionError("opportunity witnesses must be deterministically deduplicated")
        context_by_id = {item.context_id: item for item in self.opportunity_contexts}
        if len(context_by_id) != len(self.opportunity_contexts):
            raise AssertionError("opportunity context IDs must be unique")
        for context in self.opportunity_contexts:
            if (
                context.source_id not in self._objects
                or any(subject_id not in self._objects for subject_id in context.subject_ids)
                or len(context.subject_ids) != len(context.subject_zones)
                or context.controller not in range(2)
                or not re.fullmatch(r"[0-9a-f]{64}", context.state_fingerprint)
                or context.context_key
                != opportunity_context_key(
                    context.context_id,
                    context.context_kind,
                    context.turn,
                    context.phase,
                    context.step,
                    context.active_player,
                    context.controller,
                    context.source_id,
                    context.subject_ids,
                    context.subject_zones,
                    context.facts,
                    context.event_id,
                    context.stack_object_id,
                    context.state_fingerprint,
                )
            ):
                raise AssertionError("opportunity context provenance is malformed")
            if context.event_id is not None and context.event_id not in self._rules_events:
                raise AssertionError("opportunity context event provenance is missing")
            if context.stack_object_id is not None and context.stack_object_id not in self._objects:
                raise AssertionError("opportunity context Stack provenance is missing")
        for occurrence in self.semantic_occurrences:
            source = self._objects.get(occurrence.object_id)
            if not isinstance(source, (CardObject, Permanent)):
                raise AssertionError("semantic occurrence references a nonexistent object")
            fragments = self._semantic_fragments(source.card)
            if (
                occurrence.fragment_index >= len(fragments)
                or fragments[occurrence.fragment_index] != occurrence.oracle_fragment
                or fragment_digest(occurrence.oracle_fragment) != occurrence.fragment_hash
                or semantic_key(
                    getattr(source.card, "oracle_id", ""),
                    occurrence.face_index,
                    occurrence.fragment_index,
                    occurrence.oracle_fragment,
                )
                != occurrence.semantic_key
            ):
                raise AssertionError("semantic occurrence mismatches authoritative Oracle data")
        for witness in self.opportunity_witnesses:
            occurrence = occurrence_by_id.get(witness.occurrence_id)
            if occurrence is None or (
                witness.semantic_key != occurrence.semantic_key
                or witness.object_id != occurrence.object_id
                or witness.oracle_fragment != occurrence.oracle_fragment
            ):
                raise AssertionError("opportunity witness mismatches semantic presence")
            try:
                facts = self._validate_opportunity_applicability(
                    occurrence,
                    cause_kind=witness.cause_kind,
                    cause_id=witness.cause_id,
                    cause_subject_ids=witness.cause_subject_ids,
                    historical=witness,
                )
            except ValueError as error:
                raise AssertionError(str(error)) from error
            if facts != (
                witness.source_zone,
                witness.source_controller,
                witness.cause_subject_zones,
                witness.cause_event_kind,
            ):
                raise AssertionError("opportunity witness applicability facts are inconsistent")
            if (
                witness.cause_kind == "authoritative_context"
                and witness.cause_id not in context_by_id
            ):
                raise AssertionError("opportunity witness context provenance is missing")
        if len(set(self._combat_attackers)) != len(self._combat_attackers):
            raise AssertionError("combat state contains duplicate attackers")
        if len({blocker_id for _attacker_id, blocker_id in self._combat_blocks}) != len(
            self._combat_blocks
        ):
            raise AssertionError("combat state contains duplicate blockers")
        if any(object_id not in combat_ids for object_id in self._first_damage_qualified_ids):
            raise AssertionError("first-strike qualification references a noncombatant")
        if any(object_id not in combat_ids for object_id in self._regular_damage_initial_ids):
            raise AssertionError("regular-step qualification references a noncombatant")
        if any(
            len(
                {
                    (assignment.source_id, assignment.target_id, assignment.target_player)
                    for assignment in evidence.assignments
                }
            )
            != len(evidence.assignments)
            for evidence in self.combat_damage_evidence
        ):
            raise AssertionError("combatant repeated one assignment in a damage step")
        if any(
            assignment.amount <= 0
            for evidence in self.combat_damage_evidence
            for assignment in evidence.assignments
        ):
            raise AssertionError("combat evidence contains a nonpositive damage assignment")
        for evidence in self.combat_damage_evidence:
            for result in evidence.trample_results:
                if result.damage_step is not evidence.kind or result.attacker_power <= 0:
                    raise AssertionError("Trample evidence has invalid step or power")
                if (
                    result.blocker_damage_assigned + result.player_damage_assigned
                    != result.attacker_power
                ):
                    raise AssertionError("Trample evidence does not conserve assigned damage")
                if (
                    result.defending_life_before - result.player_damage_assigned
                    != result.defending_life_after
                ):
                    raise AssertionError("Trample evidence life result is inconsistent")
                if result.blocker_toughness is not None and (
                    result.blocker_marked_damage_before is None
                    or result.lethal_required
                    != max(
                        0,
                        result.blocker_toughness - result.blocker_marked_damage_before,
                    )
                ):
                    raise AssertionError("Trample evidence lethal calculation is inconsistent")
                if result.blocker_survived != (result.blocker_marked_damage_after is not None):
                    raise AssertionError("Trample evidence blocker result is inconsistent")
        if len({item.stack_object_id for item in self.etb_drain_gain_scry_evidence}) != len(
            self.etb_drain_gain_scry_evidence
        ):
            raise AssertionError("ETB drain/gain/Scry evidence stack IDs must be unique")
        for item in self.etb_drain_gain_scry_evidence:
            ability = self._objects.get(item.stack_object_id)
            if not isinstance(ability, TriggeredAbilityObject) or ability.zone != "former":
                raise AssertionError("ETB drain/gain/Scry evidence lacks resolved Stack authority")
            try:
                self._validate_etb_drain_gain_scry_trigger(ability)
            except ValueError as error:
                raise AssertionError(str(error)) from error
            if (
                item.event_id != ability.event.event_id
                or item.source_id != ability.source_id
                or item.source_card != ability.source_card.name
                or item.controller != ability.controller
                or item.opponent != 1 - item.controller
                or item.oracle_fragment != ability.oracle_fragment
                or item.turn != ability.event.turn
                or item.step != ability.event.step
                or item.opponent_life_after != item.opponent_life_before - 1
            ):
                raise AssertionError("ETB drain/gain/Scry evidence provenance is inconsistent")
            if item.terminal_after_life_loss:
                if (
                    item.opponent_life_after > 0
                    or item.controller_life_after != item.controller_life_before
                    or item.scry_event_id is not None
                ):
                    raise AssertionError("terminal ETB drain/gain/Scry evidence is inconsistent")
            else:
                matching_scry = [
                    evidence
                    for evidence in self.scry_evidence
                    if evidence.event_id == item.scry_event_id
                ]
                if (
                    item.opponent_life_after <= 0
                    or item.controller_life_after != item.controller_life_before + 1
                    or len(matching_scry) != 1
                    or matching_scry[0].player_index != item.controller
                    or matching_scry[0].requested != 1
                    or matching_scry[0].source_id != item.source_id
                    or matching_scry[0].oracle_fragment != item.oracle_fragment
                ):
                    raise AssertionError("completed ETB drain/gain/Scry evidence is inconsistent")
        if len({item.stack_object_id for item in self.activation_evidence}) != len(
            self.activation_evidence
        ):
            raise AssertionError("activation evidence stack IDs must be unique")
        for item in self.activation_evidence:
            if item.controller not in range(2) or item.source_id not in self._objects:
                raise AssertionError("activation evidence references invalid authority")
            ability = self._objects.get(item.stack_object_id)
            if not isinstance(ability, ActivatedAbilityObject):
                raise AssertionError("activation evidence lacks its runtime stack object")
            if item.resolved != (ability.zone == "former"):
                raise AssertionError("activation resolution evidence disagrees with stack state")
            if item.payment_id is not None:
                if item.mana_requirement is None:
                    raise AssertionError("activation payment evidence lacks its mana requirement")
                ledger_allocations = tuple(
                    allocation
                    for allocation in self.floating_mana.consumptions(item.controller)
                    if allocation.payment_id == item.payment_id
                )
                if ledger_allocations != item.mana_allocations or any(
                    allocation.spending_context is not ManaSpendingContext.ACTIVATED_ABILITY
                    or allocation.controller != item.controller
                    for allocation in item.mana_allocations
                ):
                    raise AssertionError("activation payment evidence disagrees with mana ledger")
        if len({item.stack_object_id for item in self.food_activation_evidence}) != len(
            self.food_activation_evidence
        ):
            raise AssertionError("Food activation evidence stack IDs must be unique")
        for item in self.food_activation_evidence:
            ability = self._objects.get(item.stack_object_id)
            sacrificed = self._objects.get(item.sacrificed_destination_id)
            if not isinstance(ability, ActivatedAbilityObject):
                raise AssertionError("Food activation evidence lacks its stack object")
            self._validate_food_activation_linkage(ability)
            if item.source_id not in self._objects or not isinstance(sacrificed, CardObject):
                raise AssertionError("Food activation evidence lacks immutable cost identities")
            if not item.tap_paid or not item.sacrifice_paid:
                raise AssertionError("Food activation evidence lacks complete canonical costs")
            if item.source_was_token and item.final_source_disposition != "former":
                raise AssertionError("sacrificed Food token must cease at the SBA boundary")
            if item.resolved != (ability.zone == "former"):
                raise AssertionError("Food activation resolution evidence disagrees with stack")
            if item.resolved and (
                item.life_before is None
                or item.life_after is None
                or item.amount_gained != 3
                or item.life_after - item.life_before != 3
                or item.priority_passes != (item.controller, 1 - item.controller)
                or not item.resolution_permitted
            ):
                raise AssertionError("Food activation life evidence is inconsistent")
        if len({item.stack_object_id for item in self.sneak_evidence}) != len(self.sneak_evidence):
            raise AssertionError("Sneak evidence stack IDs must be unique")
        for item in self.sneak_evidence:
            spell = self._objects.get(item.stack_object_id)
            if not isinstance(spell, StackObject):
                raise AssertionError("Sneak evidence lacks its runtime stack object")
            if item.controller not in range(2) or item.defending_player != 1 - item.controller:
                raise AssertionError("Sneak evidence has invalid player authority")
            if (
                item.hand_object_id not in self._objects
                or item.returned_attacker_id not in self._objects
            ):
                raise AssertionError("Sneak evidence lacks immutable source identities")
            if item.returned_hand_id not in self._objects:
                raise AssertionError("Sneak evidence lacks returned-object identity")
            resolved = item.resolved_object_id is not None
            countered = any(
                event.get("event") == "spell_countered"
                and event.get("target_spell_id") == spell.object_id
                for event in self.events
            )
            if spell.cast_kind is CastKind.CREATURE:
                if resolved and spell.zone != "former":
                    raise AssertionError("Sneak evidence resolution disagrees with stack state")
                if not resolved and spell.zone == "former" and not countered:
                    raise AssertionError("Sneak evidence resolution disagrees with stack state")
                if resolved and (
                    item.resolved_object_id not in self._objects
                    or item.entered_tapped is not True
                    or item.entered_attacking is not True
                ):
                    raise AssertionError("resolved Sneak evidence lacks battlefield result")
            elif resolved:
                raise AssertionError("noncreature Sneak evidence has a battlefield result")
        if self.priority_state is not None:
            state = self.priority_state
            if not self.stack and self.step in {
                TurnStep.SETUP,
                TurnStep.UNTAP,
                TurnStep.CLEANUP,
            }:
                raise AssertionError("empty-stack priority is not legal in this step")
            if state.player_index not in range(2):
                raise AssertionError("priority player is invalid")
            if len(state.consecutive_passes) > 2:
                raise AssertionError("priority pass sequence is too long")
            if state.consecutive_passes not in {(), (0,), (1,), (0, 1), (1, 0)}:
                raise AssertionError("priority passes must alternate between players")
            if state.resolution_pending != (len(state.consecutive_passes) == 2):
                raise AssertionError("priority resolution permission disagrees with passes")
                raise AssertionError("activation evidence resolution state is inconsistent")
        if self.step is TurnStep.COMBAT_DAMAGE and self._combat_damage_step_kind not in {
            CombatDamageStepKind.FIRST_STRIKE,
            CombatDamageStepKind.REGULAR,
        }:
            raise AssertionError("combat damage turn step lacks an active damage-step kind")
        if self.step in {
            TurnStep.POSTCOMBAT_MAIN,
            TurnStep.END_STEP,
            TurnStep.CLEANUP,
            TurnStep.UNTAP,
            TurnStep.UPKEEP,
            TurnStep.DRAW,
            TurnStep.PRECOMBAT_MAIN,
        } and (
            combat_ids
            or self._attackers_declared
            or self._blockers_declared
            or self._combat_damage_resolved
            or self._combat_damage_step_kind is not CombatDamageStepKind.NONE
            or self._combat_damage_step_number
            or self._combat_damage_total_steps
            or self._first_damage_qualified_ids
            or self._first_double_strike_ids
            or self._regular_damage_initial_ids
        ):
            raise AssertionError("completed combat state leaked outside the combat phase")
        if [record.sequence for record in self.rng.records] != list(
            range(1, len(self.rng.records) + 1)
        ):
            raise AssertionError("RNG consumption sequence is not contiguous")
        if any(
            previous.state_after != current.state_before
            for previous, current in zip(self.rng.records, self.rng.records[1:], strict=False)
        ):
            raise AssertionError("RNG state evidence does not form one chain")
        if self.rng.records and self.rng.records[-1].state_after != self.rng.state_digest:
            raise AssertionError("RNG current state does not match its consumption ledger")
        occupied: dict[
            str,
            tuple[
                int | None,
                str,
                CardObject
                | StackObject
                | TriggeredAbilityObject
                | ActivatedAbilityObject
                | Permanent,
            ],
        ] = {}
        for obj in self.stack:
            if not isinstance(obj, (StackObject, TriggeredAbilityObject, ActivatedAbilityObject)):
                raise AssertionError("stack may contain only spell or ability objects")
            if obj.object_id in occupied:
                raise AssertionError("runtime object occupies more than one zone")
            if self._objects.get(obj.object_id) is not obj:
                raise AssertionError("stack contains an unregistered or aliased object")
            if obj.zone != "stack":
                raise AssertionError("stack object zone does not match its container")
            if obj.controller not in range(2):
                raise AssertionError("stack object controller is invalid")
            if isinstance(obj, StackObject):
                if obj.cast_kind is CastKind.UNSUPPORTED:
                    raise AssertionError("unsupported spells cannot become stack objects")
                if obj.target_id is not None and obj.target_id not in self._objects:
                    raise AssertionError("stack target ID was never registered")
            elif isinstance(obj, TriggeredAbilityObject):
                if obj.event.player_index not in range(2):
                    raise AssertionError("trigger event player is invalid")
                if obj.effect is TriggerEffect.DIES_DRAW:
                    try:
                        self._validate_dies_draw_trigger(obj)
                    except ValueError as error:
                        raise AssertionError(str(error)) from error
                if obj.effect is TriggerEffect.ETB_DRAIN_GAIN_SCRY:
                    try:
                        self._validate_etb_drain_gain_scry_trigger(obj)
                    except ValueError as error:
                        raise AssertionError(str(error)) from error
                if obj.effect is TriggerEffect.ETB_SELF_LIFE_GAIN:
                    try:
                        self._validate_etb_self_life_gain_trigger(obj)
                    except ValueError as error:
                        raise AssertionError(str(error)) from error
                if obj.effect is TriggerEffect.PERMANENT_LEFT_SELF_COUNTER:
                    try:
                        self._validate_permanent_left_counter_provenance(
                            controller=obj.controller,
                            source_id=obj.source_id,
                            source_card=obj.source_card,
                            oracle_fragment=obj.oracle_fragment,
                            event=obj.event,
                            trigger_id=obj.trigger_id,
                        )
                    except ValueError as error:
                        raise AssertionError(str(error)) from error
                if obj.effect is TriggerEffect.ETB_ARTIFACT_DRAW:
                    try:
                        self._validate_etb_artifact_draw_provenance(
                            controller=obj.controller,
                            source_id=obj.source_id,
                            source_card=obj.source_card,
                            oracle_fragment=obj.oracle_fragment,
                            event=obj.event,
                            trigger_id=obj.trigger_id,
                            require_current_condition=False,
                        )
                    except ValueError as error:
                        raise AssertionError(str(error)) from error
                if obj.effect is TriggerEffect.ALLIANCE_TEMPORARY_KEYWORD_CHOICE:
                    try:
                        self._validate_alliance_temporary_keyword_choice_trigger(obj)
                    except ValueError as error:
                        raise AssertionError(str(error)) from error
            elif isinstance(obj, ActivatedAbilityObject):
                if obj.source_id not in self._objects:
                    raise AssertionError("activated ability source ID was never registered")
                if any(target_id not in self._objects for target_id in obj.target_ids):
                    raise AssertionError("activated ability target ID was never registered")
            occupied[obj.object_id] = (None, "stack", obj)
        if len({trigger.trigger_id for trigger in self.pending_triggers}) != len(
            self.pending_triggers
        ):
            raise AssertionError("pending trigger IDs must be unique")
        for trigger in self.pending_triggers:
            if trigger.effect is TriggerEffect.PERMANENT_LEFT_SELF_COUNTER:
                try:
                    self._validate_permanent_left_counter_provenance(
                        controller=trigger.controller,
                        source_id=trigger.source_id,
                        source_card=trigger.source_card,
                        oracle_fragment=trigger.oracle_fragment,
                        event=trigger.event,
                        trigger_id=trigger.trigger_id,
                    )
                except ValueError as error:
                    raise AssertionError(str(error)) from error
            if trigger.effect is TriggerEffect.ETB_ARTIFACT_DRAW:
                try:
                    self._validate_etb_artifact_draw_provenance(
                        controller=trigger.controller,
                        source_id=trigger.source_id,
                        source_card=trigger.source_card,
                        oracle_fragment=trigger.oracle_fragment,
                        event=trigger.event,
                        trigger_id=trigger.trigger_id,
                        require_current_condition=False,
                    )
                except ValueError as error:
                    raise AssertionError(str(error)) from error
        for player_index, player in enumerate(self.players):
            for zone_name in ("library", "hand", "battlefield", "graveyard", "exile"):
                for obj in getattr(player, zone_name):
                    if not isinstance(obj, (CardObject, Permanent)):
                        raise AssertionError("zones may contain only registered runtime objects")
                    if obj.object_id in occupied:
                        raise AssertionError("runtime object occupies more than one zone")
                    if self._objects.get(obj.object_id) is not obj:
                        raise AssertionError("zone contains an unregistered or aliased object")
                    if obj.zone != zone_name:
                        raise AssertionError("runtime object zone does not match its container")
                    expected_holder = obj.controller if zone_name == "battlefield" else obj.owner
                    if expected_holder != player_index:
                        raise AssertionError("runtime object occupies the wrong player's zone")
                    if zone_name != "battlefield" and obj.controller != obj.owner:
                        raise AssertionError("nonbattlefield object controller must reset to owner")
                    if isinstance(obj, CardObject) and obj.is_token:
                        raise AssertionError(
                            "a nonbattlefield token must cease at the SBA boundary"
                        )
                    occupied[obj.object_id] = (player_index, zone_name, obj)
        for object_id, obj in self._objects.items():
            if obj.zone == "former":
                if object_id in occupied:
                    raise AssertionError("former object still occupies a zone")
            elif object_id not in occupied:
                raise AssertionError("authoritative runtime object occupies no zone")

        for player_index, player in enumerate(self.players):
            legendary_names: set[str] = set()
            for permanent in player.battlefield:
                if permanent.controller != player_index:
                    raise AssertionError("battlefield controller does not match player zone")
                if permanent.entered_battlefield_turn > self.turn:
                    raise AssertionError("permanent entered the battlefield in a future turn")
                if permanent.is_token != isinstance(permanent.card, TokenDefinition):
                    raise AssertionError("token runtime state does not match its token definition")
                if not permanent.type_line:
                    raise AssertionError("permanent type line must remain nonempty")
                if permanent.card.is_creature:
                    if permanent.card.power is None or permanent.card.toughness is None:
                        raise AssertionError("creature permanent lacks printed power/toughness")
                    if permanent.toughness <= 0:
                        raise AssertionError("nonpositive toughness must be handled by an SBA")
                invalid_counters = any(
                    not isinstance(counter_type, str)
                    or not counter_type
                    or not isinstance(value, int)
                    or isinstance(value, bool)
                    or value <= 0
                    for counter_type, value in permanent.counters.items()
                )
                if invalid_counters:
                    raise AssertionError("counter quantities must be nonnegative integers")
                for modifier in permanent.pt_modifiers:
                    if modifier.duration not in {"persistent", "until_end_of_turn"}:
                        raise AssertionError("unknown P/T modifier duration")
                    if modifier.created_turn > self.turn:
                        raise AssertionError("P/T modifier originates in a future turn")
                if any(
                    effect.duration != "until_end_of_turn"
                    or not isinstance(effect.keyword, (StrikeKeyword, TemporaryKeyword))
                    for effect in permanent.temporary_keyword_effects
                ):
                    raise AssertionError("temporary keyword effect is malformed")
                effect_ids = {effect.effect_id for effect in permanent.characteristic_effects}
                if len(effect_ids) != len(permanent.characteristic_effects):
                    raise AssertionError("characteristic effect IDs must be unique")
                if any(
                    dependency not in effect_ids
                    for effect in permanent.characteristic_effects
                    for dependency in effect.depends_on
                ):
                    raise AssertionError("characteristic effect dependency is missing")
                if permanent.card.is_creature:
                    try:
                        permanent.evaluate_power_toughness()
                    except ValueError as error:
                        raise AssertionError(str(error)) from error
                if "Legendary" in permanent.card.type_line:
                    if permanent.card.name in legendary_names:
                        raise AssertionError("legend rule left duplicate names on battlefield")
                    legendary_names.add(permanent.card.name)

    def check_life(self) -> None:
        losers = [index for index, player in enumerate(self.players) if player.life <= 0]
        if not losers:
            if self.terminal:
                self.priority_state = None
            return
        for index in losers:
            player = self.players[index]
            if not player.lost:
                player.lost = True
                player.loss_reason = "life_zero_or_less"
                self.log("player_lost", player=player.name, reason=player.loss_reason)
        remaining = [index for index, player in enumerate(self.players) if not player.lost]
        self.winner = remaining[0] if len(remaining) == 1 else None
        if self.terminal:
            self.priority_state = None

    def record_conformance_stop(
        self, kind: str, before_fingerprint: str, *, detail: str
    ) -> ConformanceStopRecord:
        """Record an illegal-mutation or unclassified-reach stop deterministically."""
        if kind not in {"illegal_mutation", "unclassified_reach", "silent_approximation"}:
            raise ValueError("conformance stop kind is unsupported")
        after = self.authoritative_state_fingerprint()
        if kind == "illegal_mutation" and before_fingerprint == after:
            raise ValueError("illegal-mutation stop requires an observed state change")
        record = ConformanceStopRecord(
            f"stop-{len(self.conformance_stop_records) + 1:06d}",
            kind,
            self.turn,
            self.phase,
            self.step.value,
            before_fingerprint,
            after,
            detail,
        )
        self.conformance_stop_records.append(record)
        return record

    def authoritative_state_fingerprint(self) -> str:
        """Stable digest of gameplay state, including spendable mana lots."""
        return sha256(
            repr(self._authoritative_state_fingerprint_preimage()).encode("utf-8")
        ).hexdigest()

    def _authoritative_state_fingerprint_preimage(self) -> tuple[object, ...]:
        """Return the complete canonical preimage used by the existing state fingerprint."""
        zones = tuple(
            (
                tuple(card.object_id for card in player.library),
                tuple(card.object_id for card in player.hand),
                tuple(permanent.object_id for permanent in player.battlefield),
                tuple(card.object_id for card in player.graveyard),
                tuple(card.object_id for card in player.exile),
                player.life,
                player.lost,
                player.failed_draw_pending,
            )
            for player in self.players
        )
        return (
            self.turn,
            self.active_player,
            self.step.value,
            tuple(item.object_id for item in self.stack),
            self._combat_attackers,
            self._combat_blocks,
            zones,
            self.rng.state_digest,
            self.winner,
            self.floating_mana.fingerprint_state(),
        )

    def authoritative_state_fingerprint_evidence(self) -> dict[str, object]:
        """Serialize the existing fingerprint preimage without defining a second state model."""
        authority = self._authoritative_state_fingerprint_preimage()
        zones = authority[6]
        return {
            "scheme": "engine07-authoritative-state-fingerprint-preimage-v1",
            "turn": authority[0],
            "active_player_index": authority[1],
            "step": authority[2],
            "stack_object_ids": list(authority[3]),
            "combat_attacker_ids": list(authority[4]),
            "combat_blocks": [list(item) for item in authority[5]],
            "players": [
                {
                    "library_object_ids": list(player[0]),
                    "hand_object_ids": list(player[1]),
                    "battlefield_object_ids": list(player[2]),
                    "graveyard_object_ids": list(player[3]),
                    "exile_object_ids": list(player[4]),
                    "life": player[5],
                    "lost": player[6],
                    "failed_draw_pending": player[7],
                }
                for player in zones
            ],
            "rng_state_digest": authority[7],
            "winner_index": authority[8],
            "floating_mana_ledger": authority[9],
        }

    def _executed_conformance_references(self) -> list[dict[str, object]]:
        """Index mature Action evidence without replacing or weakening that evidence."""
        self._validate_stun_history()
        self._check_mill_three_history()
        self._validate_krang_refill_live()
        self._check_jury_rig_history()
        self._check_vigilante_live()
        self.validate_food_search_snapshot_evidence(
            {"events": self.events, "food_search_evidence": self.food_search_snapshot_evidence()}
        )
        self.validate_draw_discard_snapshot_evidence({"events": self.events})
        references: list[dict[str, object]] = []

        def add(kind: str, evidence_id: str, source_id: str, fragment: str) -> None:
            source = self._objects.get(source_id)
            if not isinstance(source, (CardObject, StackObject, Permanent)):
                return
            fragments = self._semantic_fragments(source.card)
            if fragment not in fragments:
                return
            index = fragments.index(fragment)
            references.append(
                {
                    "evidence_kind": kind,
                    "evidence_id": evidence_id,
                    "source_id": source_id,
                    "semantic_key": semantic_key(
                        getattr(source.card, "oracle_id", ""), 0, index, fragment
                    ),
                    "oracle_fragment": fragment,
                }
            )

        for item in self.activation_evidence:
            if item.resolved:
                add("activated_ability", item.stack_object_id, item.source_id, item.oracle_fragment)
        for item in self.food_activation_evidence:
            if item.resolved:
                add("food_activation", item.stack_object_id, item.source_id, item.oracle_fragment)
        for item in self.sneak_evidence:
            if item.resolved_object_id is not None:
                add("sneak", item.stack_object_id, item.hand_object_id, item.oracle_fragment)
        for item in self.hand_bottom_draw_evidence:
            add("hand_bottom_draw", item.event_id, item.source_id, item.oracle_fragment)
        for item in self.discard_draw_evidence:
            add("discard_draw", item.event_id, item.source_id, item.oracle_fragment)
        for item in self.lifelink_evidence:
            add("lifelink", item.event_id, item.source_id, "Lifelink")
        for item in self.etb_drain_gain_scry_evidence:
            add(
                "etb_drain_gain_scry",
                item.stack_object_id,
                item.source_id,
                item.oracle_fragment,
            )
        for evidence in self.combat_damage_evidence:
            for assignment in evidence.assignments:
                source = self._objects.get(assignment.source_id)
                if not isinstance(source, Permanent):
                    continue
                if assignment.trample:
                    add(
                        "trample",
                        f"combat:{evidence.sequence}:{assignment.source_id}:trample",
                        assignment.source_id,
                        "Trample",
                    )
                for keyword in ("First strike", "Double strike"):
                    if keyword in self._semantic_fragments(source.card):
                        add(
                            "strike_damage_step",
                            f"combat:{evidence.sequence}:{assignment.source_id}:{keyword}",
                            assignment.source_id,
                            keyword,
                        )
        for event in self.events:
            if CardInterpreter.is_krang_refill_fragment(event.get("oracle_fragment")):
                if event.get("event") == "krang_refill_committed" and event["requested"] > 0:
                    add(
                        "krang_refill",
                        event["stack_object_id"],
                        event["source_id"],
                        event["oracle_fragment"],
                    )
                continue
            if event.get("oracle_fragment") == CardInterpreter.MILL_THREE_FRAGMENT:
                if event.get("event") == "mill_three_committed":
                    add(
                        "mill_three",
                        event["stack_object_id"],
                        event["source_id"],
                        event["oracle_fragment"],
                    )
                continue
            if event.get("oracle_fragment") == CardInterpreter.JURY_RIG_FRAGMENT:
                if event.get("event") == "jury_rig_committed":
                    add(
                        "jury_rig",
                        event["stack_object_id"],
                        event["source_id"],
                        event["oracle_fragment"],
                    )
                continue
            if event.get("effect") == "etb_vigilante":
                continue
            if event.get("event") in {
                "damage_dealt",
                "scry_committed",
                "tokens_created",
                "trigger_resolved",
                "spell_resolved",
                "spell_resolved_no_effect",
                "aura_resolved",
            }:
                source_id = event.get("source_id")
                fragment = event.get("oracle_fragment")
                evidence_id = event.get("event_id") or event.get("stack_object_id")
                if all(isinstance(value, str) for value in (source_id, fragment, evidence_id)):
                    add(
                        str(event["event"]),
                        str(evidence_id),
                        str(source_id),
                        str(fragment),
                    )
        unique = {
            (
                str(item["evidence_kind"]),
                str(item["evidence_id"]),
                str(item["source_id"]),
                str(item["semantic_key"]),
            ): item
            for item in references
        }
        return sorted(
            unique.values(),
            key=lambda item: (str(item["evidence_kind"]), str(item["evidence_id"])),
        )

    def snapshot(self) -> dict[str, object]:
        return {
            "engine_version": ENGINE_VERSION,
            "turn": self.turn,
            "turns_started": self.turn,
            "terminal": self.terminal,
            "active_player": self.players[self.active_player].name,
            "phase": self.phase,
            "step": self.step.value,
            "winner": None if self.winner is None else self.players[self.winner].name,
            "authoritative_state_fingerprint": self.authoritative_state_fingerprint(),
            "authoritative_state_fingerprint_preimage": (
                self.authoritative_state_fingerprint_evidence()
            ),
            "floating_mana_ledger": self.floating_mana.evidence_snapshot(),
            "spell_payment_evidence": [
                {
                    "payment_id": item.payment_id,
                    "card_object_id": item.card_object_id,
                    "spell_object_id": item.spell_object_id,
                    "spell_event_id": item.spell_event_id,
                    "controller": item.controller,
                    "card_oracle_id": item.card_oracle_id,
                    "card_type_line": item.card_type_line,
                    "spending_context": item.spending_context.value,
                    "mana_requirement": {
                        "generic": item.requirement.generic,
                        "colored": list(item.requirement.colored),
                    },
                    "land_source_ids": list(item.land_source_ids),
                    "mana_allocations": [
                        {
                            "production_event_id": allocation.production_event_id,
                            "controller": allocation.controller,
                            "color": allocation.color,
                            "quantity": allocation.quantity,
                            "payment_id": allocation.payment_id,
                            "spending_context": (
                                None
                                if allocation.spending_context is None
                                else allocation.spending_context.value
                            ),
                        }
                        for allocation in item.mana_allocations
                    ],
                }
                for item in self.spell_payment_evidence
            ],
            "rules_event_evidence": [
                {
                    "event_id": item.event_id,
                    "event_cursor": item.event_cursor,
                    "kind": item.kind.value,
                    "player_index": item.player_index,
                    "subject_ids": list(item.subject_ids),
                    "source_id": item.source_id,
                    "target_player": item.target_player,
                    "amount": item.amount,
                    "turn": item.turn,
                    "step": item.step,
                    "active_player": item.active_player,
                    "battlefield_authority": [
                        {"object_id": object_id, "controller": controller}
                        for object_id, controller in item.battlefield_authority
                    ],
                    "battlefield_characteristics": [
                        {
                            "object_id": object_id,
                            "controller": controller,
                            "type_line": type_line,
                        }
                        for object_id, controller, type_line in item.battlefield_characteristics
                    ],
                    "last_known_battlefield": [
                        {
                            "object_id": object_id,
                            "controller": controller,
                            "type_line": type_line,
                            "is_creature": is_creature,
                        }
                        for object_id, controller, type_line, is_creature in (
                            item.last_known_battlefield
                        )
                    ],
                    "card_oracle_id": item.card_oracle_id,
                    "card_type_line": item.card_type_line,
                }
                for item in self._rules_event_evidence
            ],
            "conformance": {
                "semantic_occurrences": [
                    {
                        "occurrence_id": item.occurrence_id,
                        "semantic_key": item.semantic_key,
                        "oracle_id": item.oracle_id,
                        "face_index": item.face_index,
                        "fragment_index": item.fragment_index,
                        "fragment_hash": item.fragment_hash,
                        "object_id": item.object_id,
                        "controller": item.controller,
                        "zone": item.zone,
                        "oracle_fragment": item.oracle_fragment,
                        "limitations": list(item.limitations),
                        "turn": item.turn,
                        "phase": item.phase,
                        "step": item.step,
                        "registration_event_cursor": item.registration_event_cursor,
                        "classification": (
                            "reached_unsupported"
                            if any(
                                witness.occurrence_id == item.occurrence_id
                                for witness in self.opportunity_witnesses
                            )
                            else "present_unreached"
                        ),
                    }
                    for item in self.semantic_occurrences
                ],
                "opportunity_witnesses": [
                    {
                        "witness_id": item.witness_id,
                        "opportunity_key": item.opportunity_key,
                        "occurrence_id": item.occurrence_id,
                        "semantic_key": item.semantic_key,
                        "object_id": item.object_id,
                        "controller": item.controller,
                        "oracle_fragment": item.oracle_fragment,
                        "turn": item.turn,
                        "phase": item.phase,
                        "step": item.step,
                        "cause_kind": item.cause_kind,
                        "cause_id": item.cause_id,
                        "cause_subject_ids": list(item.cause_subject_ids),
                        "source_zone": item.source_zone,
                        "source_controller": item.source_controller,
                        "cause_subject_zones": list(item.cause_subject_zones),
                        "cause_event_kind": item.cause_event_kind,
                        "classification": item.classification.value,
                    }
                    for item in self.opportunity_witnesses
                ],
                "opportunity_contexts": [
                    {
                        "context_id": item.context_id,
                        "context_key": item.context_key,
                        "context_kind": item.context_kind,
                        "turn": item.turn,
                        "phase": item.phase,
                        "step": item.step,
                        "active_player": item.active_player,
                        "controller": item.controller,
                        "source_id": item.source_id,
                        "subject_ids": list(item.subject_ids),
                        "subject_zones": list(item.subject_zones),
                        "facts": {key: value for key, value in item.facts},
                        "event_id": item.event_id,
                        "stack_object_id": item.stack_object_id,
                        "state_fingerprint": item.state_fingerprint,
                    }
                    for item in self.opportunity_contexts
                ],
                "stop_records": [
                    {
                        "stop_id": item.stop_id,
                        "kind": item.kind,
                        "turn": item.turn,
                        "phase": item.phase,
                        "step": item.step,
                        "before_fingerprint": item.before_fingerprint,
                        "after_fingerprint": item.after_fingerprint,
                        "detail": item.detail,
                    }
                    for item in self.conformance_stop_records
                ],
                "executed_references": self._executed_conformance_references(),
            },
            "mill_three_evidence": self.mill_three_snapshot_evidence(),
            "krang_refill_evidence": self.krang_refill_snapshot_evidence(),
            "jury_rig_evidence": self.jury_rig_snapshot_evidence(),
            "vigilante_evidence": self.vigilante_snapshot_evidence(),
            "food_search_evidence": self.food_search_snapshot_evidence(),
            "rng": {
                "seed": self.rng.seed,
                "state_digest": self.rng.state_digest,
                "records": [
                    {
                        "sequence": record.sequence,
                        "domain": record.domain,
                        "operation": record.operation,
                        "result": (
                            list(record.result)
                            if isinstance(record.result, tuple)
                            else record.result
                        ),
                        "state_before": record.state_before,
                        "state_after": record.state_after,
                    }
                    for record in self.rng.records
                ],
            },
            "stack": [
                (
                    {
                        "object_id": entry.object_id,
                        "kind": "spell",
                        "card": entry.card.name,
                        "owner": entry.owner,
                        "controller": entry.controller,
                        "cast_kind": entry.cast_kind.value,
                        "target_id": entry.target_id,
                        "sneak_returned_attacker_id": entry.sneak_returned_attacker_id,
                        "sneak_returned_hand_id": entry.sneak_returned_hand_id,
                        "sneak_defending_player": entry.sneak_defending_player,
                        "sneak_oracle_fragment": entry.sneak_oracle_fragment,
                        "sneak_mana_source_ids": list(entry.sneak_mana_source_ids),
                    }
                    if isinstance(entry, StackObject)
                    else {
                        "object_id": entry.object_id,
                        "kind": "activated_ability",
                        "source": entry.source_card.name,
                        "source_id": entry.source_id,
                        "controller": entry.controller,
                        "oracle_fragment": entry.oracle_fragment,
                        "target_ids": list(entry.target_ids),
                        "choice_ids": list(entry.choice_ids),
                    }
                    if isinstance(entry, ActivatedAbilityObject)
                    else {
                        "object_id": entry.object_id,
                        "kind": "triggered_ability",
                        **(
                            {"target_id": entry.target_id}
                            if entry.effect
                            in {TriggerEffect.ETB_TAP_STUN, TriggerEffect.DEAL_DAMAGE}
                            else {}
                        ),
                        **(
                            {"target_player": entry.target_player}
                            if entry.effect is TriggerEffect.DEAL_DAMAGE
                            else {}
                        ),
                        "source": entry.source_card.name,
                        "source_id": entry.source_id,
                        "controller": entry.controller,
                        "effect": entry.effect.value,
                        "event_id": entry.event.event_id,
                        "trigger_id": entry.trigger_id,
                        "target_ids": list(entry.target_ids),
                    }
                )
                for entry in self.stack
            ],
            "priority": (
                None
                if self.priority_state is None
                else {
                    "epoch": self.priority_state.epoch,
                    "player_index": self.priority_state.player_index,
                    "consecutive_passes": list(self.priority_state.consecutive_passes),
                    "resolution_pending": self.priority_state.resolution_pending,
                }
            ),
            "pending_triggers": [trigger.trigger_id for trigger in self.pending_triggers],
            "stun_history": [
                {"event_cursor": cursor, "record": dict(record)}
                for cursor, record in self._stun_history
            ],
            "scry": [
                {
                    "event_id": item.event_id,
                    "player_index": item.player_index,
                    "requested": item.requested,
                    "inspected_ids": list(item.inspected_ids),
                    "top_ids": list(item.top_ids),
                    "bottom_ids": list(item.bottom_ids),
                    "source_card": item.source_card,
                    "source_id": item.source_id,
                    "oracle_fragment": item.oracle_fragment,
                }
                for item in self.scry_evidence
            ],
            "etb_drain_gain_scry": [
                {
                    "event_id": item.event_id,
                    "stack_object_id": item.stack_object_id,
                    "source_id": item.source_id,
                    "source_card": item.source_card,
                    "controller": item.controller,
                    "opponent": item.opponent,
                    "oracle_fragment": item.oracle_fragment,
                    "turn": item.turn,
                    "step": item.step,
                    "opponent_life_before": item.opponent_life_before,
                    "opponent_life_after": item.opponent_life_after,
                    "controller_life_before": item.controller_life_before,
                    "controller_life_after": item.controller_life_after,
                    "scry_event_id": item.scry_event_id,
                    "terminal_after_life_loss": item.terminal_after_life_loss,
                }
                for item in self.etb_drain_gain_scry_evidence
            ],
            "combat_damage": {
                "step_kind": self._combat_damage_step_kind.value,
                "sequence": self._combat_damage_step_number,
                "total_steps": self._combat_damage_total_steps,
                "first_qualified_ids": list(self._first_damage_qualified_ids),
                "regular_initial_ids": list(self._regular_damage_initial_ids),
                "evidence": [
                    {
                        "kind": item.kind.value,
                        "sequence": item.sequence,
                        "total_steps": item.total_steps,
                        "assignments": [
                            {
                                "source_id": assignment.source_id,
                                "target_id": assignment.target_id,
                                "target_player": assignment.target_player,
                                "amount": assignment.amount,
                                "role": assignment.role,
                                "trample": assignment.trample,
                                "lethal_required": assignment.lethal_required,
                            }
                            for assignment in item.assignments
                        ],
                        "removed_before_next_step": list(item.removed_before_next_step),
                        "trample_results": [
                            {
                                "attacker_id": result.attacker_id,
                                "blocker_id": result.blocker_id,
                                "damage_step": result.damage_step.value,
                                "attacker_power": result.attacker_power,
                                "blocker_toughness": result.blocker_toughness,
                                "blocker_marked_damage_before": (
                                    result.blocker_marked_damage_before
                                ),
                                "lethal_required": result.lethal_required,
                                "blocker_damage_assigned": result.blocker_damage_assigned,
                                "player_damage_assigned": result.player_damage_assigned,
                                "defending_player": result.defending_player,
                                "defending_life_before": result.defending_life_before,
                                "defending_life_after": result.defending_life_after,
                                "blocker_marked_damage_after": (result.blocker_marked_damage_after),
                                "blocker_survived": result.blocker_survived,
                            }
                            for result in item.trample_results
                        ],
                    }
                    for item in self.combat_damage_evidence
                ],
            },
            "lifelink": [
                {
                    "event_id": item.event_id,
                    "source_id": item.source_id,
                    "controller": item.controller,
                    "amount": item.amount,
                    "combat": item.combat,
                    "damage_step": (None if item.damage_step is None else item.damage_step.value),
                    "target_ids": list(item.target_ids),
                    "target_players": list(item.target_players),
                    "life_before": item.life_before,
                    "life_after": item.life_after,
                }
                for item in self.lifelink_evidence
            ],
            "hand_bottom_draw": [
                {
                    "event_id": item.event_id,
                    "player_index": item.player_index,
                    "source_id": item.source_id,
                    "oracle_fragment": item.oracle_fragment,
                    "offered_choice_ids": list(item.offered_choice_ids),
                    "pre_hand_ids": list(item.pre_hand_ids),
                    "pre_library_ids": list(item.pre_library_ids),
                    "selected_hand_id": item.selected_hand_id,
                    "library_bottom_id": item.library_bottom_id,
                    "movement_succeeded": item.movement_succeeded,
                    "conditional_draw_performed": item.conditional_draw_performed,
                    "drawn_library_id": item.drawn_library_id,
                    "drawn_hand_id": item.drawn_hand_id,
                    "post_hand_ids": list(item.post_hand_ids),
                    "post_library_ids": list(item.post_library_ids),
                    "declined": item.declined,
                }
                for item in self.hand_bottom_draw_evidence
            ],
            "discard_draw": [
                {
                    "event_id": item.event_id,
                    "player_index": item.player_index,
                    "attack_provenance": {
                        "event_id": item.attack_provenance.event_id,
                        "event_kind": item.attack_provenance.event_kind.value,
                        "event_player_index": item.attack_provenance.event_player_index,
                        "subject_ids": list(item.attack_provenance.subject_ids),
                        "attacker_id": item.attack_provenance.attacker_id,
                        "controller": item.attack_provenance.controller,
                        "turn": item.attack_provenance.turn,
                        "step": item.attack_provenance.step,
                        "active_player": item.attack_provenance.active_player,
                    },
                    "stack_object_id": item.stack_object_id,
                    "source_id": item.source_id,
                    "oracle_fragment": item.oracle_fragment,
                    "offered_choice_ids": list(item.offered_choice_ids),
                    "pre_hand_ids": list(item.pre_hand_ids),
                    "pre_library_ids": list(item.pre_library_ids),
                    "pre_graveyard_ids": list(item.pre_graveyard_ids),
                    "selected_hand_id": item.selected_hand_id,
                    "discarded_graveyard_id": item.discarded_graveyard_id,
                    "movement_succeeded": item.movement_succeeded,
                    "conditional_draw_performed": item.conditional_draw_performed,
                    "pre_draw_top_id": item.pre_draw_top_id,
                    "drawn_hand_id": item.drawn_hand_id,
                    "post_hand_ids": list(item.post_hand_ids),
                    "post_library_ids": list(item.post_library_ids),
                    "post_graveyard_ids": list(item.post_graveyard_ids),
                    "declined": item.declined,
                }
                for item in self.discard_draw_evidence
            ],
            "activated_abilities": [
                {
                    "stack_object_id": item.stack_object_id,
                    "source_id": item.source_id,
                    "controller": item.controller,
                    "oracle_fragment": item.oracle_fragment,
                    "mana_source_ids": list(item.mana_source_ids),
                    "tap_source": item.tap_source,
                    "resolved": item.resolved,
                    "cost_target_id": item.cost_target_id,
                    "payment_id": item.payment_id,
                    "spending_context": (
                        None
                        if item.payment_id is None
                        else ManaSpendingContext.ACTIVATED_ABILITY.value
                    ),
                    "mana_requirement": (
                        None
                        if item.mana_requirement is None
                        else {
                            "generic": item.mana_requirement.generic,
                            "colored": list(item.mana_requirement.colored),
                        }
                    ),
                    "mana_allocations": [
                        {
                            "production_event_id": allocation.production_event_id,
                            "controller": allocation.controller,
                            "color": allocation.color,
                            "quantity": allocation.quantity,
                            "payment_id": allocation.payment_id,
                            "spending_context": (
                                None
                                if allocation.spending_context is None
                                else allocation.spending_context.value
                            ),
                        }
                        for allocation in item.mana_allocations
                    ],
                }
                for item in self.activation_evidence
            ],
            "food_activations": [
                {
                    "source_id": item.source_id,
                    "source_name": item.source_name,
                    "source_type_line": item.source_type_line,
                    "source_owner": item.source_owner,
                    "controller": item.controller,
                    "source_was_token": item.source_was_token,
                    "oracle_fragment": item.oracle_fragment,
                    "turn": item.turn,
                    "step": item.step,
                    "source_zone_before": item.source_zone_before,
                    "mana_requirement": {
                        "generic": item.mana_requirement.generic,
                        "colored": list(item.mana_requirement.colored),
                    },
                    "mana_source_ids": list(item.mana_source_ids),
                    "source_tapped_before": item.source_tapped_before,
                    "tap_paid": item.tap_paid,
                    "sacrifice_paid": item.sacrifice_paid,
                    "sacrificed_destination_id": item.sacrificed_destination_id,
                    "sacrificed_destination_zone": item.sacrificed_destination_zone,
                    "stack_object_id": item.stack_object_id,
                    "priority_epoch": item.priority_epoch,
                    "priority_passes": list(item.priority_passes),
                    "resolution_permitted": item.resolution_permitted,
                    "resolved": item.resolved,
                    "life_before": item.life_before,
                    "life_after": item.life_after,
                    "amount_gained": item.amount_gained,
                    "final_source_disposition": item.final_source_disposition,
                }
                for item in self.food_activation_evidence
            ],
            "sneak": [
                {
                    "card": item.card_name,
                    "hand_object_id": item.hand_object_id,
                    "controller": item.controller,
                    "turn": item.turn,
                    "step": item.step,
                    "oracle_fragment": item.oracle_fragment,
                    "mana_requirement": {
                        "generic": item.mana_requirement.generic,
                        "colored": list(item.mana_requirement.colored),
                    },
                    "mana_source_ids": list(item.mana_source_ids),
                    "returned_attacker_id": item.returned_attacker_id,
                    "returned_hand_id": item.returned_hand_id,
                    "defending_player": item.defending_player,
                    "stack_object_id": item.stack_object_id,
                    "priority_epoch": item.priority_epoch,
                    "resolved_object_id": item.resolved_object_id,
                    "entered_tapped": item.entered_tapped,
                    "entered_attacking": item.entered_attacking,
                }
                for item in self.sneak_evidence
            ],
            "players": [
                {
                    "name": p.name,
                    "life": p.life,
                    "library": len(p.library),
                    "library_object_ids": [card.object_id for card in p.library],
                    "hand": [c.name for c in p.hand],
                    "hand_object_ids": [card.object_id for card in p.hand],
                    "battlefield": [
                        {
                            "object_id": x.object_id,
                            "card": {
                                "name": x.card.name,
                                "mana_cost": x.card.mana_cost,
                                "mana_value": x.card.mana_value,
                                "type_line": x.card.type_line,
                                "oracle_text": x.card.oracle_text,
                                "power": x.card.power,
                                "toughness": x.card.toughness,
                                "keywords": list(x.card.keywords),
                            },
                            "owner": x.owner,
                            "controller": x.controller,
                            "zone": x.zone,
                            "is_token": x.is_token,
                            "evaluated_type_line": x.type_line,
                            "colors": (
                                list(x.card.colors) if isinstance(x.card, TokenDefinition) else []
                            ),
                            "tapped": x.tapped,
                            "summoning_sick": x.summoning_sick,
                            "entered_battlefield_turn": x.entered_battlefield_turn,
                            **({"class_level": x.class_level} if x.class_level is not None else {}),
                            **({"attached_to": x.attached_to} if x.attached_to is not None else {}),
                            "entered_timestamp": list(x.entered_timestamp),
                            "attachment_timestamp": list(x.attachment_timestamp),
                            "ability_loss_timestamp": x.ability_loss_timestamp,
                            "aura_creature_type": x.aura_creature_type,
                            "aura_effect_ids": list(x.aura_effect_ids),
                            "aura_attack_restrictions": list(x.aura_attack_restrictions),
                            "damage": x.damage,
                            "counters": dict(x.counters),
                            "pt_modifiers": [
                                {
                                    "power": modifier.power,
                                    "toughness": modifier.toughness,
                                    "duration": modifier.duration,
                                    "source_card": modifier.source_card,
                                    "oracle_fragment": modifier.oracle_fragment,
                                    "created_turn": modifier.created_turn,
                                    "created_order": modifier.created_order,
                                    "derived_static": modifier.derived_static,
                                    **(
                                        {"source_object_id": modifier.source_object_id}
                                        if modifier.source_object_id is not None
                                        else {}
                                    ),
                                }
                                for modifier in x.pt_modifiers
                            ],
                            "characteristic_effects": [
                                {
                                    "effect_id": effect.effect_id,
                                    "layer": effect.layer.value,
                                    "sublayer": (
                                        None if effect.sublayer is None else effect.sublayer.value
                                    ),
                                    "operation": effect.operation.value,
                                    "power": effect.power,
                                    "toughness": effect.toughness,
                                    "timestamp": list(effect.timestamp),
                                    "depends_on": list(effect.depends_on),
                                    "source_card": effect.source_card,
                                }
                                for effect in x.characteristic_effects
                            ],
                            "temporary_keyword_effects": [
                                {
                                    "keyword": effect.keyword.value,
                                    "timestamp": list(effect.timestamp),
                                    "duration": effect.duration,
                                    "source_id": effect.source_id,
                                    "oracle_fragment": effect.oracle_fragment,
                                }
                                for effect in x.temporary_keyword_effects
                            ],
                        }
                        for x in p.battlefield
                    ],
                    "graveyard": [c.name for c in p.graveyard],
                    "graveyard_object_ids": [card.object_id for card in p.graveyard],
                    "lost": p.lost,
                    "loss_reason": p.loss_reason,
                    "failed_draw_pending": p.failed_draw_pending,
                }
                for p in self.players
            ],
            "limitations": sorted(self.limitations),
            "events": self.events,
        }


def _integer_characteristic(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def load_facts(catalog: CardDataCatalog, names: set[str]) -> dict[str, CardFact]:
    facts = {}
    for name in sorted(names):
        row = catalog.resolve_name(name)
        mana_value = int(row.mana_value)
        if mana_value != row.mana_value:
            raise ValueError(f"Engine 0.7 cannot represent nonintegral mana value for {name}")
        facts[name] = CardFact(
            name=row.name,
            mana_cost=row.mana_cost,
            mana_value=mana_value,
            type_line=row.type_line,
            oracle_text=row.oracle_text,
            power=_integer_characteristic(row.power),
            toughness=_integer_characteristic(row.toughness),
            keywords=row.keywords,
            oracle_id=row.oracle_id,
        )
    return facts


def load_deck(path: Path, facts: dict[str, CardFact]) -> list[CardFact]:
    cards: list[CardFact] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line == "Deck":
            continue
        quantity, name = line.split(" ", 1)
        cards.extend([facts[name]] * int(quantity))
    if len(cards) != 60:
        raise ValueError(f"{path}: expected 60 cards, found {len(cards)}")
    return cards
