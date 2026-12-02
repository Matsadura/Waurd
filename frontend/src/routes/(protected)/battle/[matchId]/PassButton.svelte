<script lang="ts">
	import Button from '#lib/components/ui/Button.svelte';
	import { getArena } from '#lib/utils/arena.svelte.ts';

	const arena = getArena();
</script>

<Button
	variant="secondary"
	outline
	size="md"
	onclick={() => arena.passTurn()}
	disabled={arena.turn !== 'me' ||
		arena.battle.status !== 'connected' ||
		arena.phase === 'checking'}
	class="md:px-7 md:py-2.5 md:text-xl"
>
	Pass Turn
</Button>
