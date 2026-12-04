<script lang="ts">
	import { enhance } from '$app/forms';
	import { page } from '$app/state';
	import WaurdLogo from '#lib/components/WaurdLogo.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import Frame from '#lib/components/ui/Frame.svelte';
	import Notice from '#lib/components/ui/Notice.svelte';
	import type { ActionData } from './$types';

	let { form }: { form: ActionData | null } = $props();

	const hasToken = $derived(Boolean(page.url.searchParams.get('token')));
	let sending = $state(false);
</script>

<svelte:head>
	<title>Confirm your email · Waurd</title>
</svelte:head>

<div class="flex min-h-dvh flex-col items-center px-4 pt-12 pb-10 font-body text-bone">
	<!-- the logo SVG is 400px wide by default -->
	<div class="mb-10 w-48 sm:w-60 [&_svg]:h-auto [&_svg]:w-full">
		<WaurdLogo href="/" />
	</div>

	<Frame class="w-full max-w-lg text-center">
		<h1 class="font-display text-3xl">Confirm your new email</h1>

		{#if hasToken}
			<p class="mt-3 text-lg text-ash">
				Your account will use this address from now on. You log in again afterwards.
			</p>
			<form
				method="POST"
				class="mt-6"
				use:enhance={() => {
					sending = true;
					return async ({ update }) => {
						await update();
						sending = false;
					};
				}}
			>
				<Button type="submit" loading={sending}>Confirm email</Button>
			</form>
		{:else}
			<p class="mt-3 text-lg text-ash">
				This link is missing its code. Open the link from the email again.
			</p>
		{/if}

		{#if form?.error}
			<Notice class="mt-4">{form.error}</Notice>
		{/if}
	</Frame>
</div>
