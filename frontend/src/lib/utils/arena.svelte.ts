import { getContext, setContext } from 'svelte';
import {
	BattleSocket,
	type HandGlyph,
	type OwnedPerk,
	type ServerGlyph
} from './battleSocket.svelte';

type ElementList = (HTMLElement | undefined)[];

export const FEEL = {
	CardWidth: 'w-[18%] md:w-[11%] lg:w-[9%]',
	cardBottom: -12,
	spacing: 62,
	curvature: 3.2,
	rotation: 3.5,
	maxFan: 12,
	scale: 1.3,
	neighborPush: 70,
	glyphAspectRatio: '16 / 25',
	bounceDuration: 200, // time of bouncing of one glyph
	bounceStagger: 60, // time to wait between glyphs
	draftDelay: 2000 // wait for HP/turn feedback animations before showing perk draft
};

export type activeView = 'slots' | 'perks' | 'draw' | 'discard';
export type WordSubmitPhase = 'idle' | 'checking' | 'invalid' | 'valid';

function sameGlyph(a: ServerGlyph, b: ServerGlyph): boolean {
	return (
		a.letter === b.letter &&
		a.type === b.type &&
		a.effect_type === b.effect_type &&
		a.effect_value === b.effect_value &&
		(a.bonus ?? null) === (b.bonus ?? null)
	);
}

export class Arena {
	readonly slotCount = 8;

	battle = new BattleSocket();

	/* My glyphs and perks */
	glyphs = $derived<HandGlyph[]>(this.battle.state?.you.hand ?? []);
	drawPile = $derived<ServerGlyph[]>(this.battle.state?.you.draw_pile ?? []);
	discardPile = $derived<ServerGlyph[]>(this.battle.state?.you.discard_pile ?? []);
	perks = $derived<OwnedPerk[]>(this.battle.state?.you.perks ?? []);
	draft = $derived(this.battle.state?.you.draft ?? null);
	slots = $state<(number | null)[]>(Array(this.slotCount).fill(null));
	#sentDraft = ''; // the last word in progress sent to the opponent

	/* The opponent's word in progress, face up */
	opponentDraft = $derived<ServerGlyph[]>(this.battle.state?.opponent.draft ?? []);
	hand = $derived<HandGlyph[]>(this.glyphs.filter((g) => !this.slots.includes(g.position)));

	overIndex = $state(-1); // index of the thing the glyph is over in current time (For now can be perk or word slot)

	#slotEls: ElementList = [];
	#perksEls: ElementList = [];

	/* Rendering */
	dragging = false;
	currentView: activeView = $state('slots');
	phase: WordSubmitPhase = $state('idle');
	glyphUpgrade = $state<{ position: number; before: ServerGlyph; after: ServerGlyph } | null>(null);
	#perkTarget: { position: number; hand: HandGlyph[] } | null = null;

	/* Turn & clocks */
	turnNumber = $derived(this.battle.state?.turn ?? 0);
	turn = $derived.by<'me' | 'opponent' | null>(() => {
		if (
			this.battle.state === null ||
			this.battle.state.turn === 0 ||
			this.battle.state.winner !== null ||
			this.battle.aborted
		) {
			return null;
		} else {
			return this.battle.state.your_turn ? 'me' : 'opponent';
		}
	});

	myTime = $derived(this.battle.state?.time_left?.you ?? 0);
	opponentTime = $derived(this.battle.state?.time_left?.opponent ?? 0);

