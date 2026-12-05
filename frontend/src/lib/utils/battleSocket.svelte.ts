import { PUBLIC_BACKEND_URL } from '$app/env/public';

export type GlyphType = 'power' | 'skill';
export type GlyphEffectType = 'damage' | 'heal' | 'defense' | 'vulnerable' | 'weak';
export type EndReason = 'HEALTH_DEPLETED' | 'RESIGNATION' | 'DISCONNECT' | 'TIMEOUT';
export type PerkRarity = 'common' | 'uncommon' | 'rare' | 'legendary';
export type PerkTarget = 'damage' | 'heal_defense' | 'any';

export type ServerGlyph = {
	letter: string;
	type: GlyphType;
	effect_type: GlyphEffectType;
	effect_value: number;
	bonus?: string | null;
};

export type HandGlyph = ServerGlyph & {
	position: number;
};

export type ServerPerk = {
	perk_id: string;
	name: string;
	rarity: PerkRarity;
	description: string;
	target: PerkTarget;
	durability: number | null;
	quote?: string | null;
};

export type OwnedPerk = ServerPerk & {
	instance_id: number;
	durability_left: number | null;
};

export type PerkDraft = {
	options: ServerPerk[];
	rerolls_left: number;
};

export type BattleState = {
	type: 'STATE';
	turn: number;
	your_turn: boolean;
	winner: number | null;
	you_won: boolean | null;
	end_reason: EndReason | null;
	perks?: boolean;
	you: {
		hp: number;
		hand: HandGlyph[];
		draw_pile?: ServerGlyph[];
		discard_pile?: ServerGlyph[];
		defense?: number;
		statuses?: Record<string, number>;
		perks?: OwnedPerk[];
		draft?: PerkDraft | null;
	};
	opponent: {
		hp: number;
		hand_size: number;
		draw_pile_size?: number;
		discard_pile_size?: number;
		defense?: number;
		statuses?: Record<string, number>;
		perk_count?: number;
		draft?: ServerGlyph[]; // the word they are building this turn, face up
	};
	time_left?: {
		you: number;
		opponent: number;
	};
	log?: string[];
};

export type ServerMessage =
	| BattleState
	| { type: 'ACTION_REJECTED'; reason: string }
	| { type: 'OPPONENT_DISCONNECTED'; grace_seconds: number }
	| { type: 'OPPONENT_RECONNECTED' }
	| { type: 'OPPONENT_DRAFT'; glyphs: ServerGlyph[] }
	| { type: 'MATCH_ABORTED' };

export type ClientMessage =
	| { type: 'CAST_WORD'; positions: number[] }
	| { type: 'APPLY_PERK'; perk_instance_id: number; position: number }
	| { type: 'REROLL_PERKS' }
	| { type: 'SELECT_PERKS'; perk_ids: string[] }
	| { type: 'PASS_TURN' }
	| { type: 'RESIGN' }
	| { type: 'DRAFT_UPDATE'; positions: number[] };

export type ConnectionStatus = 'connecting' | 'connected' | 'closed';

export class BattleSocket {
	status = $state<ConnectionStatus>('connecting');
	state = $state<BattleState | null>(null);
	error = $state<string | null>(null);
	aborted = $state(false);
	opponentGraceSeconds = $state<number | null>(null);

	#socket: WebSocket | null = null;

