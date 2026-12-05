<script lang="ts">
	import perkFrame from '#lib/assets/arena/Perk_frame.png';
	import { EFFECT_CONFIG, TARGET_EFFECTS } from '#lib/components/arena/glyphConfig.ts';
	import type { OwnedPerk, ServerPerk } from '#lib/utils/battleSocket.svelte.ts';

	let {
		perk,
		className
	}: {
		perk: ServerPerk | OwnedPerk;
		className?: string;
	} = $props();

	const durability = $derived('durability_left' in perk ? perk.durability_left : perk.durability);
	const targets = $derived(TARGET_EFFECTS[perk.target]);
</script>

<div class={['perk relative h-full font-body font-bold', className]}>
	<div
		class="art absolute bg-ink-900 bg-cover bg-center"
		style:background-image={`url('https://cataas.com/avatar/changeme?format=webp')`}
	></div>
	<img
		src={perkFrame}
		alt=""
		aria-hidden="true"
		class="absolute inset-0 h-full w-full select-none"
		draggable="false"
	/>

	<span
		class="title absolute flex items-center justify-center text-center font-display text-orange-950 uppercase text-shadow-md text-shadow-orange-900/60"
	>
		{perk.name}
	</span>
	<span class="duribility absolute text-center text-white">{durability ?? '0'}</span>
	<span
		class="rarity absolute flex items-center justify-center text-center font-display text-ink-900 uppercase text-shadow-md text-shadow-primary/80"
	>
		{perk.rarity}
	</span>
	<p
		class="desc font-start absolute flex items-center justify-center text-center font-normal text-red-100 text-shadow-gray-950/60 text-shadow-md"
	>
		{perk.description}
	</p>
	<span class="divider absolute w-1/2"></span>
	<ul class="targets absolute flex items-center justify-center gap-[3cqi]">
		{#each targets as effectType (effectType)}
			{@const effect = EFFECT_CONFIG[effectType]}
			<li title={effectType} class="flex items-center justify-center">
				<effect.icon class={['size-[7cqi]', effect.color]} aria-hidden="true" />
			</li>
		{/each}
	</ul>
</div>

<style>
	.perk {
		container-type: inline-size;
		aspect-ratio: 13 / 21;
	}

	.art {
		width: 78cqi;
		height: 62cqi;
		top: 25cqi;
		left: 13cqi;
	}

	.title {
		font-size: 6.2cqi;
		top: 13cqi;
		height: 11cqi;
		line-height: 1;
		left: 31cqi;
		width: 46cqi;
	}
	.duribility {
		font-size: 16cqi;
		top: 8cqi;
		line-height: 1;
		left: 6.5cqi;
		width: 2ch;
	}

	.rarity {
		font-size: 5.5cqi;
		top: 84cqi;
		height: 10cqi;
		left: 27cqi;
		width: 46cqi;
	}

	.desc {
		font-size: 6.2cqi;
		line-height: 1.1;
		top: 100cqi;
		height: 30cqi;
		left: 16cqi;
		width: 72cqi;
	}

	.divider {
		border-top: 0.2cqi solid rgba(192, 192, 9, 0.4);
		top: 132cqi;
		left: 25cqi;
	}

	.footer {
		background: red;
		font-size: 5.2cqi;
		top: 135cqi;
		line-height: 1.15;
	}

	.targets {
		font-size: 9cqi;
		top: 136cqi;
		left: 15.5cqi;
		width: 70cqi;
	}
</style>
