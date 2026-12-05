<script lang="ts">
	import { BONUS_LABELS, EFFECT_CONFIG } from '#lib/components/arena/glyphConfig.ts';
	import { FEEL } from '#lib/utils/arena.svelte.ts';
	import type { ServerGlyph } from '#lib/utils/battleSocket.svelte.ts';

	let { glyph }: { glyph: ServerGlyph } = $props();

	const effect = $derived(EFFECT_CONFIG[glyph.effect_type]);
	const bonusLabel = $derived.by(() => {
		if (glyph.bonus === null || glyph.bonus === undefined) {
			return null;
		} else {
			return BONUS_LABELS[glyph.bonus] ?? glyph.bonus.replaceAll('_', ' ');
		}
	});
</script>

<!-- Doesn't make any sense to use the tailwind crap here, 
     cause all the units are ralative to the container size 
	 something apperntly tailwnid never planed to support? 
	 look up maybe I am wrong? -->
<article
	class="card rounded-sm"
	data-type={glyph.type}
	data-bonus={bonusLabel !== null ? '' : undefined}
	style:aspect-ratio={FEEL.glyphAspectRatio}
>
	<div class="card__frame rounded-sm">
		<header class="card__header">
			<div class="card__header-top">
				<span
					data-len={glyph.letter.length}
					class="card__rank inline-flex items-baseline gap-[2cqi]"
				>
					<span>{glyph.letter}</span>
					<b class="font-body text-[12cqi] text-warning-light tabular-nums">{glyph.effect_value}</b>
				</span>
				<span class="card__type">{glyph.type.toUpperCase()}</span>
			</div>
			<div class="card__icon">
				<effect.icon class={effect.color} aria-hidden="true" />
			</div>
		</header>

		<main class="card__body" data-len={glyph.letter.length}>{glyph.letter}</main>

		<footer class="card__footer">
			<p class="card__description">
				{effect.before}<b class="text-warning-light">{glyph.effect_value}</b>{effect.after}
			</p>
			{#if bonusLabel !== null}
				<span class="card__bonus text-shadow-gray-600 text-shadow-sm">{bonusLabel}</span>
			{/if}
		</footer>
	</div>
</article>

<style>
	.card {
		/* The only color you set. Everything below is derived from it. */
		--card-color: white;
		--card-color: var(--color-stone-500);

		--card-frame: var(--card-color);
		--card-outer-border: color-mix(in oklab, var(--card-color) 40%, black);
		--card-bg: color-mix(in oklab, var(--card-color) 40%, black);
		--card-glow: color-mix(in oklab, var(--card-color) 20%, transparent); /* inner shadow */
		/*--card-accent: color-mix(in oklab, var(--card-color) 60%, white); */ /* Icons color */
		--card-text: color-mix(in oklab, var(--card-color) 10%, white); /* Text color */

		--card-accent: var(--color-green-500);
		container-type: inline-size;
		width: 100%;
		padding: 0.3cqi;
		background-color: var(--card-bg);
		color: var(--card-text);
		font-family: var(--font-body);
		border: 1px solid var(--card-outer-border);
		user-select: none;
	}

	/* Variants now only override one variable */
	.card[data-type='power'] {
		--card-frame: var(--color-success-light);
	}

	.card[data-type='skill'] {
		--card-frame: var(--color-info-light);
	}

	.card[data-bonus] {
		--card-frame: var(--color-warning-light);
	}

	.card__frame {
		display: flex;
		height: 100%;
		flex-direction: column;
		justify-content: space-between;
		border: 1.4cqi solid var(--card-frame);
		padding: 2.5cqi;
		box-shadow: inset 0 0 10cqi var(--card-glow);
	}

	.card__header {
		margin-top: 2cqi;
	}

	.card__header-top {
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding-inline: 2cqi;
		line-height: 1;
	}

	.card__rank {
		font-family: var(--font-display);
		font-size: 20cqi;
	}

	.card__rank[data-len='3'] {
		font-size: 14cqi;
	}

	.card__type {
		font-size: 11cqi;
		letter-spacing: 0.08em;
		color: var(--card-text);
	}

	.card__icon {
		font-size: 12cqi;
		text-align: start;
		padding-left: 3cqi;
		margin-top: 3cqi;
	}

	.card__body {
		font-family: var(--font-display);
		text-align: center;
		font-size: 52cqi;
		line-height: 1;
	}

	.card__body[data-len='2'] {
		font-size: 38cqi;
	}

	.card__body[data-len='3'] {
		font-size: 38cqi;
	}

	.card__footer {
		margin: 5cqi 1cqi;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 3cqi;
		text-align: center;
		line-height: 1.25;
		min-height: 46cqi;
	}

	.card__description {
		font-size: 11cqi;
		margin-bottom: 2cqi;
	}

	.card__bonus {
		font-size: 10cqi;
		line-height: 1.1;
		padding: 1.5cqi 4cqi;
		color: var(--color-yellow-300);
	}
</style>
