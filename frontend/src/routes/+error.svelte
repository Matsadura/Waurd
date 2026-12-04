<script lang="ts">
	import { page } from '$app/state';
	import WaurdLogo from '#lib/components/WaurdLogo.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import Frame from '#lib/components/ui/Frame.svelte';

	const notFound = $derived(page.status === 404);
	const signedIn = $derived(Boolean(page.data.user));
</script>

<svelte:head>
	<title>{notFound ? 'Page not found' : 'Something went wrong'} · Waurd</title>
</svelte:head>

<div class="flex min-h-dvh flex-col items-center px-4 pt-12 pb-10 font-body text-bone">
	<!-- the logo SVG is 400px wide by default -->
	<div class="mb-10 w-48 sm:w-60 [&_svg]:h-auto [&_svg]:w-full">
		<WaurdLogo href="/" />
	</div>

	<Frame class="w-full max-w-lg text-center">
		<p class="font-display text-6xl text-primary-light">{page.status}</p>
		<h1 class="mt-2 font-display text-3xl">
			{notFound ? 'This page is not in the book' : 'Something went wrong'}
		</h1>
		<p class="mt-3 text-lg text-ash">
			{notFound
				? 'The link may be old, or the duel or player may no longer exist.'
				: (page.error?.message ?? 'Please try again in a moment.')}
		</p>
		<div class="mt-6 flex flex-wrap justify-center gap-3">
			{#if signedIn}
				<Button href="/play">Back to the arena</Button>
			{/if}
			<Button href="/" variant="secondary" outline>Home</Button>
		</div>
	</Frame>
</div>
