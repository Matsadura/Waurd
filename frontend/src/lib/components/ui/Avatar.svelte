<script lang="ts">
	let {
		name,
		src,
		alt,
		class: className = ''
	}: { name: string; src?: string; alt?: string; class?: string } = $props();

	let failedSrc = $state<string>();
</script>

<span class={['avatar', className]} role="img" aria-label={name}>
	{#if src && src !== failedSrc}
		<img {src} {alt} class="size-full object-cover" onerror={() => (failedSrc = src)} />
	{:else}
		{name.charAt(0).toUpperCase()}
	{/if}
</span>
