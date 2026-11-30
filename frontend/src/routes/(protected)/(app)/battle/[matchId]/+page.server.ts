import { error, fail, redirect } from '@sveltejs/kit';
import { PUBLIC_BACKEND_URL } from '$app/env/public';
import { errorMessage } from '#lib/server/api.ts';
import type { Actions, PageServerLoad } from './$types';

export type MatchStatus = 'WAITING' | 'ACTIVE' | 'FINISHED' | 'ABANDONED';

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
	total_turns: number;
	duration_seconds: number;
	started_at: string | null;
	ended_at: string | null;
	created_at: string;
};

export const load: PageServerLoad = async ({ fetch, locals, params }) => {
	const matchRes = await fetch(
		`${PUBLIC_BACKEND_URL}/api/v1/matchmaking/matches/${params.matchId}`
	);

	if (!matchRes.ok) {
		error(
			matchRes.status,
			await errorMessage(matchRes, `Could not load battle details (HTTP ${matchRes.status}).`)
		);
	} else {
		const match = (await matchRes.json()) as MatchDetail;
		const userId = locals.user?.id;
		const isPlayer1 = match.player1.id === userId;
		const isPlayer2 = match.player2?.id === userId;
		const isMyBattle = isPlayer1 || isPlayer2;

		if (match.status === 'WAITING' && isPlayer1) {
			redirect(302, '/play/friend');
		} else if (match.status === 'ACTIVE' && !isMyBattle) {
			error(403, 'You are not a member of this ongoing battle.');
		} else {
			const rawMe = isPlayer2 ? match.player2 : match.player1;
			const rawOpponent = isPlayer2 ? match.player1 : match.player2;

			return {
				match,
				isMyBattle,
				timeControlSeconds: match.time_control_seconds,
				players: {
					me: {
						id: rawMe?.id ?? locals.user?.id,
						name: rawMe?.username ?? locals.user?.username ?? "me",
						avatar: rawMe?.avatar_url ?? undefined
					},
					opponent: {
						id: rawOpponent?.id ?? '',
						name: rawOpponent?.username ?? 'Opponent',
						avatar: rawOpponent?.avatar_url ?? undefined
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
			await fetch(
				`${PUBLIC_BACKEND_URL}/api/v1/matchmaking/matches/${matchId}/abandon`,
				{
					method: 'DELETE'
				}
			);
			redirect(303, '/play');
		}
	}
};