	constructor() {
		// NOTE(Ali): This effects responsible for the countdown timer
		$effect(() => {
			if (this.turn !== null) {
				const interval = setInterval(() => {
					if (this.turn === 'me' && this.myTime > 0) {
						this.myTime = Math.max(0, this.myTime - 1);
					} else if (this.turn === 'opponent' && this.opponentTime > 0) {
						this.opponentTime = Math.max(0, this.opponentTime - 1);
					}
				}, 1000);

				return () => {
					clearInterval(interval);
				};
			}
		});

		// Reset placed slots and submit phase whenever a new turn starts
		$effect(() => {
			this.turnNumber;
			this.turn;
			this.slots = Array(this.slotCount).fill(null);
			this.phase = 'idle';
			this.#perkTarget = null;
			this.glyphUpgrade = null;
		});

		// Show the upgrade overlay once the server returns the updated glyph
		$effect(() => {
			const nextHand = this.glyphs;
			const target = this.#perkTarget;
			if (target !== null && nextHand !== target.hand) {
				this.#perkTarget = null;
				const before = target.hand[target.position];
				const after = nextHand[target.position];
				const onlyTargetChanged =
					target.hand.length === nextHand.length &&
					target.hand.every((g, i) => i === target.position || sameGlyph(g, nextHand[i]));

				if (
					before !== undefined &&
					after !== undefined &&
					onlyTargetChanged &&
					!sameGlyph(before, after)
				) {
					this.glyphUpgrade = { position: target.position, before, after };
				}
			}
		});

		// Show the word being built to the opponent, a moment after each change
		$effect(() => {
			if (this.turn === 'me' && this.draft === null) {
				const positions = this.slots.filter((position): position is number => position !== null);
				const key = positions.join(',');
				const timer = setTimeout(() => {
					if (key !== this.#sentDraft) {
						this.#sentDraft = key;
						this.battle.sendQuietly({ type: 'DRAFT_UPDATE', positions });
					}
				}, 120);

				return () => {
					clearTimeout(timer);
				};
			}
		});

		// Shake slots when the server rejects an action
		$effect(() => {
			if (this.battle.error !== null) {
				this.phase = 'invalid';
				this.#perkTarget = null;
				const timer = setTimeout(() => {
					this.phase = 'idle';
				}, 350);

				return () => {
					clearTimeout(timer);
				};
			}
		});
	}

	castWord() {
		const positions = this.slots.filter((position): position is number => position !== null);

		if (this.draft !== null) {
			this.battle.error = 'Choose a perk first.';
		} else if (this.turn !== 'me') {
			this.battle.error = "It's not your turn.";
		} else if (this.battle.status !== 'connected') {
			this.battle.error = 'Cannot cast word: not connected.';
		} else if (positions.length === 0) {
			this.battle.error = 'Place at least one glyph to cast a word.';
		} else if (this.phase === 'idle') {
			this.phase = 'checking';
			this.battle.error = null;
			this.battle.send({ type: 'CAST_WORD', positions });
		}
	}

	passTurn() {
		if (this.draft !== null) {
			this.battle.error = 'Choose a perk first.';
		} else if (this.turn !== 'me') {
			this.battle.error = "It's not your turn.";
		} else if (this.battle.status !== 'connected') {
			this.battle.error = 'Cannot pass turn: not connected.';
		} else if (this.phase === 'idle') {
			this.phase = 'checking';
			this.battle.error = null;
			this.battle.send({ type: 'PASS_TURN' });
		}
	}

	selectPerk(perkId: string) {
		if (this.draft === null) {
			this.battle.error = 'There is no perk draft to pick from.';
		} else if (this.battle.status !== 'connected') {
			this.battle.error = 'Cannot select perk: not connected.';
		} else {
			this.battle.error = null;
			this.battle.send({ type: 'SELECT_PERKS', perk_ids: [perkId] });
		}
	}

	skipPerk() {
		if (this.draft === null) {
			this.battle.error = 'There is no perk draft to skip.';
		} else if (this.battle.status !== 'connected') {
			this.battle.error = 'Cannot skip perk: not connected.';
		} else {
			this.battle.error = null;
			this.battle.send({ type: 'SELECT_PERKS', perk_ids: [] });
		}
	}

	rerollPerks() {
		if (this.draft === null) {
			this.battle.error = 'There is no perk draft to reroll.';
		} else if (this.draft.rerolls_left <= 0) {
			this.battle.error = 'No rerolls left this match.';
		} else if (this.battle.status !== 'connected') {
			this.battle.error = 'Cannot reroll perks: not connected.';
		} else {
			this.battle.error = null;
			this.battle.send({ type: 'REROLL_PERKS' });
		}
	}

