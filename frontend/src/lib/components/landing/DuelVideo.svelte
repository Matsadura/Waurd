<script lang="ts">
	import GlyphFace from '#lib/components/arena/GlyphFace.svelte';
	import type { ServerGlyph } from '#lib/utils/battleSocket.svelte.ts';

	// The poster is drawn here; YouTube loads only after a press on play
	let { videoId, start = 0 }: { videoId: string; start?: number } = $props();

	let playing = $state(false);

	const word: ServerGlyph[] = [
		{ letter: 'E', type: 'power', effect_type: 'damage', effect_value: 7 },
		{ letter: 'M', type: 'power', effect_type: 'damage', effect_value: 10 },
		{ letter: 'B', type: 'skill', effect_type: 'defense', effect_value: 5 },
		{ letter: 'E', type: 'power', effect_type: 'damage', effect_value: 7 },
		{ letter: 'R', type: 'skill', effect_type: 'weak', effect_value: 2 }
	];
</script>

<div class="relative aspect-video w-full overflow-hidden border border-bronze/40 bg-ink-900">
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
			class="group absolute inset-0 flex size-full flex-col justify-between p-4 text-left sm:p-6"
			aria-label="Play the video of a duel"
			onclick={() => (playing = true)}
		>
			<ul class="mx-auto mt-2 flex w-4/5 gap-1 opacity-60 sm:gap-2" aria-hidden="true">
				{#each word as glyph, i (i)}
					<li class="flex-1"><GlyphFace {glyph} /></li>
				{/each}
			</ul>

			<span
				class="absolute top-1/2 left-1/2 flex size-16 -translate-1/2 items-center justify-center rounded-full
					border border-primary-light/60 bg-primary/90 transition-transform group-hover:scale-110 sm:size-20"
			>
				<svg viewBox="0 0 24 24" class="ml-1 size-7 fill-bone sm:size-8" aria-hidden="true">
					<path d="M7 4.5v15l12-7.5z" />
				</svg>
			</span>

			<span>
				<span class="block font-display text-xl text-bone sm:text-2xl">Watch a duel</span>
				<span class="block text-sm text-ash">A full match, first word to last</span>
			</span>
		</button>
	{/if}
</div>
