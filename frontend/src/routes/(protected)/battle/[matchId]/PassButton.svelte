<script lang="ts">
	import Button from '#lib/components/ui/Button.svelte';
	import ConfirmDialog from '#lib/components/ui/ConfirmDialog.svelte';
	import { getArena } from '#lib/utils/arena.svelte.ts';

	const arena = getArena();
	let confirmingTurn = $state<number | null>(null);

	const disabled = $derived(
		arena.turn !== 'me' || arena.battle.status !== 'connected' || arena.phase === 'checking'
	);

	function confirmPass() {
		confirmingTurn = null;
		arena.passTurn();
	}
</script>

<Button
	variant="danger"
	outline
	size="md"
	onclick={() => {
		confirmingTurn = arena.turnNumber;
	}}
	{disabled}
	class="md:px-7 md:py-2.5 md:text-xl"
>
	Pass Turn
</Button>

<ConfirmDialog
	open={confirmingTurn === arena.turnNumber && !disabled}
	title="Pass turn?"
	message="Are you sure you want to pass? You will end your turn without casting a word."
	oncancel={() => {
		confirmingTurn = null;
	}}
>
	<Button type="button" variant="danger" size="md" onclick={confirmPass}>Pass Turn</Button>
</ConfirmDialog>
