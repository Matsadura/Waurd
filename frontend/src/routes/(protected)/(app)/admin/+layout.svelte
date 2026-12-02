<script lang="ts">
	import Divider from '#lib/components/ui/Divider.svelte';
	import Frame from '#lib/components/ui/Frame.svelte';
	import Tabs from '#lib/components/ui/Tabs.svelte';
	import type { Snippet } from 'svelte';

	let { children }: { children: Snippet } = $props();

	const tabs = [
		{ label: 'Overview', href: '/admin' },
		{ label: 'Players', href: '/admin/players' },
		{ label: 'Chat', href: '/admin/chat' },
		{ label: 'Audit log', href: '/admin/audit' }
	];
</script>

<div class="mx-auto w-full max-w-5xl px-3 py-6 font-body text-bone sm:px-4">
	<Frame class="fade-in">
		<header class="flex flex-wrap items-center justify-between gap-x-8 gap-y-5">
			<div>
				<h1 class="text-3xl sm:text-4xl">Game master</h1>
				<p class="text-lg text-ash italic">Keep watch over every player in the realm.</p>
			</div>

			<Tabs items={tabs} match="prefix" label="Admin sections" class="text-lg" />
		</header>

		<Divider class="my-6" />

		{@render children()}
	</Frame>
</div>
