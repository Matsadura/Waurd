<script lang="ts">
	type Props = {
		page: number;
		pages: number;
		pageHref: (page: number) => string;
		label?: string;
	};

	let { page, pages, pageHref, label = 'Pagination' }: Props = $props();

	const pageNumbers = $derived.by(() => {
		const count = Math.min(5, pages);
		const start = Math.max(1, Math.min(page - 2, pages - count + 1));

		return Array.from({ length: count }, (_, i) => start + i);
	});
</script>

{#if pages > 1}
	<nav aria-label={label} class="mt-6 flex flex-wrap items-center justify-center gap-2 text-sm">
		{#if page > 1}
			<a href={pageHref(1)} class="text-ash hover:text-bone">First</a>
			<a href={pageHref(page - 1)} class="text-ash hover:text-bone">Previous</a>
		{:else}
			<span class="text-ash/40">First</span>
			<span class="text-ash/40">Previous</span>
		{/if}

		{#if pageNumbers[0] > 1}
			<span class="text-ash">…</span>
		{/if}

		{#each pageNumbers as number (number)}
			{#if number === page}
				<span aria-current="page" class="rounded border border-bronze px-3 py-1 text-bone">
					{number}
				</span>
			{:else}
				<a
					href={pageHref(number)}
					class="rounded border border-bronze/20 px-3 py-1 text-ash hover:border-bronze hover:text-bone"
				>
					{number}
				</a>
			{/if}
		{/each}

		{#if pageNumbers[pageNumbers.length - 1] < pages}
			<span class="text-ash">…</span>
		{/if}

		{#if page < pages}
			<a href={pageHref(page + 1)} class="text-ash hover:text-bone">Next</a>
			<a href={pageHref(pages)} class="text-ash hover:text-bone">Last</a>
		{:else}
			<span class="text-ash/40">Next</span>
			<span class="text-ash/40">Last</span>
		{/if}
	</nav>
{/if}
