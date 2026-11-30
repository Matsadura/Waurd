<script lang="ts">
	import MatchRow from '#lib/components/profile/MatchRow.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import Pagination from '#lib/components/ui/Pagination.svelte';
	import type { PageData } from './$types';

	let { data }: { data: PageData } = $props();

	function pageHref(page: number): string {
		return `/players/${data.playerId}/history?page=${page}`;
	}
</script>

<svelte:head>
	<title>Player Duels · Waurd</title>
</svelte:head>

<section aria-labelledby="duels">
	<h2 id="duels" class="font-display text-2xl">
		Chronicle of duels
		<span class="text-lg text-ash">({data.pagination.total})</span>
	</h2>

	{#if data.pagination.total === 0}
		<div class="mt-6 border-l-2 border-bronze/40 py-4 pl-5">
			<p class="font-display text-xl text-bone">An empty chronicle</p>
			<p class="mt-2 text-lg text-ash italic">This player has no recorded duels yet.</p>
		</div>
	{:else}
		<ol class="mt-4 divide-y divide-bronze/20">
			{#each data.matches as match (match.id)}
				<li>
					<MatchRow {match} />
				</li>
			{/each}
		</ol>

		<Pagination
			page={data.pagination.page}
			pages={data.pagination.pages}
			{pageHref}
			label="Player duel history pages"
		/>
	{/if}
</section>
