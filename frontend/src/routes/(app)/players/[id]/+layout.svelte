<script lang="ts">
	import { applyAction, enhance, type SubmitFunction } from '$app/forms';
	import { invalidateAll } from '$app/navigation';
	import ProfileLayout from '#lib/components/profile/ProfileLayout.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import Notice from '#lib/components/ui/Notice.svelte';
	import type { LayoutProps } from './$types';

	let { data, children }: LayoutProps = $props();

	const tabs = $derived([
		{ label: 'Overview', href: `/players/${data.player.id}` },
		{ label: 'Duels', href: `/players/${data.player.id}/history` },
		{ label: 'Achievements', href: `/players/${data.player.id}/achievements` }
	]);

	const friendship = $derived(data.player.friendship);

	let pending = $state(false);

	let feedback = $state<{
		playerId: string;
		message: string;
		variant: 'success' | 'danger';
	} | null>(null);

	const handleFriendship: SubmitFunction = ({ action, cancel }) => {
		if (pending) {
			cancel();
			return;
		}

		if (
			action.pathname === '/profile/friends' &&
			!confirm(`Remove ${data.player.username} from your friends?`)
		) {
			cancel();
			return;
		}

		const playerId = data.player.id;

		pending = true;
		feedback = null;

		return async ({ result }) => {
			try {
				if (result.type === 'success') {
					feedback = {
						playerId,
						message: String(result.data?.message ?? 'Friendship updated.'),
						variant: 'success'
					};

					await invalidateAll();
				} else if (result.type === 'failure') {
					feedback = {
						playerId,
						message: String(result.data?.error ?? 'Something went wrong.'),
						variant: 'danger'
					};
				} else {
					await applyAction(result);
				}
			} finally {
				pending = false;
			}
		};
	};
</script>

{#snippet actions()}
	{#if friendship?.status === 'NONE'}
		<form
			method="POST"
			action="/profile/friends/requests?/sendRequest"
			use:enhance={handleFriendship}
		>
			<input type="hidden" name="username" value={data.player.username} />

			<Button type="submit" size="sm" outline disabled={pending}>Add Friend</Button>
		</form>
	{:else if friendship?.status === 'FRIENDS'}
		<form method="POST" action="/profile/friends?/removeFriend" use:enhance={handleFriendship}>
			<input type="hidden" name="friendId" value={data.player.id} />

			<Button type="submit" size="sm" variant="secondary" outline disabled={pending}>
				Remove Friend
			</Button>
		</form>
	{:else if friendship?.status === 'REQUEST_SENT'}
		<span class="text-sm text-ash">Request Pending</span>

		<form
			method="POST"
			action="/profile/friends/requests?/withdrawRequest"
			use:enhance={handleFriendship}
		>
			<input type="hidden" name="requestId" value={friendship.requestId} />

			<Button type="submit" size="sm" variant="secondary" outline disabled={pending}>
				Cancel Request
			</Button>
		</form>
	{:else if friendship?.status === 'REQUEST_RECEIVED'}
		<form
			method="POST"
			action="/profile/friends/requests?/respondRequest"
			use:enhance={handleFriendship}
		>
			<input type="hidden" name="requestId" value={friendship.requestId} />
			<input type="hidden" name="action" value="ACCEPTED" />

			<Button type="submit" size="sm" variant="success" outline disabled={pending}>Accept</Button>
		</form>

		<form
			method="POST"
			action="/profile/friends/requests?/respondRequest"
			use:enhance={handleFriendship}
		>
			<input type="hidden" name="requestId" value={friendship.requestId} />
			<input type="hidden" name="action" value="DECLINED" />

			<Button type="submit" size="sm" variant="danger" outline disabled={pending}>Decline</Button>
		</form>
	{/if}

	{#if feedback && feedback.playerId === data.player.id}
		<div class="basis-full">
			<Notice variant={feedback.variant}>
				{feedback.message}
			</Notice>
		</div>
	{/if}
{/snippet}

<ProfileLayout
	player={data.player}
	{tabs}
	match="prefix"
	actions={friendship ? actions : undefined}
	{children}
/>
