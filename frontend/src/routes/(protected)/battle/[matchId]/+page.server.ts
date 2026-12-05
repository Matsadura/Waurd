import { error, redirect } from '@sveltejs/kit';
import { PUBLIC_BACKEND_URL } from '$app/env/public';
import { errorMessage, serverAPIFetch } from '#lib/server/api.ts';
import { avatarSrc } from '#lib/server/format.ts';
import type { MatchStatus } from '#lib/utils/matchmaking.ts';
import type { ServerGlyph } from '#lib/utils/battleSocket.svelte.ts';
import type { Actions, PageServerLoad } from './$types';

export type MatchPlayer = {
	id: string;
	username: string;
	avatar_url: string | null;
};

export type MatchDetail = {
	id: string;
	invite_code: string | null;
	status: MatchStatus;
	time_control_seconds: number;
	player1: MatchPlayer;
	player2: MatchPlayer | null;
	winner_id: string | null;
	end_reason: string | null;
	player1_final_hp: number | null;
	player2_final_hp: number | null;
	player1_elo_before: number | null;
	player1_elo_after: number | null;
	player2_elo_before: number | null;
	player2_elo_after: number | null;
	total_turns: number;
	duration_seconds: number;
	started_at: string | null;
	ended_at: string | null;
	created_at: string;
};

export type MatchCast = {
	id: string;
	match_id: string;
	turn_number: number;
	player_id: string;
	word_played: string;
	glyphs_payload: { glyphs?: ServerGlyph[] };
	status_effects_applied: Record<string, number> | null;
	damage_dealt: number;
	defense_gained: number;
	heal_amount: number;
	created_at: string;
};

export const load: PageServerLoad = async ({ fetch, locals, params }) => {
	const matchRes = await serverAPIFetch(fetch, 'GET', `/matchmaking/matches/${params.matchId}`);

	if (!matchRes.ok) {
		error(
			matchRes.status,
			await errorMessage(matchRes, `Could not load battle details (HTTP ${matchRes.status}).`)
		);
	} else {
		const match = (await matchRes.json()) as MatchDetail;
		// full links: the backend sends /api/... paths, which only work where it shares the site
		for (const player of [match.player1, match.player2]) {
			if (player) {
				player.avatar_url = avatarSrc(player.avatar_url);
			}
		}
		const userId = locals.user?.id;
		const isPlayer1 = match.player1.id === userId;
		const isPlayer2 = match.player2?.id === userId;
		const isParticipant = isPlayer1 || isPlayer2;

		if (match.status === 'WAITING' && isPlayer1) {
			redirect(302, '/play/friend');
		} else if (match.status === 'ACTIVE' && !isParticipant) {
			error(403, 'You are not a participant in this active battle.');
		} else {
			let casts: MatchCast[] = [];

			if (match.status !== 'ACTIVE') {
				const castsRes = await serverAPIFetch(
					fetch,
					'GET',
					`/matchmaking/matches/${params.matchId}/casts`
				);

				if (!castsRes.ok) {
					error(
						castsRes.status,
						await errorMessage(
							castsRes,
							`Could not load battle chronicle (HTTP ${castsRes.status}).`
						)
					);
				} else {
					casts = (await castsRes.json()) as MatchCast[];
				}
			}

			const rawMe = isPlayer2 ? match.player2 : match.player1;
			const rawOpponent = isPlayer2 ? match.player1 : match.player2;

			return {
				match,
				casts,
				isParticipant,
				timeControlSeconds: match.time_control_seconds,
				players: {
					me: {
						id: rawMe?.id ?? '',
						name: rawMe?.username ?? 'Player 1',
						avatar: rawMe?.avatar_url
					},
					opponent: {
						id: rawOpponent?.id ?? '',
						name: rawOpponent?.username ?? 'Opponent',
						avatar: rawOpponent?.avatar_url
					}
				}
			};
		}
	}
};

export const actions: Actions = {
	default: async ({ fetch, params }) => {
		const matchId = params.matchId;

		if (!matchId) {
			redirect(303, '/play');
		} else {
			await serverAPIFetch(fetch, 'DELETE', `/matchmaking/matches/${matchId}/abandon`);
			redirect(303, '/play');
		}
	}
};