	applyPerk(perkIndex: number, position: number) {
		const perk = this.perks[perkIndex];

		if (perk === undefined) {
			this.battle.error = 'Selected perk is no longer available.';
		} else if (this.draft !== null) {
			this.battle.error = 'Choose a perk first.';
		} else if (this.turn !== 'me') {
			this.battle.error = "It's not your turn.";
		} else if (this.battle.status !== 'connected') {
			this.battle.error = 'Cannot apply perk: not connected.';
		} else {
			this.battle.error = null;
			this.#perkTarget = { position, hand: this.glyphs };
			this.battle.send({
				type: 'APPLY_PERK',
				perk_instance_id: perk.instance_id,
				position
			});
		}
	}

	#register(list: ElementList, i: number) {
		return (el: HTMLElement) => {
			list[i] = el;
			return () => {
				if (list[i] === el) {
					list[i] = undefined;
				}
			};
		};
	}
	/** use as {@attach arena.slot(i)} */
	slotEl(i: number) {
		return this.#register(this.#slotEls, i);
	}

	/** use as {@attach arena.slot(i)} */
	perkEl(i: number) {
		return this.#register(this.#perksEls, i);
	}

	setDragging(isDragging: boolean) {
		this.dragging = isDragging;
	}

	/**
	 * Returns the data of a glyph in hand using its position
	 */
	glyph(position: number): HandGlyph | undefined {
		return this.glyphs.find((g) => g.position === position);
	}

	/**
	 * Put glyph at @slot index
	 */
	place(position: number, slot: number) {
		if (slot >= 0 && slot < this.slotCount) {
			this.remove(position);
			this.slots[slot] = position;
			this.battle.error = null;
		}
	}

	/**
	 * Remove Glyph from slot
	 */
	remove(position: number) {
		const i = this.slots.indexOf(position);
		if (i >= 0) {
			this.slots[i] = null;
			this.battle.error = null;
		}
	}

	/**
	 * Use when a glyph is clicked on
	 */
	toggle(position: number) {
		if (this.currentView === 'slots') {
			if (this.slots.includes(position)) {
				this.remove(position);
			} else {
				const emptySlot = this.slots.indexOf(null);
				if (emptySlot >= 0) {
					this.place(position, emptySlot);
				}
			}
		}
	}

	/**
	 * Should be called while moving card using mouse or finger?
	 */
	dragOver(x: number, y: number) {
		let best = -1;

		if (this.currentView === 'perks') {
			const pad = 12;
			this.#perksEls.forEach((el, i) => {
				if (el) {
					const r = el.getBoundingClientRect();
					if (x >= r.left - pad && x <= r.right + pad && y >= r.top - pad && y <= r.bottom + pad) {
						best = i;
					}
				}
			});
		} else {
			let bestDist = Infinity;
			this.#slotEls.forEach((el, i) => {
				if (el) {
					const r = el.getBoundingClientRect();
					const d = Math.hypot(x - (r.left + r.width / 2), y - (r.top + r.height / 2));
					if (d < r.height * 0.9 && d < bestDist) {
						best = i;
						bestDist = d;
					}
				}
			});
		}
		this.overIndex = best;
	}

	/**
	 * Should be called when the glyph is dropped, for example canceling while dragging
	 */
	drop(position: number) {
		if (this.currentView === 'slots') {
			if (this.overIndex >= 0) {
				this.place(position, this.overIndex);
			} else {
				this.remove(position);
			}
		} else if (this.currentView === 'perks') {
			if (this.overIndex >= 0) {
				this.applyPerk(this.overIndex, position);
			}
		}
		this.overIndex = -1;
	}

	showPerksView() {
		this.currentView = 'perks';
		this.slots.fill(null);
	}

	setCurrentView(view: activeView) {
		this.currentView = view;
	}
}

const KEY = Symbol.for('arena');
export const setArena = () => setContext(KEY, new Arena());
export function getArena() {
	const arena = getContext<Arena | undefined>(KEY);
	if (!arena) {
		throw new Error('getArena() called while the its context was never initialized');
	}
	return arena;
}
