<script lang="ts">
	import { enhance, type SubmitFunction } from '$app/forms';
	import Button from '#lib/components/ui/Button.svelte';
	import Frame from '#lib/components/ui/Frame.svelte';
	import type { Challenge } from '#lib/types/play.ts';

	// The forms post to the play page's join and declineChallenge actions;
	// pending and submit come from the page, so one action runs at a time.
	type Props = {
		challenges: Challenge[];
		pending: string | null;
		submit: (key: string) => SubmitFunction;
	};

	let { challenges, pending, submit }: Props = $props();

	const clockName = (seconds: number) => `${Math.round(seconds / 60)} min`;

	// say what kind of duel it is before they accept
	const modeName: Record<Challenge['mode'], string> = {
		RANKED: 'ranked duel',
		CASUAL: 'casual duel with perks',
		CASUAL_NO_PERKS: 'casual duel without perks'
	};
</script>

{#if challenges.length > 0}
	<Frame variant="double-border" class="mb-8">
		<h2 class="font-display text-xl">
			{challenges.length === 1 ? 'A challenge' : 'Challenges'} for you
		</h2>
		<ul class="mt-2 space-y-4">
			{#each challenges as challenge (challenge.notificationId)}
				<li>
					<p>
						<a href="/players/{challenge.fromId}" class="hover:text-accent">{challenge.from}</a>
						<span class="text-ash">
							wants a {clockName(challenge.seconds)}
							{modeName[challenge.mode]}.
						</span>
					</p>
					<div class="mt-2 flex gap-2">
						<form
							method="POST"
							action="?/join"
							use:enhance={submit(`accept-${challenge.notificationId}`)}
						>
							<input type="hidden" name="invite_code" value={challenge.inviteCode} />
							<Button
								type="submit"
								size="sm"
								loading={pending === `accept-${challenge.notificationId}`}
								disabled={pending !== null}
							>
								Accept
							</Button>
						</form>
						<form
							method="POST"
							action="?/declineChallenge"
							use:enhance={submit(`decline-${challenge.notificationId}`)}
						>
							<input type="hidden" name="match_id" value={challenge.matchId} />
							<Button
								type="submit"
								size="sm"
								variant="secondary"
								outline
								loading={pending === `decline-${challenge.notificationId}`}
								disabled={pending !== null}
							>
								Decline
							</Button>
						</form>
					</div>
				</li>
			{/each}
		</ul>
	</Frame>
{/if}
