<script lang="ts">
	import Button from '#lib/components/ui/Button.svelte';
	import { getArena } from '#lib/utils/arena.svelte.ts';

	const arena = getArena();
</script>

<Button
	variant="warning"
	outline
	size="md"
	onclick={() => arena.showPerksView()}
	class="md:px-7 md:py-2.5 md:text-xl"
>
	Perks
</Button>
