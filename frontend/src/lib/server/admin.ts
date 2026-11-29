import { PUBLIC_BACKEND_URL } from '$app/env/public';
import { error, redirect } from '@sveltejs/kit';
import { api, errorMessage } from '#lib/server/api.ts';

// What GET /admin/users and /admin/users/{id} return (AdminUserResponse)
export type AdminUserResponse = {
	id: string;
	username: string;
	email: string;
	avatar_url: string | null;
	role: 'USER' | 'GAME_MASTER';
	oauth_provider: 'LOCAL' | 'GOOGLE';
	two_factor_enabled: boolean;
	is_online: boolean;
	last_seen_at: string | null;
	has_password: boolean;
	level: number;
	created_at: string;
	updated_at: string;
	suspended_until: string | null;
	suspension_reason: string | null;
};

// GET /admin/users/{id} adds the sign-in lockout
export type AdminUserDetailResponse = AdminUserResponse & {
	login_failures: number;
	login_locked: boolean;
};

export type AdminUser = {
	id: string;
	username: string;
	email: string;
	avatarUrl?: string;
	hasAvatar: boolean;
	gameMaster: boolean;
	google: boolean;
	hasPassword: boolean;
	twoFactor: boolean;
	online: boolean;
	lastSeen?: string;
	level: number;
	joined: string;
	suspended: boolean;
	suspendedUntil?: string; // "until Dec 3, 2026" or "until lifted"
	suspensionReason?: string;
};

