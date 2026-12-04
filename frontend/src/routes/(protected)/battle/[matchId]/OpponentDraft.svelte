<script lang="ts">
	import GlyphFace from '#lib/components/arena/GlyphFace.svelte';
	import { getArena } from '#lib/utils/arena.svelte.ts';

	// The word the opponent is building on their turn, face up, as they place it
	let { name }: { name: string } = $props();

	const arena = getArena();
	const word = $derived(arena.opponentDraft.map((glyph) => glyph.letter).join(''));
</script>

<!-- the row keeps its height for the whole opponent turn, so the board does not jump per letter -->
{#if arena.turn === 'opponent'}
	<div class="mb-3 flex min-h-20 flex-col items-center gap-1.5 px-3 md:min-h-28" aria-live="polite">
		<p class="text-sm tracking-wider text-ash uppercase">
			{word ? `${name} is spelling` : `${name} is thinking...`}
		</p>
		<span class="sr-only">{word}</span>
		<div class="flex gap-1.5" aria-hidden="true">
			{#each arena.opponentDraft as glyph, i (i)}
				<div class="draft-glyph w-9 sm:w-11 md:w-14">
					<GlyphFace {glyph} />
				</div>
			{/each}
		</div>
	</div>
{/if}

<style>
	.draft-glyph {
		animation: draft-in 200ms cubic-bezier(0.22, 1, 0.36, 1);
	}

	@keyframes draft-in {
		from {
			opacity: 0;
			transform: translateY(-6px) scale(1.08);
		}
		to {
			opacity: 1;
			transform: none;
		}
	}
</style>
