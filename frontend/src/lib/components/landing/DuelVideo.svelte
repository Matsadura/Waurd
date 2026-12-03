<script lang="ts">
	// Takes any YouTube link (watch?v=, youtu.be/ or embed/, with an optional t= or start=).
	// The poster is that video's thumbnail; the player loads only after a press on play.
	let { url }: { url: string } = $props();

	const link = $derived(new URL(url));
	const videoId = $derived(
		link.searchParams.get('v') ?? link.pathname.split('/').filter(Boolean).at(-1) ?? ''
	);
	const start = $derived(
		parseInt(link.searchParams.get('t') ?? link.searchParams.get('start') ?? '0') || 0
	);

	let playing = $state(false);
</script>

<div class="relative aspect-video w-full overflow-hidden border border-bronze/40 bg-ink-950">
	{#if playing}
		<iframe
			class="absolute inset-0 size-full"
			src="https://www.youtube-nocookie.com/embed/{videoId}?autoplay=1&start={start}"
			title="A Waurd duel"
			allow="autoplay; encrypted-media; picture-in-picture"
			referrerpolicy="strict-origin-when-cross-origin"
			allowfullscreen
		></iframe>
	{:else}
		<button
			type="button"
			class="group absolute inset-0 flex size-full items-end p-4 text-left sm:p-6"
			aria-label="Play the video of a duel"
			onclick={() => (playing = true)}
		>
			<!-- hqdefault is the largest thumbnail every video has (480x360, so it is pillarboxed) -->
			<img
				src="https://i.ytimg.com/vi/{videoId}/hqdefault.jpg"
				alt=""
				loading="lazy"
				class="absolute inset-0 size-full object-contain"
			/>
			<span
				class="absolute inset-x-0 bottom-0 h-1/2 bg-linear-to-t from-ink-950/90 to-transparent"
				aria-hidden="true"
			></span>

			<span
				class="absolute top-1/2 left-1/2 flex size-16 -translate-1/2 items-center justify-center rounded-full
					border border-primary-light/60 bg-primary/90 transition-transform group-hover:scale-110 sm:size-20"
			>
				<svg viewBox="0 0 24 24" class="ml-1 size-7 fill-bone sm:size-8" aria-hidden="true">
					<path d="M7 4.5v15l12-7.5z" />
				</svg>
			</span>

			<span class="relative">
				<span class="block font-display text-xl text-bone sm:text-2xl">Watch a duel</span>
				<span class="block text-sm text-ash">A full match, first word to last</span>
			</span>
		</button>
	{/if}
</div>
