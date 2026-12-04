<script lang="ts">
	import Navbar from '#lib/components/navbar/Navbar.svelte';
	import type { LayoutProps } from './$types';

	let { data, children }: LayoutProps = $props();
</script>

<Navbar user={data.user} avatarUrl={data.avatarUrl} notifications={data.notifications} />

<div class="mx-auto sm:w-full lg:container lg:px-4">
	<main>
		{@render children()}
	</main>
</div>
