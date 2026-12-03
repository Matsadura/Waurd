<script lang="ts">
	import GlyphFace from '#lib/components/arena/GlyphFace.svelte';
	import DuelVideo from '#lib/components/landing/DuelVideo.svelte';
	import WaurdLogo from '#lib/components/WaurdLogo.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import Divider from '#lib/components/ui/Divider.svelte';
	import type { ServerGlyph } from '#lib/utils/battleSocket.svelte.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	// signed-in players go straight to the play hub
	const arenaHref = $derived(data.user ? '/play' : '/register');

	const facts = ['Free to play', 'Ranked or casual', '3, 5 or 10 minute clocks'];

	const steps: { numeral: string; title: string; text: string; glyph: ServerGlyph }[] = [
		{
			numeral: 'I',
			title: 'Draw your hand',
			text: 'Twelve glyphs: letters that deal damage, heal, defend or weaken.',
			glyph: { letter: 'D', type: 'power', effect_type: 'damage', effect_value: 5 }
		},
		{
			numeral: 'II',
			title: 'Spell a word',
			text: 'Longer, rarer words hit harder. The clock keeps running.',
			glyph: { letter: 'A', type: 'power', effect_type: 'heal', effect_value: 3 }
		},
		{
			numeral: 'III',
			title: 'Shape your deck',
			text: 'Win perks after each cast and carry three into every duel.',
			glyph: { letter: 'E', type: 'skill', effect_type: 'weak', effect_value: 1 }
		}
	];
</script>

<svelte:head>
	<title>Waurd: a word duel</title>
	<meta
		name="description"
		content="Waurd is a one-on-one word duel in your browser. Out-spell your rival before your clock runs out."
	/>
</svelte:head>

<div class="mx-auto w-full max-w-6xl px-4 pb-10 font-body text-bone sm:px-8">
	<header class="flex items-center justify-between gap-4 py-6">
		<!-- the logo SVG is 400px wide by default -->
		<div class="w-32 sm:w-40 [&_svg]:h-auto [&_svg]:w-full">
			<WaurdLogo href="/" />
		</div>
		<nav class="flex items-center gap-5 text-lg">
			<a href="#how-to-play" class="hover:text-accent">How to play</a>
			{#if data.user}
				<a href="/play" class="text-warning-light hover:text-accent">Play</a>
			{:else}
				<a href="/login" class="text-warning-light hover:text-accent">Sign in</a>
			{/if}
		</nav>
	</header>

	<!-- Hero: headline and one button on the left, the duel video on the right;
	     below lg it is one centred column with the video under the button -->
	<section class="grid items-center gap-10 py-10 lg:grid-cols-2 lg:py-16">
		<div class="text-center lg:text-left">
			<h1 class="font-display text-4xl leading-tight sm:text-5xl">
				Every letter is a blade,<br />a ward,
				<em class="text-primary-light">or a curse.</em>
			</h1>
			<p class="mx-auto mt-5 max-w-md text-lg text-ash lg:mx-0">
				A one-on-one word duel in your browser. Out-spell your rival before your clock runs out.
			</p>
			<Button href={arenaHref} size="lg" class="mt-7">Enter the arena</Button>
			<ul
				class="mt-4 flex flex-wrap items-center justify-center gap-x-5 gap-y-1 text-ash sm:gap-x-3 lg:justify-start"
			>
				{#each facts as fact, i (fact)}
					{#if i > 0}
						<li aria-hidden="true" class="hidden size-2 rotate-45 bg-primary-light sm:block"></li>
					{/if}
					<li>{fact}</li>
				{/each}
			</ul>
		</div>

		<DuelVideo url="https://www.youtube.com/watch?v=XtmOKMlok0I&t=5" />
	</section>

	<Divider />

	<section id="how-to-play" aria-labelledby="how-to-play-title" class="scroll-mt-6 py-10">
		<h2
			id="how-to-play-title"
			class="text-center text-sm tracking-[0.3em] text-warning-light uppercase md:text-left"
		>
			How to play
		</h2>
		<ol class="mt-6 grid gap-8 md:grid-cols-3">
			{#each steps as step (step.numeral)}
				<li
					class="flex flex-col items-center gap-4 text-center md:flex-row md:items-start md:text-left"
				>
					<div class="w-16 shrink-0" aria-hidden="true">
						<GlyphFace glyph={step.glyph} />
					</div>
					<div>
						<p class="font-display text-primary-light">{step.numeral}</p>
						<h3 class="font-display text-2xl">{step.title}</h3>
						<p class="mt-1 text-ash">{step.text}</p>
					</div>
				</li>
			{/each}
		</ol>
	</section>

	<Divider />

	<footer
		class="flex flex-col items-center gap-6 py-8 text-center sm:flex-row sm:justify-between sm:text-left"
	>
		<div class="flex flex-wrap items-center justify-center gap-5">
			<p class="font-display text-2xl sm:text-3xl">Ready for your first duel?</p>
			<Button href={arenaHref}>Enter the arena</Button>
		</div>
		<a href="/terms" class="text-ash hover:text-bone">Terms</a>
	</footer>
</div>
