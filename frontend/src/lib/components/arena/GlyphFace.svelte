<script lang="ts">
	import type { Component } from 'svelte';
	import type { SVGAttributes } from 'svelte/elements';
	import { FEEL } from '#lib/utils/arena.svelte.ts';
	import type { GlyphEffectType, ServerGlyph } from '#lib/utils/battleSocket.svelte.ts';
	import ShardSwordIcon from '~icons/game-icons/pointy-sword';
	import ShieldReflect from '~icons/game-icons/shield-reflect';
	import BrokenHeartIcon from '~icons/game-icons/broken-heart';
	import ShatteredSwordIcon from '~icons/game-icons/armor-downgrade';
	import HealthNormal from '~icons/game-icons/health-normal';

	type IconComponent = Component<SVGAttributes<SVGSVGElement>>;

	type EffectConfig = {
		before: string;
		after: string;
		icon: IconComponent;
		color: string;
	};

	const EFFECT_CONFIG: Record<GlyphEffectType, EffectConfig> = {
		damage: {
			before: 'Deal ',
			after: ' damage.',
			icon: ShardSwordIcon,
			color: 'text-red-500'
		},
		heal: {
			before: 'Heal ',
			after: ' HP.',
			icon: HealthNormal,
			color: 'text-green-300'
		},
		defense: {
			before: 'Gain ',
			after: ' defense.',
			icon: ShieldReflect,
			color: 'text-blue-300'
		},
		vulnerable: {
			before: 'Apply ',
			after: ' Vulnerable.',
			icon: BrokenHeartIcon,
			color: 'text-pink-500'
		},
		weak: {
			before: 'Apply ',
			after: ' Weak.',
			icon: ShatteredSwordIcon,
			color: 'text-yellow-400'
		}
	};

	let { glyph }: { glyph: ServerGlyph } = $props();

	const effect = $derived(EFFECT_CONFIG[glyph.effect_type]);
</script>

<!-- Doesn't make any sense to use the tailwind crap here, 
     cause all the units are ralative to the container size 
	 something apperntly tailwnid never planed to support? 
	 look up maybe I am wrong? -->
<article class="card rounded-sm" data-type={glyph.type} style:aspect-ratio={FEEL.glyphAspectRatio}>
	<div class="card__frame rounded-sm">
		<header class="card__header">
			<div class="card__header-top">
				<span class="card__rank relative"
					>{glyph.letter}
					<b
						class="absolute top-[12cqi] left-[16cqi] font-body text-[12cqi] text-warning-light tabular-nums"
						>{glyph.effect_value}</b
					>
				</span>
				<span class="card__type">{glyph.type.toUpperCase()}</span>
			</div>
			<div class="card__icon">
				<effect.icon class={effect.color} aria-hidden="true" />
			</div>
		</header>

		<main class="card__body">{glyph.letter}</main>

		<footer class="card__footer">
			<p class="card__description">
				{effect.before}<b class="text-warning-light">{glyph.effect_value}</b>{effect.after}
			</p>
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

	.card__footer {
		margin: 5cqi 1cqi;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		text-align: center;
		line-height: 1.25;
		min-height: 46cqi;
	}

	.card__description {
		font-size: 11cqi;
		margin-bottom: 6cqi;
	}
</style>
