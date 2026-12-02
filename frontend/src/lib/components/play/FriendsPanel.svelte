<script lang="ts">
	import { enhance, type SubmitFunction } from '$app/forms';
	import Avatar from '#lib/components/ui/Avatar.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import Frame from '#lib/components/ui/Frame.svelte';
	import Presence from '#lib/components/ui/Presence.svelte';
	import Row from '#lib/components/ui/Row.svelte';
	import type { FriendRequestItem, PlayFriend } from '#lib/types/play.ts';
	import type { MatchMode } from '#lib/utils/matchmaking.ts';

	// Challenge uses the clock and the private-duel perks choice picked on the page.
	// The forms post to the play page's challenge and acceptRequest actions.
	type Props = {
		friends: PlayFriend[] | null; // null when the list could not be loaded
		requests: { total: number; items: FriendRequestItem[] } | null;
		seconds: number;
		clockLabel: string; // like "5 min"
		privateMode: MatchMode; // CASUAL or CASUAL_NO_PERKS
		pending: string | null;
		submit: (key: string) => SubmitFunction;
	};

	let { friends, requests, seconds, clockLabel, privateMode, pending, submit }: Props = $props();

	const onlineCount = $derived((friends ?? []).filter((friend) => friend.online).length);
</script>

<h2 id="friends" class="font-display text-2xl">
	Friends <span class="text-lg text-ash">({onlineCount} online)</span>
</h2>
{#if onlineCount > 0}
	<p class="text-ash italic">
		Challenges use the {clockLabel} clock, {privateMode === 'CASUAL_NO_PERKS'
			? 'without perks'
			: 'with perks'}.
	</p>
{/if}

{#if friends === null}
	<p class="mt-3 text-ash italic">Your friends could not be loaded.</p>
{:else if friends.length === 0}
	<p class="mt-3 text-ash italic">No friends yet. Find players with the search at the top.</p>
{:else}
	<ul class="mt-2 divide-y divide-bronze/20">
		{#each friends as friend (friend.id)}
			<li>
				<Row titleHref="/players/{friend.id}" title={friend.username}>
					{#snippet lead()}
						<Avatar name={friend.username} src={friend.avatarUrl} class="size-10 text-xl" />
					{/snippet}
					{#snippet subtitle()}
						{#if friend.inMatch}
							<span class="text-warning-light italic">
								In a duel{friend.matchTurn !== null ? `, turn ${friend.matchTurn}` : ''}
							</span>
						{:else}
							<Presence online={friend.online} lastSeen={friend.lastSeen} />
						{/if}
					{/snippet}
					{#if friend.online && !friend.inMatch}
						<form method="POST" action="?/challenge" use:enhance={submit(`challenge-${friend.id}`)}>
							<input type="hidden" name="user_id" value={friend.id} />
							<input type="hidden" name="time_control_seconds" value={seconds} />
							<input type="hidden" name="mode" value={privateMode} />
							<Button
								type="submit"
								size="sm"
								outline
								loading={pending === `challenge-${friend.id}`}
								disabled={pending !== null}
							>
								Challenge
							</Button>
						</form>
					{/if}
				</Row>
			</li>
		{/each}
	</ul>
	<a
		href="/profile/friends"
		class="mt-2 inline-block text-bronze underline-offset-4 hover:text-bone hover:underline"
	>
		All friends
	</a>
{/if}

{#if requests !== null && requests.total > 0}
	<Frame variant="double-border" class="mt-8">
		<h3 class="font-display text-xl">
			Friend requests <span class="text-ash">({requests.total})</span>
		</h3>
		<ul class="mt-2 space-y-3">
			{#each requests.items as request (request.requestId)}
				<li class="flex items-center justify-between gap-3">
					<a href="/players/{request.id}" class="truncate hover:text-accent">{request.username}</a>
					<form
						method="POST"
						action="?/acceptRequest"
						use:enhance={submit(`accept-${request.requestId}`)}
					>
						<input type="hidden" name="request_id" value={request.requestId} />
						<Button
							type="submit"
							size="sm"
							loading={pending === `accept-${request.requestId}`}
							disabled={pending !== null}
						>
							Accept
						</Button>
					</form>
				</li>
			{/each}
		</ul>
		{#if requests.total > requests.items.length}
			<a
				href="/profile/friends/requests"
				class="mt-3 inline-block text-bronze underline-offset-4 hover:text-bone hover:underline"
			>
				See all requests
			</a>
		{/if}
	</Frame>
{/if}
