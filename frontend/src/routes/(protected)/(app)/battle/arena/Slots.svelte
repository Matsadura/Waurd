<script lang="ts">
	import { FEEL, getArena } from '#lib/utils/arena.svelte.ts';
	import draggable from '#lib/utils/draggable.ts';
	import GlyphFace from '#lib/components/arena/GlyphFace.svelte';

	const arena = getArena();
</script>

<div class="flex items-start justify-center gap-2 px-4">
	{#each arena.slots as position, i}
		{@const glyph = position !== null ? arena.glyph(position) : undefined}
		{@const isTarget = arena.overIndex === i && arena.currentView === 'slots'}
		<div
			{@attach arena.slotEl(i)}
			style:aspect-ratio={FEEL.glyphAspectRatio}
			class={[
				'w-36 rounded border border-dashed transition-all duration-150',
				isTarget
					? 'suspanse-pulse scale-105 border-arena-yallow-100 bg-amber-200/12 shadow-[0_0_22px_rgba(255,241,195,0.3)]'
					: 'border-amber-100/30 bg-black/15'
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
			transform 150ms cubic-bezier(0.22, 1, 0.36, 1),
			filter 150ms ease-out;
	}

	.slot-card:hover:not([data-dragging]) .slot-card-inner {
		transform: translateY(-4px);
		filter: brightness(1.08) drop-shadow(0 8px 14px rgb(0 0 0 / 50%));
	}

	.slot-card:active:not([data-dragging]) .slot-card-inner {
		transform: scale(0.96);
	}

	.slot-card:global([data-dragging]) .slot-card-inner {
		transform: scale(1.06) rotate(-2deg);
		filter: brightness(1.12) drop-shadow(0 18px 22px rgb(0 0 0 / 65%));
	}

	@keyframes slot-snap {
		0% {
			transform: scale(1.12) translateY(-8px);
		}
		60% {
			transform: scale(0.97) translateY(1px);
		}
		100% {
			transform: scale(1) translateY(0);
		}
	}

	.valid-animation {
		animation: valid-frames 300ms cubic-bezier(0.45, 0, 0.55, 1) infinite;
		--filter: sepia(1) saturate(4) hue-rotate(80deg);
	}

	.invalid-animation {
		animation: valid-frames 300ms cubic-bezier(0.45, 0, 0.55, 1) infinite;
		--filter: sepia(1) saturate(4) hue-rotate(-40deg);
	}

	@keyframes valid-frames {
		0% {
			transform: translate(0, 0);
			filter: none;
		}
		15% {
			transform: translate(-12px, 4px);
			filter: var(--filter);
		}
		40% {
			transform: translate(10px, 4px);
		}
		60% {
			transform: translate(-6px, 3px);
		}
		80% {
			transform: translate(3px, 1px);
			filter: var(--filter);
		}
		100% {
			transform: translate(0, 0);
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.slot-card-inner {
			animation: none;
			transition: none;
		}
	}
</style>
