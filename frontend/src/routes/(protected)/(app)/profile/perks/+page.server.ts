import { error, fail, redirect } from '@sveltejs/kit';
import { api, errorMessage, serverAPIFetch } from '#lib/server/api.ts';
import type { Perk, Rarity } from '#lib/types/profile.ts';
import type { Actions, PageServerLoad } from './$types';

type PerkResponse = {
	id: string;
	name: string;
	description: string;
	quote: string | null;
	rarity: 'COMMON' | 'UNCOMMON' | 'RARE' | 'LEGENDARY';
	target_glyph_type: 'DAMAGE' | 'HEAL_DEFENSE' | 'ANY';
	durability: number | null;
};

type LoadoutResponse = {
	max_slots: number;
	equipped_perks: PerkResponse[];
	unlocked_perks: PerkResponse[];
};

const targetName: Record<PerkResponse['target_glyph_type'], Perk['target']> = {
	DAMAGE: 'Damage',
	HEAL_DEFENSE: 'Heal or defense',
	ANY: 'Any'
};

function toPerk(perk: PerkResponse, owned: boolean): Perk {
	return {
		id: perk.id,
		name: perk.name,
		description: perk.description,
		quote: perk.quote ?? undefined,
		rarity: perk.rarity.toLowerCase() as Rarity,
		target: targetName[perk.target_glyph_type],
		durability: perk.durability ?? undefined,
		owned
	};
}

export const load: PageServerLoad = async ({ fetch }) => {
	let catalogResponse: Response;
	let loadoutResponse: Response;

	try {
		[catalogResponse, loadoutResponse] = await Promise.all([
			fetch(api('/perks?page=1&size=100')),
			fetch(api('/users/me/loadout'))
		]);
	} catch {
		error(502, 'Cannot connect to the backend.');
	}

	if (catalogResponse.status === 401 || loadoutResponse.status === 401) {
		redirect(303, '/login');
	}

	if (!catalogResponse.ok || !loadoutResponse.ok) {
		error(502, 'Could not retrieve your perks.');
	}

	const catalog: { items: PerkResponse[] } = await catalogResponse.json();
	const loadout: LoadoutResponse = await loadoutResponse.json();

	const unlocked = new Set(loadout.unlocked_perks.map((perk) => perk.id));

	return {
		slots: loadout.max_slots,
		equipped: loadout.equipped_perks.map((perk) => perk.id),
		perks: catalog.items.map((perk) => toPerk(perk, unlocked.has(perk.id)))
	};
};

export const actions: Actions = {
	// Equip and Unequip both send the whole new loadout
	save: async ({ request, fetch }) => {
		const data = await request.formData();
		const perkIds = data.getAll('perk_id').map(String);

		let response: Response;
		try {
			response = await serverAPIFetch(fetch, 'PUT', '/users/me/loadout', { perk_ids: perkIds });
		} catch {
			return fail(502, { error: 'Cannot connect to the server. Please try again.' });
		}

		if (!response.ok) {
			return fail(response.status, {
				error: await errorMessage(response, 'Could not save your loadout. Please try again.')
			});
		}
	}
};
