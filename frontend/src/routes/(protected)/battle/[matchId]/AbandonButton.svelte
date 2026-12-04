<script lang="ts">
	import { enhance, type SubmitFunction } from '$app/forms';
	import Button from '#lib/components/ui/Button.svelte';
	import ConfirmDialog from '#lib/components/ui/ConfirmDialog.svelte';
	import { getArena } from '#lib/utils/arena.svelte.ts';

	let { isBattleOver }: { isBattleOver: boolean } = $props();

	const arena = getArena();

	let confirming = $state(false);
	let submitting = $state(false);

	const hasStarted = $derived(arena.turnNumber > 0);
	const label = $derived(isBattleOver ? 'Back to Play' : hasStarted ? 'Resign' : 'Abandon');

	const handleSubmit: SubmitFunction = () => {
		submitting = true;
		return async ({ update }) => {
			try {
				await update();
			} finally {
				submitting = false;
				confirming = false;
			}
		};
	};
</script>

{#if isBattleOver}
	<form method="POST" use:enhance={handleSubmit}>
		<Button
			type="submit"
			variant="secondary"
			outline
			size="md"
			loading={submitting}
			class="md:px-7 md:py-2.5 md:text-xl"
		>
			{label}
		</Button>
	</form>
{:else}
	<Button
		type="button"
		variant="danger"
		outline
		size="md"
		loading={submitting}
		onclick={() => {
			confirming = true;
		}}
		class="md:px-7 md:py-2.5 md:text-xl"
	>
		{label}
	</Button>
{/if}

<ConfirmDialog
	open={confirming && !isBattleOver}
	title={hasStarted ? 'Resign battle?' : 'Abandon battle?'}
	message={hasStarted
		? 'Are you sure you want to resign? This will count as a loss.'
		: 'Are you sure you want to abandon? The battle has not started yet and will be aborted.'}
	loading={submitting}
	oncancel={() => {
		confirming = false;
	}}
>
	<form method="POST" use:enhance={handleSubmit}>
		<Button type="submit" variant="danger" size="md" loading={submitting}>
			{label}
		</Button>
	</form>
</ConfirmDialog>
