import { redirect } from '@sveltejs/kit';
import type { LayoutServerLoad } from './$types';
import { clerkClient } from 'svelte-clerk/server';

export const load: LayoutServerLoad = async ({ locals }) => {
	const { userId } = locals.auth();

	if (!userId) {
		throw redirect(307, '/');
	}

    const user = await clerkClient.users.getUser(userId);

    if (user.publicMetadata.role !== 'reader' && user.publicMetadata.role !== 'admin') {
        throw redirect(307, '/');
    }
};
