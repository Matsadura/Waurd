<script lang="ts">
	import Button from '#lib/components/ui/Button.svelte';
	import Divider from '#lib/components/ui/Divider.svelte';
	import Frame from '#lib/components/ui/Frame.svelte';
	import Meter from '#lib/components/ui/Meter.svelte';
	import Stat from '#lib/components/ui/Stat.svelte';
	import MatchRow from '#lib/components/profile/MatchRow.svelte';
	import type { PageData } from './$types';

	let { data }: { data: PageData } = $props();
</script>

<svelte:head>
	<title>{data.player.username} · Waurd</title>
</svelte:head>

<div class="grid gap-8 lg:grid-cols-[1fr_21rem]">
	<section aria-labelledby="duels" class="order-2 lg:order-0">
		<h2 id="duels" class="font-display text-2xl">
			Chronicle of duels
			<span class="text-lg text-ash">
				({data.player.stats?.games ?? 0})
			</span>
		</h2>

		{#if data.recentMatches.length === 0}
			<div class="mt-6 border-l-2 border-bronze/40 py-4 pl-5">
				<p class="font-display text-xl text-bone">An empty chronicle</p>
				<p class="mt-2 text-lg text-ash italic">This player has no recorded duels yet.</p>
			</div>
		{:else}
			<ol class="mt-3 divide-y divide-bronze/20">
				{#each data.recentMatches as match (match.id)}
					<li><MatchRow {match} /></li>
				{/each}
			</ol>

			<Button
				href={`/players/${data.player.id}/history`}
				outline
				variant="secondary"
				size="sm"
				class="mt-4"
			>
				Show more duels
			</Button>
		{/if}
	</section>

	<Frame variant="double-border" as="aside" aria-label="Player status" class="order-1 lg:order-0">
		<Frame variant="border" class="text-lg">
			{data.player.username}
		</Frame>

		<dl class="mt-4 text-lg">
			<Stat label="Level">{data.player.level}</Stat>

			<Stat label="Experience">
				{data.player.xpIntoLevel} / {data.player.xpForNextLevel}
			</Stat>

			<Meter
				value={data.player.xpIntoLevel}
				max={data.player.xpForNextLevel}
				label="Experience"
				class="mt-1"
			/>

			<Divider class="my-3" />

			{#if data.player.stats}
				<Stat label="Elo">{data.player.stats.elo}</Stat>
				<Stat label="Duels">{data.player.stats.games}</Stat>
				<Stat label="Victories">{data.player.stats.wins}</Stat>

				<Divider class="my-3" />

				<Stat label="Win Streak">{data.player.stats.winStreak}</Stat>
				<Stat label="Best Streak">{data.player.stats.bestWinStreak}</Stat>
			{:else}
				<p class="text-ash italic">No duel statistics yet.</p>
			{/if}

			<Divider class="my-3" />

			<Stat label="Joined">{data.player.joined}</Stat>
		</dl>
	</Frame>
</div>
