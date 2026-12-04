<script lang="ts">
	import { page } from '$app/state';

	let {
		mobile = false,
		onsearch
	}: {
		mobile?: boolean;
		onsearch?: () => void; // the mobile drawer closes on a search
	} = $props();

	// on the results page the box keeps what was searched
	const query = $derived(
		page.url.pathname === '/players' ? (page.url.searchParams.get('q') ?? '') : ''
	);
</script>

<!-- A plain GET form: SvelteKit opens /players?q= without a full reload -->
<form
	role="search"
	action="/players"
	class={`group flex min-w-0 items-center
		transition-colors focus-within:border-accent
		${mobile ? 'w-full gap-3 py-3' : 'w-40 shrink-0 gap-2 py-2 lg:w-48'}`}
	onsubmit={() => onsearch?.()}
>
	<svg
		viewBox="0 0 24 24"
		class="size-5 shrink-0 text-ash transition-colors
			group-focus-within:text-accent"
		fill="none"
		stroke="currentColor"
		stroke-width="1.7"
		stroke-linecap="round"
		aria-hidden="true"
	>
		<circle cx="10.5" cy="10.5" r="6.5" />
		<path d="m15.5 15.5 4 4" />
		<path d="M8 10.5h5" opacity=".45" />
	</svg>

	<input
		type="search"
		name="q"
		value={query}
		required
		maxlength="32"
		aria-label="Search players"
		placeholder="Find an opponent..."
		class="w-full min-w-0 border-0 bg-transparent p-0
			text-base text-bone
			placeholder:text-ash focus:ring-0"
	/>
</form>
