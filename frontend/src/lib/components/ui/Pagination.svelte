<script lang="ts">
	// Page links like the Friends list: <Pagination page={2} pages={9} href={(n) => `?page=${n}`} />
	type Props = {
		page: number;
		pages: number;
		href: (page: number) => string;
		label?: string;
		class?: string;
	};

	let { page, pages, href, label = 'Pagination', class: className = '' }: Props = $props();

	const numbers = $derived.by(() => {
		const count = Math.min(5, pages);
		const start = Math.max(1, Math.min(page - 2, pages - count + 1));

		return Array.from({ length: count }, (_, i) => start + i);
	});
</script>

{#if pages > 1}
	<nav
		aria-label={label}
		class={['flex flex-wrap items-center justify-center gap-2 text-sm', className]}
	>
		{#if page > 1}
			<a href={href(1)} class="text-ash hover:text-bone">First</a>
			<a href={href(page - 1)} class="text-ash hover:text-bone">Previous</a>
		{:else}
			<span class="text-ash/40">First</span>
			<span class="text-ash/40">Previous</span>
		{/if}

		{#each numbers as number (number)}
			<a
				href={href(number)}
				aria-current={number === page ? 'page' : undefined}
				class={[
					'rounded border px-3 py-1',
					number === page
						? 'border-bronze text-bone'
						: 'border-bronze/20 text-ash hover:border-bronze hover:text-bone'
				]}
			>
				{number}
			</a>
		{/each}

		{#if page < pages}
			<a href={href(page + 1)} class="text-ash hover:text-bone">Next</a>
			<a href={href(pages)} class="text-ash hover:text-bone">Last</a>
		{:else}
			<span class="text-ash/40">Next</span>
			<span class="text-ash/40">Last</span>
		{/if}
	</nav>
{/if}
