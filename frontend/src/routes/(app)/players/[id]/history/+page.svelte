<script lang="ts">
	import MatchRow from '#lib/components/profile/MatchRow.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import type { PageData } from './$types';

	let { data }: { data: PageData } = $props();

	const pageNumbers = $derived.by(() => {
		const current = data.pagination.page;
		const total = data.pagination.pages;
		const start = Math.max(1, Math.min(current - 2, total - 4));
		const end = Math.min(total, start + 4);

		return Array.from({ length: Math.max(0, end - start + 1) }, (_, i) => start + i);
	});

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

		{#if data.pagination.pages > 1}
			<nav
				aria-label="Player duel history pages"
				class="mt-5 flex flex-wrap items-center justify-center gap-2"
			>
				{#if data.pagination.page > 1}
					<Button href={pageHref(1)} outline variant="secondary" size="sm">First</Button>

					<Button href={pageHref(data.pagination.page - 1)} outline variant="secondary" size="sm">
						Previous
					</Button>
				{/if}

				{#each pageNumbers as number (number)}
					{#if number === data.pagination.page}
						<span aria-current="page" class="rounded border border-bronze px-3 py-1 text-bone">
							{number}
						</span>
					{:else}
						<Button href={pageHref(number)} outline variant="secondary" size="sm">
							{number}
						</Button>
					{/if}
				{/each}

				{#if data.pagination.page < data.pagination.pages}
					<Button href={pageHref(data.pagination.page + 1)} outline variant="secondary" size="sm">
						Next
					</Button>

					<Button href={pageHref(data.pagination.pages)} outline variant="secondary" size="sm">
						Last
					</Button>
				{/if}
			</nav>
		{/if}
	{/if}
</section>
