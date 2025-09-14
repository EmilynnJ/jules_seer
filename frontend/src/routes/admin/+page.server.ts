import { fail } from '@sveltejs/kit';
import type { Actions } from './$types';
import { getToken } from 'svelte-clerk/server';

export const actions: Actions = {
	createReader: async ({ request, fetch, locals }) => {
		const formData = await request.formData();
		const name = formData.get('name');
		const email = formData.get('email');
		const password = formData.get('password');

		if (!name || !email || !password) {
			return fail(400, { error: 'Missing required fields' });
		}

        const token = await getToken({ locals });

		const res = await fetch('/api/admin/readers', {
			method: 'POST',
			headers: {
				'Content-Type': 'application/json',
                'Authorization': `Bearer ${token}`
			},
			body: JSON.stringify({ name, email, password })
		});

		if (!res.ok) {
            const data = await res.json();
			return fail(res.status, { error: data.detail || 'Failed to create reader' });
		}

		return { success: true };
	}
};
