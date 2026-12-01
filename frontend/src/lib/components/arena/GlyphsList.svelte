<script lang="ts">
	import GlyphFace from '#lib/components/arena/GlyphFace.svelte';
	import { getArena } from '#lib/utils/arena.svelte.ts';
	import type { ServerGlyph } from '#lib/utils/battleSocket.svelte.ts';

	let { title, glyphs = [] }: { title: string; glyphs: ServerGlyph[] } = $props();
	const arena = getArena();

	function onBackdropClick(e: MouseEvent) {
		if (!(e.target as HTMLElement).closest('[data-glyph]')) {
			arena.setCurrentView('slots');
		}
	}
</script>

<svelte:window onkeydown={(e) => e.key === 'Escape' && arena.setCurrentView('slots')} />

<div
	class="fixed inset-0 z-50 flex flex-col items-center overflow-y-auto bg-ink-950/90 px-4 pt-12 pb-16 font-body text-bone"
	onclick={onBackdropClick}
	role="presentation"
>
	<h2 class="mb-1 text-center font-display text-4xl text-bone">{title}</h2>
	<p class="mb-8 text-center text-base text-ash">Tap anywhere outside or press Esc to go back</p>

	{#if glyphs.length === 0}
		<p class="mt-32 font-display text-3xl text-ash">Nothing here...</p>
	{:else}
		<div
			class="grid w-full max-w-5xl grid-cols-2 gap-4 sm:grid-cols-3 sm:gap-6 md:grid-cols-4 lg:grid-cols-5"
			data-glyph
		>
			{#each glyphs as glyph, i (i)}
				<div
					class="pop-in drop-shadow-xl transition duration-200 hover:scale-105 hover:brightness-110 active:scale-95"
					style="--i: {i}"
				>
					<GlyphFace {glyph} />
				</div>
			{/each}
		</div>
	{/if}
</div>

<style>
	@keyframes pop-in {
		from {
			opacity: 0;
			transform: translateY(30px) scale(0.9);
		}
	}

	.pop-in {
		animation: pop-in 0.35s cubic-bezier(0.34, 1.56, 0.64, 1) backwards;
		animation-delay: calc(var(--i) * 30ms);
	}
</style>
