<script lang="ts">
	import { enhance, type SubmitFunction } from '$app/forms';
	import MatchRow from '#lib/components/profile/MatchRow.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import type { Match } from '#lib/types/profile.ts';

	// Rematch posts to the play page's challenge action, on the same clock and
	// mode; a ranked duel becomes casual, like every private duel.
	type Props = {
		duels: Match[] | null; // null when the history could not be loaded
		pending: string | null;
		submit: (key: string) => SubmitFunction;
	};

	let { duels, pending, submit }: Props = $props();
</script>

<section aria-labelledby="last-duels" class="mt-10">
	<h2 id="last-duels" class="font-display text-2xl">Last duels</h2>
	{#if duels === null}
		<p class="mt-3 text-ash italic">Your last duels could not be loaded.</p>
	{:else if duels.length === 0}
		<p class="mt-3 text-ash italic">No duels yet. Your first one shows up here.</p>
	{:else}
		<ul class="mt-2 divide-y divide-bronze/20">
			{#each duels as duel (duel.id)}
				<li>
					<MatchRow match={duel}>
						{#if duel.opponentId !== null}
							<form
								method="POST"
								action="?/challenge"
								use:enhance={submit(`rematch-${duel.id}`)}
								class="mt-1"
							>
								<input type="hidden" name="user_id" value={duel.opponentId} />
								<input type="hidden" name="time_control_seconds" value={duel.seconds ?? 300} />
								<input type="hidden" name="mode" value={duel.matchMode ?? 'CASUAL'} />
								<Button
									type="submit"
									size="sm"
									variant="secondary"
									outline
									loading={pending === `rematch-${duel.id}`}
									disabled={pending !== null}
								>
									Rematch
								</Button>
							</form>
						{/if}
					</MatchRow>
				</li>
			{/each}
		</ul>
	{/if}
</section>
