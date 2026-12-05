import type { Component } from 'svelte';
import type { SVGAttributes } from 'svelte/elements';
import type { GlyphEffectType, PerkTarget } from '#lib/utils/battleSocket.svelte.ts';
import ShardSwordIcon from '~icons/game-icons/pointy-sword';
import ShieldReflect from '~icons/game-icons/shield-reflect';
import BrokenHeartIcon from '~icons/game-icons/broken-heart';
import ShatteredSwordIcon from '~icons/game-icons/armor-downgrade';
import HealthNormal from '~icons/game-icons/health-normal';

type IconComponent = Component<SVGAttributes<SVGSVGElement>>;

export type EffectConfig = {
	before: string;
	after: string;
	icon: IconComponent;
	color: string;
};

export const EFFECT_CONFIG: Record<GlyphEffectType, EffectConfig> = {
	damage: {
		before: 'Deal ',
		after: ' damage.',
		icon: ShardSwordIcon,
		color: 'text-red-500'
	},
	heal: {
		before: 'Heal ',
		after: ' HP.',
		icon: HealthNormal,
		color: 'text-green-300'
	},
	defense: {
		before: 'Gain ',
		after: ' defense.',
		icon: ShieldReflect,
		color: 'text-blue-300'
	},
	vulnerable: {
		before: 'Apply ',
		after: ' Vulnerable.',
		icon: BrokenHeartIcon,
		color: 'text-pink-500'
	},
	weak: {
		before: 'Apply ',
		after: ' Weak.',
		icon: ShatteredSwordIcon,
		color: 'text-yellow-400'
	}
};

export const TARGET_EFFECTS: Record<PerkTarget, GlyphEffectType[]> = {
	damage: ['damage'],
	heal_defense: ['heal', 'defense'],
	any: ['damage', 'heal', 'defense', 'vulnerable', 'weak']
};

export const BONUS_LABELS: Record<string, string> = {
	last_bonus: 'Last +9',
	first_bonus: 'First +9',
	last_double: 'Last ×2',
	first_double: 'First ×2',
	vowel_start: 'Vowel +12',
	five_letters: '5-Letter +8',
	matching_ends: 'Match ×3',
	quick_jab: '≤3 Letters +14',
	twin_letters: 'Double +14',
	late_bloomer: '3rd+ ×1.5',
	long_word: '6+ Letters ×2',
	onslaught: '+3 / Power',
	lexicon: '+2 / Letter after 2nd',
	climber: '+3 / Before',
	desperation: '≤30% HP ×2',
	executioner: '≤40% Foe ×3',
	grand_finale: 'Last 5+ ×3'
};
