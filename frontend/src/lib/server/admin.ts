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
};

function formatDate(value: string): string {
	return new Date(value).toLocaleDateString('en-US', {
		month: 'short',
		day: 'numeric',
		year: 'numeric'
	});
}

function timeAgo(value: string): string {
	const minutes = Math.max(0, Math.floor((Date.now() - new Date(value).getTime()) / 60000));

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
		joined: formatDate(user.created_at)
	};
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
