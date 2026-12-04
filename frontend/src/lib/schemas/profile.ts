import * as v from 'valibot';

// Same rule as the backend: no spaces or symbols that let one name pass for another
export const usernameSchema = v.pipe(
	v.string(),
	v.trim(),
	v.minLength(3, 'Username must be at least 3 characters.'),
	v.maxLength(32, 'Username must be at most 32 characters.'),
	v.regex(/^[A-Za-z0-9_-]+$/, 'Username can only use letters, digits, _ and -.')
);

export const profileSchema = v.object({
	username: usernameSchema,
	email: v.pipe(v.string(), v.trim(), v.email('Please enter a valid email address.'))
});
