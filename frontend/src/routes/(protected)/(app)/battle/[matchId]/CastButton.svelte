<script lang="ts">
	import Button from '#lib/components/ui/Button.svelte';
	import { getArena } from '#lib/utils/arena.svelte.ts';

	const arena = getArena();
</script>

<Button
	variant="primary"
	size="md"
	loading={arena.phase === 'checking'}
	onclick={() => arena.castWord()}
	disabled={arena.turn !== 'me' ||
		arena.battle.status !== 'connected' ||
		!arena.slots.some((position) => position !== null)}
	class="md:px-7 md:py-2.5 md:text-xl"
>
	Cast Word
</Button>
