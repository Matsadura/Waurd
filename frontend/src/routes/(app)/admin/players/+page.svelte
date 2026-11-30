<script lang="ts">
	import Avatar from '#lib/components/ui/Avatar.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import Notice from '#lib/components/ui/Notice.svelte';
	import Pagination from '#lib/components/ui/Pagination.svelte';
	import Presence from '#lib/components/ui/Presence.svelte';
	import Row from '#lib/components/ui/Row.svelte';
	import type { PageData } from './$types';

	let { data }: { data: PageData } = $props();

	const filtered = $derived(Boolean(data.query) || Object.keys(data.filters).length > 0);

	function pageHref(page: number): string {
		const params = new URLSearchParams({ ...data.filters, page: String(page) });

		if (data.query) {
			params.set('q', data.query);
		}

		return `/admin/players?${params.toString()}`;
	}

	const selects = [
		{
			name: 'role',
			label: 'Role',
			options: [
				['', 'Any role'],
				['USER', 'Players'],
				['GAME_MASTER', 'Game masters']
			]
		},
		{
			name: 'suspended',
			label: 'Standing',
			options: [
				['', 'Any standing'],
				['false', 'In good standing'],
				['true', 'Suspended']
			]
		},
		{
			name: 'online',
			label: 'Presence',
			options: [
				['', 'Online or not'],
				['true', 'Online now']
			]
		},
		{
			name: 'provider',
			label: 'Sign-in',
			options: [
				['', 'Any sign-in'],
				['LOCAL', 'Email'],
				['GOOGLE', 'Google']
			]
		},
		{
			name: 'sort',
			label: 'Sort',
			options: [
				['newest', 'Newest first'],
				['oldest', 'Oldest first'],
				['username', 'By name'],
				['last_seen', 'Last seen']
			]
		}
	] as const;
</script>

<svelte:head>
	<title>Players · Admin</title>
</svelte:head>

{#if data.deleted}
	<Notice variant="success" class="mb-4">{data.deleted} was deleted.</Notice>
{/if}

<section aria-labelledby="players">
	<h2 id="players" class="font-display text-2xl">
		Players <span class="text-lg text-ash">({data.total})</span>
	</h2>

	<form method="GET" action="/admin/players" class="mt-4 flex flex-col gap-3">
		<div class="flex flex-wrap items-end gap-3">
			<input
				type="search"
				name="q"
				value={data.query}
				maxlength="255"
				aria-label="Search players by username or email"
				class="field w-full max-w-sm"
				placeholder="Search by username or email..."
				autocomplete="off"
			/>

			<Button type="submit" outline>Search</Button>

			{#if filtered}
				<a href="/admin/players" class="text-ash underline hover:text-bone">Clear</a>
			{/if}
		</div>

		<div class="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
			{#each selects as select (select.name)}
				<label class="flex flex-col gap-1.5">
					<span class="field-label">{select.label}</span>
					<select
						name={select.name}
						class="field py-1.5"
						onchange={(event) => event.currentTarget.form?.requestSubmit()}
					>
						{#each select.options as [value, text] (value)}
							<option {value} selected={(data.filters[select.name] ?? '') === value}>
								{text}
							</option>
						{/each}
					</select>
				</label>
			{/each}
		</div>
	</form>

	{#if data.users.length}
		<ul class="mt-4 divide-y divide-bronze/20">
			{#each data.users as user (user.id)}
				<li>
					<Row
						href="/admin/players/{user.id}"
						title={user.username}
						note={user.gameMaster ? 'Game master' : undefined}
					>
						{#snippet lead()}
							<Avatar
								name={user.username}
								src={user.avatarUrl}
								alt=""
								class="size-12 shrink-0 text-xl"
							/>
						{/snippet}

						{#snippet subtitle()}
							<span class="block truncate">{user.email}</span>
							{#if user.suspended}
								<span class="text-danger-light not-italic">Suspended {user.suspendedUntil}</span>
							{:else}
								<Presence online={user.online} lastSeen={user.lastSeen} />
							{/if}
						{/snippet}

						<span class="row-sub hidden text-base sm:block">
							{user.google ? 'Google' : 'Email'} sign-in{user.twoFactor ? ' · 2FA' : ''}
						</span>
						<span class="row-sub hidden text-base italic sm:block">Joined {user.joined}</span>
					</Row>
				</li>
			{/each}
		</ul>
	{:else if filtered}
		<p class="mt-6 text-ash italic">No players match these filters.</p>
	{:else}
		<p class="mt-6 text-ash italic">No players have joined yet.</p>
	{/if}

	<Pagination
		page={data.page}
		pages={data.pages}
		href={pageHref}
		label="Players pagination"
		class="mt-6"
	/>
</section>
