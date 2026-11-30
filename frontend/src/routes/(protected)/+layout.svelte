<script lang="ts">
	import { setChat } from '#lib/utils/chat.svelte.ts';
	import type { LayoutProps } from './$types';

	let { data, children }: LayoutProps = $props();

	const chat = setChat();
	const userId = $derived(data.user?.id);

	$effect(() => {
		if (!userId) return;

		chat.connect();

		return () => chat.disconnect();
	});
</script>

{@render children()}