// The backend sends naive UTC times
function utc(value: string): Date {
	return new Date(/[zZ]|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`);
}

export function formatDate(value: string): string {
	return utc(value).toLocaleDateString('en-US', {
		month: 'short',
		day: 'numeric',
		year: 'numeric'
	});
}

export function formatDateTime(value: string): string {
	return utc(value).toLocaleString('en-US', {
		month: 'short',
		day: 'numeric',
		year: 'numeric',
		hour: '2-digit',
		minute: '2-digit',
		timeZone: 'UTC',
		timeZoneName: 'short'
	});
}

export function timeAgo(value: string): string {
	const minutes = Math.max(0, Math.floor((Date.now() - utc(value).getTime()) / 60000));

	if (minutes < 1) return 'just now';
	if (minutes < 60) return `${minutes} min ago`;

	const hours = Math.floor(minutes / 60);
	if (hours < 24) return `${hours} ${hours === 1 ? 'hour' : 'hours'} ago`;

	const days = Math.floor(hours / 24);
	return `${days} ${days === 1 ? 'day' : 'days'} ago`;
}

export function toAdminUser(user: AdminUserResponse): AdminUser {
	return {
		id: user.id,
		username: user.username,
		email: user.email,
		avatarUrl: user.avatar_url?.startsWith('/')
			? `${PUBLIC_BACKEND_URL}${user.avatar_url}`
			: (user.avatar_url ?? undefined),
		hasAvatar: Boolean(user.avatar_url),
		gameMaster: user.role === 'GAME_MASTER',
		google: user.oauth_provider === 'GOOGLE',
		hasPassword: user.has_password,
		twoFactor: user.two_factor_enabled,
		online: user.is_online,
		lastSeen: user.last_seen_at ? timeAgo(user.last_seen_at) : undefined,
		level: user.level,
		joined: formatDate(user.created_at),
		...suspension(user)
	};
}

function suspension(user: AdminUserResponse) {
	if (!user.suspended_until || utc(user.suspended_until).getTime() <= Date.now()) {
		return { suspended: false };
	}

	return {
		suspended: true,
		suspendedUntil: user.suspended_until.startsWith('9999')
			? 'until lifted'
			: `until ${formatDateTime(user.suspended_until)}`,
		suspensionReason: user.suspension_reason ?? undefined
	};
}

// GET /admin/audit
export type AdminActionResponse = {
	id: number;
	admin_id: string | null;
	admin_username: string;
	target_id: string | null;
	target_username: string | null;
	action: string;
	details: Record<string, unknown> | null;
	created_at: string;
};

export type AuditEntry = {
	id: number;
	admin: string;
	targetId?: string;
	target?: string;
	summary: string;
	note?: string;
	when: string;
	ago: string;
};

const ACTION_WORDS: Record<string, string> = {
	UPDATE_USER: 'edited',
	SET_ROLE: 'changed the role of',
	REMOVE_AVATAR: 'removed the avatar of',
	DELETE_USER: 'deleted',
	SUSPEND: 'suspended',
	LIFT_SUSPENSION: 'lifted the suspension of',
	SIGN_OUT: 'signed out',
	CLEAR_LOCKOUT: 'cleared the sign-in lockout of',
	PASSWORD_RESET: 'sent a password reset to',
	DISABLE_2FA: 'turned off two-factor for',
	END_MATCH: 'ended a match',
	DELETE_MESSAGE: 'deleted a message by'
};

function auditNote(action: string, details: Record<string, unknown>): string | undefined {
	switch (action) {
		case 'UPDATE_USER':
			return Object.entries(details)
				.map(([field, value]) => `${field}: ${value}`)
				.join(', ');
		case 'SET_ROLE':
			return details.role === 'GAME_MASTER' ? 'now a game master' : 'now a regular player';
		case 'SUSPEND':
			return `${details.days ? `${details.days} days` : 'until lifted'}: ${details.reason}`;
		case 'END_MATCH':
			return Array.isArray(details.players) ? details.players.join(' vs ') : undefined;
		case 'DELETE_MESSAGE':
			return `"${details.text}"`;
		default:
			return undefined;
	}
}

export function toAuditEntry(entry: AdminActionResponse): AuditEntry {
	return {
		id: entry.id,
		admin: entry.admin_username,
		// a deleted player has no page to link to
		targetId: entry.action === 'DELETE_USER' ? undefined : (entry.target_id ?? undefined),
		target: entry.target_username ?? undefined,
		summary: ACTION_WORDS[entry.action] ?? entry.action.toLowerCase().replaceAll('_', ' '),
		note: entry.details ? auditNote(entry.action, entry.details) : undefined,
		when: formatDateTime(entry.created_at),
		ago: timeAgo(entry.created_at)
	};
}

// GET /admin/matches
export type AdminMatchResponse = {
	id: string;
	status: string;
	player1_id: string;
	player1_username: string;
	player2_id: string | null;
	player2_username: string | null;
	time_control_seconds: number;
	created_at: string;
	started_at: string | null;
	live: boolean;
	turn: number | null;
};

export type LiveMatch = {
	id: string;
	players: string;
	mode: string;
	started: string;
	live: boolean;
	turn: number | null;
};

export function toLiveMatch(match: AdminMatchResponse): LiveMatch {
	const seconds = match.time_control_seconds;

	return {
		id: match.id,
		players: `${match.player1_username} vs ${match.player2_username ?? '...'}`,
		mode: seconds % 60 === 0 ? `${seconds / 60} min` : `${seconds} sec`,
		started: timeAgo(match.started_at ?? match.created_at),
		live: match.live,
		turn: match.turn
	};
}

// Reads a page number from ?page=, 1 when missing or invalid
export function pageParam(url: URL): number {
	const requested = Number(url.searchParams.get('page') ?? 1);

	return Number.isSafeInteger(requested) && requested > 0 ? requested : 1;
}

// Loads one admin list, or stops with an error page
export async function adminGet<T>(
	fetch: typeof globalThis.fetch,
	path: string,
	what: string
): Promise<T> {
	let response: Response;

	try {
		response = await fetch(api(path));
	} catch {
		error(502, 'Cannot connect to the backend.');
	}

	if (response.status === 401) {
		redirect(303, '/login');
	}

	if (response.status === 403) {
		error(404, 'Not found');
	}

	if (!response.ok) {
		error(502, `Could not retrieve ${what}.`);
	}

	return response.json();
}

// The admin pages exist only for game masters: everyone else gets a plain 404,
// so the page doesn't reveal itself. Form actions skip layout loads, so they
// call this too.
export function requireGameMaster(user: App.User | null, path: string): App.User {
	if (!user) {
		redirect(303, `/login?redirectTo=${encodeURIComponent(path)}`);
	}

	if (user.role !== 'GAME_MASTER') {
		error(404, 'Not found');
	}

	return user;
}

export const UUID_PATTERN = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

// Sends a request to the admin API. Returns the response, or an error message to show.
export async function adminRequest(
	fetch: typeof globalThis.fetch,
	path: string,
	init: RequestInit,
	fallback: string
): Promise<{ response: Response | null; status: number; error: string | null }> {
	let response: Response;

	try {
		response = await fetch(api(path), init);
	} catch {
		return {
			response: null,
			status: 502,
			error: 'Cannot connect to the server. Please try again.'
		};
	}

	if (response.status === 401) {
		redirect(303, '/login');
	}

	if (!response.ok) {
		return {
			response,
			status: response.status,
			error: await errorMessage(response, fallback)
		};
	}

	return { response, status: response.status, error: null };
}
