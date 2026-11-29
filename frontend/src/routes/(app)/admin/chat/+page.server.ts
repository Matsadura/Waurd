import { error, fail, redirect } from '@sveltejs/kit';
import { CSRF_COOKIE } from '#lib/server/api.ts';
import {
	adminGet,
	adminRequest,
	formatDateTime,
	pageParam,
	requireGameMaster,
	timeAgo,
	UUID_PATTERN,
	type AdminUserResponse
} from '#lib/server/admin.ts';
import type { Actions, PageServerLoad } from './$types';

const PAGE_SIZE = 20;
const CHANNELS = ['GLOBAL', 'DIRECT', 'MATCH'];

type ChatMessageResponse = {
	id: number;
	channel: 'GLOBAL' | 'DIRECT' | 'MATCH';
	sender_id: string;
	sender_username: string;
	receiver_id: string | null;
	receiver_username: string | null;
	match_id: string | null;
	text: string;
	created_at: string;
};

export const load: PageServerLoad = async ({ fetch, parent, url }) => {
	await parent();

	const query = (url.searchParams.get('q') ?? '').trim();
	const channel = url.searchParams.get('channel') ?? '';
	const userId = url.searchParams.get('user_id') ?? '';

	if (query.length > 255) {
		error(400, 'Search must be at most 255 characters.');
	}

	const page = pageParam(url);
	const params = new URLSearchParams({
		limit: String(PAGE_SIZE),
		offset: String((page - 1) * PAGE_SIZE)
	});
	const filters: Record<string, string> = {};

	if (query) filters.q = query;
	if (CHANNELS.includes(channel)) filters.channel = channel;
	if (UUID_PATTERN.test(userId)) filters.user_id = userId;
	for (const [name, value] of Object.entries(filters)) params.set(name, value);

	const [result, player] = await Promise.all([
		adminGet<{ messages: ChatMessageResponse[]; total: number }>(
			fetch,
			`/admin/chat?${params.toString()}`,
			'the messages'
		),
		filters.user_id
			? adminGet<AdminUserResponse>(fetch, `/admin/users/${filters.user_id}`, 'the player')
			: null
	]);
	const pages = Math.max(1, Math.ceil(result.total / PAGE_SIZE));

	if (page > pages) {
		const redirectParams = new URLSearchParams(url.searchParams);
		redirectParams.set('page', String(pages));
		redirect(302, `/admin/chat?${redirectParams.toString()}`);
	}

	return {
		messages: result.messages.map((message) => ({
			id: message.id,
			channel: message.channel,
			senderId: message.sender_id,
			sender: message.sender_username,
			receiverId: message.receiver_id,
			receiver: message.receiver_username,
			text: message.text,
			when: formatDateTime(message.created_at),
			ago: timeAgo(message.created_at)
		})),
		total: result.total,
		page,
		pages,
		filters,
		playerName: player?.username ?? null
	};
};

export const actions = {
	deleteMessage: async ({ request, fetch, cookies, locals, url }) => {
		requireGameMaster(locals.user, url.pathname);

		if (!cookies.get(CSRF_COOKIE)) {
			return fail(403, { error: 'CSRF token missing. Please log in again.' });
		}

		const messageId = Number((await request.formData()).get('messageId'));

		if (!Number.isSafeInteger(messageId) || messageId < 1) {
			return fail(400, { error: 'Invalid message.' });
		}

		const outcome = await adminRequest(
			fetch,
			`/admin/chat/${messageId}`,
			{ method: 'DELETE' },
			'Could not delete the message. Please try again.'
		);

		if (outcome.error) {
			return fail(outcome.status, { error: outcome.error });
		}

		return { error: null, message: 'Message deleted. Open chats were told to drop it.' };
	}
} satisfies Actions;
