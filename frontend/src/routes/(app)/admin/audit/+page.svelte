<script lang="ts">
	import Pagination from '#lib/components/ui/Pagination.svelte';
	import type { PageData } from './$types';

	let { data }: { data: PageData } = $props();
</script>

<svelte:head>
	<title>Audit log · Admin</title>
</svelte:head>

<section aria-labelledby="audit">
	<h2 id="audit" class="font-display text-2xl">
		Audit log <span class="text-lg text-ash">({data.total})</span>
	</h2>
	<p class="text-ash italic">Every change a game master made, newest first.</p>

	{#if data.entries.length}
		<ul class="mt-4 divide-y divide-bronze/20">
			{#each data.entries as entry (entry.id)}
				<li class="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 py-3">
					<div class="min-w-0">
						<p class="text-lg">
							<span class="text-bone">{entry.admin}</span>
							<span class="text-ash">{entry.summary}</span>
							{#if entry.target}
								{#if entry.targetId}
									<a href="/admin/players/{entry.targetId}" class="underline hover:text-accent"
										>{entry.target}</a
									>
								{:else}
									{entry.target}
								{/if}
							{/if}
						</p>
						{#if entry.note}
							<p class="text-base wrap-break-word text-ash italic">{entry.note}</p>
						{/if}
					</div>
					<span class="text-base text-ash" title={entry.ago}>{entry.when}</span>
				</li>
			{/each}
		</ul>
	{:else}
		<p class="mt-6 text-ash italic">No game master has acted yet.</p>
	{/if}

	<Pagination
		page={data.page}
		pages={data.pages}
		href={(n) => `/admin/audit?page=${n}`}
		label="Audit log pagination"
		class="mt-6"
	/>
</section>
