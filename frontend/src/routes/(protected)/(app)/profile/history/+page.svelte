<script lang="ts">
	import MatchRow from '#lib/components/profile/MatchRow.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import Pagination from '#lib/components/ui/Pagination.svelte';
	import type { PageData } from './$types';

	let { data }: { data: PageData } = $props();

	const winRate = $derived(
		data.stats.games ? Math.round((data.stats.wins / data.stats.games) * 100) : 0
	);
</script>

<svelte:head>
	<title>Duels · Profile · Waurd</title>
</svelte:head>

<section aria-labelledby="duels">
	<h2 id="duels" class="font-display text-2xl">
		Chronicle of duels
		<span class="text-lg text-ash">({data.pagination.total})</span>
	</h2>

	<p class="text-ash italic">
		{data.stats.wins} victories ·
		{data.stats.losses} defeats ·
		{winRate}% win rate
		{#if data.stats.draws > 0}
			· {data.stats.draws} draws
		{/if}
	</p>

	{#if data.pagination.total === 0}
		<div class="mt-6 border-l-2 border-bronze/40 py-4 pl-5">
			<p class="font-display text-xl text-bone">Your chronicle is empty</p>
			<p class="mt-2 text-lg text-ash italic">
				No battles have been recorded. Your victories and defeats will be written here once you
				enter the arena.
			</p>
		</div>
	{:else if data.matches.length === 0}
		<p class="mt-6 text-ash italic">No duels on this page.</p>
		<Button href="/profile/history" outline variant="secondary" size="sm" class="mt-4">
			Back to first page
		</Button>
	{:else}
		<ol class="mt-3 divide-y divide-bronze/20">
			{#each data.matches as match (match.id)}
				<li><MatchRow {match} /></li>
			{/each}
		</ol>

		<Pagination
			page={data.pagination.page}
			pages={data.pagination.pages}
			pageHref={(page) => `/profile/history?page=${page}`}
			label="Duel history pages"
		/>
	{/if}
</section>
