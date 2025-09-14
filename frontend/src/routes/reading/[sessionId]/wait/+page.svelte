<script lang="ts">
    import { onMount } from 'svelte';
    import { goto } from '$app/navigation';
    import type { PageData } from './$types';
    import { getToken } from 'svelte-clerk/client';

    export let data: PageData;
    let status = 'pending';
    let interval: any;

    onMount(() => {
        interval = setInterval(async () => {
            const token = await getToken();
            const res = await fetch(`/api/readings/${data.sessionId}/status`, {
                headers: {
                    'Authorization': `Bearer ${token}`
                }
            });

            if (res.ok) {
                const data = await res.json();
                status = data.status;

                if (status === 'active') {
                    clearInterval(interval);
                    goto(`/reading/${data.room_id}`);
                } else if (status === 'rejected') {
                    clearInterval(interval);
                    alert('The reader rejected your request.');
                    goto('/');
                }
            }
        }, 3000); // Poll every 3 seconds

        return () => clearInterval(interval);
    });
</script>

<div class="p-8 text-center">
    <h1 class="text-2xl font-bold">Waiting for reader to accept...</h1>
    <p class="mt-4">Status: {status}</p>
</div>
