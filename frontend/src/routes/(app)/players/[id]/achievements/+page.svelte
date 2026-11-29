<script lang="ts">
	import Frame from '#lib/components/ui/Frame.svelte';
	import type { PageData } from './$types';

	let { data }: { data: PageData } = $props();
</script>

<svelte:head>
	<title>{data.player.username} · Achievements</title>
</svelte:head>

<section aria-labelledby="deeds">
	<h2 id="deeds" class="font-display text-2xl">
		Deeds achieved
		<span class="text-lg text-ash">
			({data.player.achievements.length})
		</span>
	</h2>

	{#if data.player.achievements.length}
		<ul class="mt-4 grid gap-4 md:grid-cols-2">
			{#each data.player.achievements as achievement (achievement.achievement_id)}
				<li>
					<Frame
						variant="double-border"
						as="article"
						class="flex h-full min-h-40 flex-col gap-2 p-4"
					>
						<h3 class="font-display text-xl">{achievement.name}</h3>
						<p class="text-ash">{achievement.description}</p>

						<div class="mt-auto pt-3">
							<p class="text-warning-light">
								+{achievement.xp_reward} XP
							</p>
							<p class="text-sm text-ash">
								Unlocked {new Date(achievement.unlocked_at).toLocaleDateString('en-US', {
									month: 'short',
									day: 'numeric',
									year: 'numeric'
								})}
							</p>
						</div>
					</Frame>
				</li>
			{/each}
		</ul>
	{:else}
		<p class="mt-6 text-ash italic">This player hasn't unlocked any achievements yet.</p>
	{/if}
</section>
