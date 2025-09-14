<script lang="ts">
    import type { PageData } from './$types';
    import { goto } from '$app/navigation';
    import { getToken } from 'svelte-clerk/client';

    export let data: PageData;
    let isOnline: boolean;

    $: isOnline = data.user?.reader_profile?.online || false;

    async function handleSessionAction(sessionId: number, action: 'accept' | 'reject') {
        const token = await getToken();
        const res = await fetch(`/api/readings/${sessionId}/action`, {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${token}`
            },
            body: JSON.stringify({ action })
        });

        if (res.ok) {
            if (action === 'accept') {
                // Need to get the room_id from the session
                const session = data.pendingSessions.find(s => s.id === sessionId);
                if (session) {
                    goto(`/reading/${session.room_id}`);
                }
            } else {
                // Refresh the page to remove the rejected session
                data.pendingSessions = data.pendingSessions.filter(s => s.id !== sessionId);
            }
        } else {
            alert(`Failed to ${action} session.`);
        }
    }

    async function toggleStatus() {
        const token = await getToken();
        const res = await fetch('/api/readers/status', {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${token}`
            },
            body: JSON.stringify({ online: !isOnline })
        });

        if (res.ok) {
            isOnline = !isOnline;
        } else {
            alert('Failed to update status.');
        }
    }
</script>

<div class="p-8">
    <h1 class="text-2xl font-bold">Reader Dashboard</h1>
    {#if data.user}
        <div class="mt-4">
            <p class="text-lg">Welcome, {data.user.name}!</p>
            <div class="mt-4 p-4 border rounded">
                <h2 class="text-xl font-bold">Your Profile</h2>
                <p><strong>Bio:</strong> {data.user.reader_profile?.bio || 'No bio set.'}</p>
                <p><strong>Rate:</strong> ${data.user.reader_profile?.per_minute_rate.toFixed(2) || '1.00'} / min</p>
            </div>
        </div>

        <div class="mt-8">
            <h2 class="text-xl font-bold">Pending Reading Requests</h2>
            {#if data.pendingSessions && data.pendingSessions.length > 0}
                <div class="space-y-4 mt-4">
                    {#each data.pendingSessions as session}
                        <div class="p-4 border rounded flex justify-between items-center">
                            <p>Request from Client ID: {session.client_id}</p>
                            <div>
                                <button on:click={() => handleSessionAction(session.id, 'accept')} class="bg-green-500 text-white px-4 py-2 rounded mr-2">Accept</button>
                                <button on:click={() => handleSessionAction(session.id, 'reject')} class="bg-red-500 text-white px-4 py-2 rounded">Reject</button>
                            </div>
                        </div>
                    {/each}
                </div>
            {:else}
                <p class="mt-4">No pending requests.</p>
            {/if}
        </div>

        <div class="mt-8">
            <h2 class="text-xl font-bold">Your Status</h2>
            <button on:click={toggleStatus} class:bg-green-500={isOnline} class:bg-red-500={!isOnline} class="text-white px-4 py-2 rounded">
                {isOnline ? 'You are Online' : 'You are Offline'}
            </button>
        </div>

        <div class="mt-8">
            <h2 class="text-xl font-bold">Features (Coming Soon)</h2>
            <ul class="list-disc list-inside mt-2">
                <li>Status toggle (online/offline/busy)</li>
                <li>Earnings tracker</li>
                <li>Session history</li>
                <li>Client engagement analytics</li>
                <li>Set per-minute rates</li>
            </ul>
        </div>
    {:else if data.error}
        <p class="text-red-500">{data.error}</p>
    {/if}
</div>
