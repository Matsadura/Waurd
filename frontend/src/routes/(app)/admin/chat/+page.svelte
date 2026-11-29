<script lang="ts">
	import Button from '#lib/components/ui/Button.svelte';
	import Notice from '#lib/components/ui/Notice.svelte';
	import Pagination from '#lib/components/ui/Pagination.svelte';
	import type { ActionData, PageData } from './$types';

	let { data, form }: { data: PageData; form: ActionData | null } = $props();

	const channelNames = { GLOBAL: 'Global', DIRECT: 'Direct', MATCH: 'Match' } as const;

	function pageHref(page: number): string {
		return `/admin/chat?${new URLSearchParams({ ...data.filters, page: String(page) })}`;
	}

	// Deleting keeps you on the same page and filters
	const deleteAction = $derived(
		`?/deleteMessage&${new URLSearchParams({ ...data.filters, page: String(data.page) })}`
	);
</script>

<svelte:head>
	<title>Chat · Admin</title>
</svelte:head>

<section aria-labelledby="chat">
	<h2 id="chat" class="font-display text-2xl">
		{#if data.playerName}
			Messages of {data.playerName}
		{:else}
			Chat
		{/if}
		<span class="text-lg text-ash">({data.total})</span>
	</h2>
	<p class="text-ash italic">Newest first. Read direct messages only to look into a report.</p>

	<form method="GET" action="/admin/chat" class="mt-4 flex flex-wrap items-end gap-3">
		{#if data.filters.user_id}
			<input type="hidden" name="user_id" value={data.filters.user_id} />
		{/if}

		<input
			type="search"
			name="q"
			value={data.filters.q ?? ''}
			maxlength="255"
			aria-label="Search messages"
			class="field w-full max-w-sm"
			placeholder="Search the messages..."
			autocomplete="off"
		/>

		<label class="flex flex-col gap-1.5">
			<span class="field-label">Channel</span>
			<select
				name="channel"
				class="field py-1.5"
				onchange={(event) => event.currentTarget.form?.requestSubmit()}
			>
				<option value="" selected={!data.filters.channel}>All channels</option>
				{#each Object.entries(channelNames) as [value, name] (value)}
					<option {value} selected={data.filters.channel === value}>{name}</option>
				{/each}
			</select>
		</label>

		<Button type="submit" outline>Search</Button>

		{#if Object.keys(data.filters).length}
			<a href="/admin/chat" class="text-ash underline hover:text-bone">Clear</a>
		{/if}
	</form>

	{#if form?.error}
		<Notice class="mt-4">{form.error}</Notice>
	{:else if form?.message}
		<Notice variant="success" class="mt-4">{form.message}</Notice>
	{/if}

	{#if data.messages.length}
		<ul class="mt-4 divide-y divide-bronze/20">
			{#each data.messages as message (message.id)}
				<li class="flex items-start justify-between gap-4 py-3">
					<div class="min-w-0">
						<p class="text-base text-ash">
							<a href="/admin/players/{message.senderId}" class="text-bone hover:text-accent"
								>{message.sender}</a
							>
							{#if message.receiver}
								to
								<a href="/admin/players/{message.receiverId}" class="text-bone hover:text-accent"
									>{message.receiver}</a
								>
							{/if}
							· {channelNames[message.channel]} ·
							<span title={message.when}>{message.ago}</span>
						</p>
						<p class="text-lg wrap-break-word">{message.text}</p>
					</div>

					<form method="POST" action={deleteAction} class="shrink-0">
						<input type="hidden" name="messageId" value={message.id} />
						<Button type="submit" size="sm" outline variant="danger">Delete</Button>
					</form>
				</li>
			{/each}
		</ul>
	{:else}
		<p class="mt-6 text-ash italic">No messages found.</p>
	{/if}

	<Pagination
		page={data.page}
		pages={data.pages}
		href={pageHref}
		label="Chat pagination"
		class="mt-6"
	/>
</section>