	connect(battleId: string) {
		// NOTE(Ali): this function runs inside $effect, so make sure no state is readed.
		const wsBase = PUBLIC_BACKEND_URL.replace(/^http/, 'ws');
		const url = `${wsBase}/ws/matches/${battleId}`;
		// about 31s in all: the server keeps a dropped player's seat for 30s (GRACE_SECONDS)
		const retryDelays = [1000, 2000, 4000, 8000, 8000, 8000];
		let socket: WebSocket | null = null;
		let attempt = 0;
		let graceTimer: ReturnType<typeof setInterval> | undefined;
		let reconnectTimer: ReturnType<typeof setTimeout> | undefined;

		this.status = 'connecting';
		this.state = null;
		this.error = null;
		this.aborted = false;
		this.opponentGraceSeconds = null;

		const open = () => {
			const nextSocket = new WebSocket(url);
			socket = nextSocket;
			this.#socket = nextSocket;
			this.status = 'connecting';

			nextSocket.onopen = () => {
				attempt = 0;
				this.status = 'connected';
				this.error = null;
				this.opponentGraceSeconds = null;
			};

			nextSocket.onmessage = (event) => {
				let message: ServerMessage | null = null;

				try {
					message = JSON.parse(event.data) as ServerMessage;
				} catch {
					this.error = 'Our server sent something weird that none could read. (invalid JSON)';
				}

				if (message !== null) {
					if (message.type === 'STATE') {
						this.state = message;
						this.error = null;
						if (message.winner !== null) {
							this.opponentGraceSeconds = null;
						}
					} else if (message.type === 'ACTION_REJECTED') {
						this.error = message.reason;
					} else if (message.type === 'OPPONENT_DISCONNECTED') {
						clearInterval(graceTimer);
						this.opponentGraceSeconds = message.grace_seconds;
						graceTimer = setInterval(() => {
							if (this.opponentGraceSeconds !== null && this.opponentGraceSeconds > 0) {
								this.opponentGraceSeconds -= 1;
							} else {
								clearInterval(graceTimer);
							}
						}, 1000);
					} else if (message.type === 'OPPONENT_RECONNECTED') {
						this.opponentGraceSeconds = null;
					} else if (message.type === 'OPPONENT_DRAFT') {
						if (this.state !== null) {
							this.state.opponent.draft = message.glyphs;
						}
					} else if (message.type === 'MATCH_ABORTED') {
						this.opponentGraceSeconds = null;
						this.aborted = true;
					} else {
						this.error = 'Our server sent something weird that none could read. (unknown type)';
					}

					if (this.opponentGraceSeconds === null) {
						clearInterval(graceTimer);
					}
				}
			};

			nextSocket.onerror = () => {
				this.error = 'WebSocket connection error.';
			};

			nextSocket.onclose = (event) => {
				clearInterval(graceTimer);
				this.#socket = null;
				socket = null;

				const gameOver = this.aborted || (this.state !== null && this.state.winner !== null);
				const shouldReconnect =
					!gameOver && event.code !== 1000 && event.code !== 4401 && attempt < retryDelays.length;

				if (shouldReconnect) {
					const delay = retryDelays[attempt];
					attempt += 1;
					this.status = 'connecting';
					this.error = `The road to the server has been lost, and we shall try again in ${delay / 1000}s...`;
					reconnectTimer = setTimeout(open, delay);
				} else {
					this.status = 'closed';
					if (event.code !== 1000 && !gameOver) {
						this.error = `The road to the server has been lost. Refresh this page and ride again, and if the fault is ours, this battle shall be abandoned.`;
					}
				}
			};
		};

		open();

		return () => {
			clearInterval(graceTimer);
			clearTimeout(reconnectTimer);
			if (socket !== null) {
				socket.onopen = null;
				socket.onmessage = null;
				socket.onerror = null;
				socket.onclose = null;
				socket.close(1000);
				socket = null;
			}
			this.#socket = null;
		};
	}

	// For messages that only show something, like the word being built: when
	// offline, skip it instead of showing an error
	sendQuietly(message: ClientMessage) {
		if (this.#socket !== null && this.#socket.readyState === WebSocket.OPEN) {
			this.#socket.send(JSON.stringify(message));
		}
	}

	send(message: ClientMessage) {
		if (this.#socket === null || this.#socket.readyState !== WebSocket.OPEN) {
			this.error = 'Cannot send action: not connected.';
		} else {
			this.#socket.send(JSON.stringify(message));
		}
	}
}
