<script lang="ts">
	let { rank }: { rank: number } = $props();
</script>

{#if rank === 1}
	<!-- 1st place: Gold crowned two-handled champion's cup -->
	<span
		class="inline-flex items-center justify-center text-warning-light group-hover:text-bone"
		role="img"
		aria-label="1st place"
		title="1st place"
	>
		<svg
			viewBox="0 0 24 24"
			class="size-7"
			fill="none"
			stroke="currentColor"
			stroke-width="1.6"
			stroke-linecap="round"
			stroke-linejoin="round"
		>
			<!-- Crown crest -->
			<path d="M8.5 5.5 9.5 3l2.5 1.8L14.5 3l1 2.5" />
			<!-- Cup body -->
			<path d="M7 7.5h10v3.5a5 5 0 0 1-10 0V7.5Z" fill="currentColor" fill-opacity="0.2" />
			<!-- Left & right handles -->
			<path d="M7 8.5H4.5a1.5 1.5 0 0 0 0 3H7" />
			<path d="M17 8.5h2.5a1.5 1.5 0 0 1 0 3H17" />
			<!-- Stem & stepped base -->
			<path d="M12 16v3.5" />
			<path d="M8.5 19.5h7" />
			<path d="M7 21.5h10" />
		</svg>
	</span>
{:else if rank === 2}
	<!-- 2nd place: Silver classic chalice / goblet (distinct silhouette, no crown or handles) -->
	<span
		class="inline-flex items-center justify-center text-[#c8d0d8] group-hover:text-bone"
		role="img"
		aria-label="2nd place"
		title="2nd place"
	>
		<svg
			viewBox="0 0 24 24"
			class="size-6"
			fill="none"
			stroke="currentColor"
			stroke-width="1.6"
			stroke-linecap="round"
			stroke-linejoin="round"
		>
			<!-- Rim and tapered goblet bowl -->
			<path d="M6.5 4.5h11" />
			<path
				d="M7.5 4.5h9l-1.2 6.8a3.3 3.3 0 0 1-6.6 0L7.5 4.5Z"
				fill="currentColor"
				fill-opacity="0.18"
			/>
			<!-- Decorative band -->
			<path d="M8 7.5h8" />
			<!-- Knopped stem & flared foot -->
			<path d="M12 14v5" />
			<circle cx="12" cy="16.2" r="1" fill="currentColor" />
			<path
				d="M8 20.5c1.2-1 2.5-1.5 4-1.5s2.8.5 4 1.5H8Z"
				fill="currentColor"
				fill-opacity="0.18"
			/>
		</svg>
	</span>
{:else if rank === 3}
	<!-- 3rd place: Bronze ribboned medallion (distinct silhouette from both 1st and 2nd) -->
	<span
		class="inline-flex items-center justify-center text-primary-light group-hover:text-bone"
		role="img"
		aria-label="3rd place"
		title="3rd place"
	>
		<svg
			viewBox="0 0 24 24"
			class="size-6"
			fill="none"
			stroke="currentColor"
			stroke-width="1.6"
			stroke-linecap="round"
			stroke-linejoin="round"
		>
			<!-- Top V-ribbon -->
			<path d="M8 3.5 11 9.5" />
			<path d="M16 3.5 13 9.5" />
			<path d="M7 3.5h10" />
			<!-- Medallion disc -->
			<circle cx="12" cy="15" r="5.5" fill="currentColor" fill-opacity="0.18" />
			<!-- Inner heraldic diamond -->
			<path d="M12 12.2 14.2 15 12 17.8 9.8 15 12 12.2Z" />
		</svg>
	</span>
{:else}
	<!-- 4th and beyond: plain rank number -->
	<span class="row-note font-display text-lg tabular-nums">{rank}</span>
{/if}
