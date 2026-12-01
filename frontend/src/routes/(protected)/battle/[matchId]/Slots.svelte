<script lang="ts">
	import { FEEL, getArena } from '#lib/utils/arena.svelte.ts';
	import draggable from '#lib/utils/draggable.ts';
	import GlyphFace from '#lib/components/arena/GlyphFace.svelte';

	const arena = getArena();
</script>

<div
	class="mx-auto grid w-full max-w-7xl grid-cols-4 gap-2 px-3 sm:grid-cols-8 sm:gap-2.5 md:flex md:items-start md:justify-center md:px-4"
>
	{#each arena.slots as position, i}
		{@const glyph = position !== null ? arena.glyph(position) : undefined}
		{@const isTarget = arena.overIndex === i && arena.currentView === 'slots'}
		<div
			{@attach arena.slotEl(i)}
			style:aspect-ratio={FEEL.glyphAspectRatio}
			class={[
				'w-full rounded-sm border border-dashed transition-all duration-150 md:w-32 lg:w-36 xl:w-40',
				isTarget
					? 'suspanse-pulse scale-105 border-warning-light bg-warning/15'
					: 'border-bronze/50 bg-ink-950/45'
			]}
		>
			{#key position}
				{#if glyph !== undefined}
					<button
						class="slot-card pulse w-full translate-x-(--dx) translate-y-(--dy) cursor-pointer transition-all"
						class:pointer-events-none={arena.phase === 'checking'}
						class:blur-xs={arena.phase === 'checking'}
						class:suspanse-pulse={arena.phase === 'checking'}
						class:valid-animation={arena.phase === 'valid'}
						class:invalid-animation={arena.phase === 'invalid'}
						{@attach draggable(
							(x, y) => arena.dragOver(x, y),
							() => arena.drop(glyph.position),
							() => arena.toggle(glyph.position)
						)}
					>
						<div class="slot-card-inner">
							<GlyphFace {glyph} />
						</div>
					</button>
				{/if}
			{/key}
		</div>
	{/each}
</div>

<style>
	.slot-card-inner {
		animation: slot-snap 220ms cubic-bezier(0.22, 1, 0.36, 1);
		transition:
			transform 150ms ease-out,
			filter 150ms ease-out;
	}

	.slot-card:hover:not([data-dragging]) .slot-card-inner {
		transform: translateY(-4px);
		filter: brightness(1.08);
	}

	.slot-card:active:not([data-dragging]) .slot-card-inner {
		transform: scale(0.96);
	}

	@keyframes slot-snap {
		0% {
			transform: scale(1.1) translateY(-6px);
		}
		60% {
			transform: scale(0.97) translateY(1px);
		}
		100% {
			transform: scale(1) translateY(0);
		}
	}

	.valid-animation {
		animation: valid-frames 300ms ease-in-out infinite;
		--filter: sepia(1) saturate(4) hue-rotate(80deg);
	}

	.invalid-animation {
		animation: valid-frames 300ms ease-in-out infinite;
		--filter: sepia(1) saturate(4) hue-rotate(-40deg);
	}

	@keyframes valid-frames {
		0%,
		100% {
			transform: translate(0, 0);
			filter: none;
		}
		20% {
			transform: translate(-10px, 3px);
			filter: var(--filter);
		}
		45% {
			transform: translate(8px, 3px);
		}
		70% {
			transform: translate(-5px, 2px);
			filter: var(--filter);
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.slot-card-inner {
			animation: none;
			transition: none;
		}
	}
</style>
